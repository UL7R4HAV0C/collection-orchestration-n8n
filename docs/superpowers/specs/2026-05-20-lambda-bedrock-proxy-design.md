# Lambda Bedrock Proxy — Design Spec
**Date:** 2026-05-20  
**Status:** Approved  

---

## Problem

`wf_case_analysis` contains a ~60-line manual SigV4 signing Code node (`Call AWS Bedrock Claude`) because n8n's HTTP Request node signs Bedrock requests with service name `bedrock-runtime` but AWS requires `bedrock`. This is fragile, hard to maintain, and keeps AWS credentials exposed in docker-compose for n8n to read via `process.env`.

---

## Solution

Replace the SigV4 Code node with an AWS Lambda function exposed via API Gateway. n8n makes a plain HTTP POST with an API key header — no AWS signing, no `process.env.AWS_*` in n8n.

---

## Architecture

```
wf_case_analysis (n8n)
  │
  ├── Get Full Case Thread    [Postgres — unchanged]
  ├── Build Bedrock Prompt    [Code node — unchanged]
  ├── Call Analysis Lambda    [HTTP Request — NEW]
  │     POST {API_GATEWAY_URL}/analyze
  │     Header: x-api-key: <key>
  │     Body: {loan_id, system_prompt, user_prompt}
  │
  ├── Write Resolution Path   [Postgres — unchanged]
  └── Trigger Tele Rehab      [Execute Workflow — unchanged]

API Gateway REST API (ap-south-1)
  Resource: /analyze
  Method:   POST
  Auth:     API key (x-api-key header)
  └── Lambda proxy integration → case-analysis-bedrock

Lambda: case-analysis-bedrock (Python 3.12, ap-south-1)
  IAM role: bedrock:InvokeModel on claude-sonnet-4-6
  ├── receives {loan_id, system_prompt, user_prompt}
  ├── calls Bedrock: global.anthropic.claude-sonnet-4-6
  ├── parses response JSON
  └── returns {loan_id, resolution_path, case_summary, tele_brief, priority}
```

---

## Lambda Contract

**Input (POST body):**
```json
{
  "loan_id": "LOAN-PK-2024-001",
  "system_prompt": "You are an AI collections case analyst...",
  "user_prompt": "Analyze this case:\n\nLOAN: ..."
}
```

**Output (200 response):**
```json
{
  "loan_id": "LOAN-PK-2024-001",
  "ai_resolution_path": "NACH_REREGISTER",
  "ai_case_summary": "Customer's HDFC account was seized under a court order...",
  "tele_brief": "Assist customer with NACH re-registration on alternate account.",
  "priority": "HIGH"
}
```

> **Field naming note:** `ai_resolution_path` and `ai_case_summary` match the column names in `case_state` and what the `Write Resolution Path` Postgres node already reads via `$json.ai_resolution_path` / `$json.ai_case_summary`. Using these names avoids any change to the downstream node.

**Error response (500):**
```json
{ "error": "<message>" }
```

If Bedrock returns unparseable JSON, Lambda falls back to `resolution_path: NACH_REREGISTER` with the raw text as `case_summary` (mirrors current `Parse AI Response` fallback).

---

## Components

### `lambda/case_analysis/handler.py`
- Python 3.12
- Uses `boto3` `bedrock-runtime` client (`invoke_model`)
- Parses `content[0].text` from Bedrock response
- Falls back gracefully if JSON parse fails
- Returns structured dict

### `scripts/deploy_lambda.py`
boto3 script (run in PowerShell) that does the full one-time setup:

1. Create IAM role `case-analysis-bedrock-role` with Lambda trust policy
2. Attach inline policy: `bedrock:InvokeModel` on `global.anthropic.claude-sonnet-4-6`
3. Zip `lambda/case_analysis/handler.py`
4. Create Lambda function `case-analysis-bedrock` (Python 3.12, 30s timeout, 256MB)
5. Create REST API Gateway `collections-api`
6. Create resource `/analyze`, method `POST`, Lambda proxy integration
7. Deploy to stage `prod`
8. Create usage plan + API key, link to stage
9. Print: API Gateway URL + API key value

### `n8n/workflows/08_wf_case_analysis.json`
- Delete node: `Call AWS Bedrock Claude`
- Delete node: `Parse AI Response`
- Add node: `Call Analysis Lambda` — HTTP Request, POST, JSON body, `x-api-key` header
- Connect: `Build Bedrock Prompt` → `Call Analysis Lambda` → `Write Resolution Path`

### `docker-compose.yml`
Remove from n8n environment:
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_REGION`
- `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`

---

## What Does NOT Change

- `Build Bedrock Prompt` Code node — prompt construction stays in n8n
- `Write Resolution Path` Postgres node — reads `$json.ai_resolution_path`, `$json.ai_case_summary`, `$json.loan_id` — Lambda returns these exact field names
- `Get Full Case Thread` Postgres node
- `Trigger Tele Rehab` Execute Workflow node
- All other 10 workflows — untouched

---

## Deployment Steps (one-time)

```
PowerShell: python scripts/deploy_lambda.py
```

Copy printed API Gateway URL + API key into `.env`:
```
CASE_ANALYSIS_API_URL=https://<id>.execute-api.ap-south-1.amazonaws.com/prod/analyze
CASE_ANALYSIS_API_KEY=<key>
```

Then re-import and re-wire workflows:
```bash
# Git Bash
bash n8n/import.sh
```
```
PowerShell: python scripts/setup_n8n.py
PowerShell: python scripts/activate_workflows.py
```

---

## Out of Scope

- Moving prompt construction into Lambda (stays in n8n for now)
- Lambda versioning / aliases
- CloudWatch alarms
- Retry logic on Bedrock throttling
