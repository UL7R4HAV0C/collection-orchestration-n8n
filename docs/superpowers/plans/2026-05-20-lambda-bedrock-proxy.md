# Lambda Bedrock Proxy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the 60-line manual SigV4 Code node in `wf_case_analysis` with an AWS Lambda behind API Gateway, so n8n makes a plain HTTP POST with an API key header — no AWS signing code in n8n.

**Architecture:** Lambda (`case-analysis-bedrock`, Python 3.12, ap-south-1) receives `{loan_id, system_prompt, user_prompt}`, calls Bedrock `global.anthropic.claude-sonnet-4-6`, parses the JSON response, and returns `{loan_id, ai_resolution_path, ai_case_summary, tele_brief, priority}`. API Gateway REST API (`collections-api`) exposes `POST /analyze` with `x-api-key` auth. n8n calls it via an HTTP Request node using an `httpHeaderAuth` credential.

**Tech Stack:** Python 3.12 (Lambda), boto3 (Bedrock + deploy script), API Gateway REST API, n8n HTTP Request node, n8n httpHeaderAuth credential

---

## File Map

| Action | File | Purpose |
|---|---|---|
| Create | `lambda/case_analysis/handler.py` | Lambda function — calls Bedrock, parses response |
| Create | `lambda/case_analysis/test_handler.py` | Unit tests for handler (mock boto3) |
| Create | `scripts/deploy_lambda.py` | One-shot boto3 script: IAM role + Lambda + API Gateway + API key |
| Modify | `n8n/workflows/08_wf_case_analysis.json` | Remove 2 Code nodes, add HTTP Request node, fix connections |
| Modify | `scripts/setup_n8n.py` | Add "Case Analysis API Key" credential + CASE_ANALYSIS_API_URL variable |
| Modify | `docker-compose.yml` | Remove AWS env vars from n8n block |
| Modify | `.env.example` | Add CASE_ANALYSIS_API_URL + CASE_ANALYSIS_API_KEY |

---

## Task 1: Lambda Handler

**Files:**
- Create: `lambda/case_analysis/handler.py`
- Create: `lambda/case_analysis/test_handler.py`

- [ ] **Step 1: Create directory**

```bash
# WSL
mkdir -p ./lambda/case_analysis
```

- [ ] **Step 2: Write the failing tests**

Create `lambda/case_analysis/test_handler.py`:

```python
import json
import sys
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, '.')
from handler import lambda_handler


def _make_event(body_dict):
    return {'body': json.dumps(body_dict)}


def _bedrock_response(content_text):
    mock_body = MagicMock()
    mock_body.read.return_value = json.dumps(
        {'content': [{'type': 'text', 'text': content_text}]}
    ).encode()
    return {'body': mock_body}


class TestLambdaHandler(unittest.TestCase):

    @patch('handler.boto3.client')
    def test_success_returns_structured_fields(self, mock_client):
        ai_output = json.dumps({
            'resolution_path': 'NACH_REREGISTER',
            'case_summary': 'Account seized by court.',
            'tele_brief': 'Re-register NACH on ICICI.',
            'priority': 'HIGH'
        })
        mock_client.return_value.invoke_model.return_value = _bedrock_response(ai_output)

        response = lambda_handler(_make_event({
            'loan_id': 'LOAN-PK-2024-001',
            'system_prompt': 'You are an analyst.',
            'user_prompt': 'Analyze this case.'
        }), None)

        body = json.loads(response['body'])
        self.assertEqual(response['statusCode'], 200)
        self.assertEqual(body['loan_id'], 'LOAN-PK-2024-001')
        self.assertEqual(body['ai_resolution_path'], 'NACH_REREGISTER')
        self.assertEqual(body['ai_case_summary'], 'Account seized by court.')
        self.assertEqual(body['tele_brief'], 'Re-register NACH on ICICI.')
        self.assertEqual(body['priority'], 'HIGH')

    @patch('handler.boto3.client')
    def test_invalid_json_from_bedrock_uses_fallback(self, mock_client):
        mock_client.return_value.invoke_model.return_value = _bedrock_response('not valid json {{')

        response = lambda_handler(_make_event({
            'loan_id': 'LOAN-001',
            'system_prompt': 'sys',
            'user_prompt': 'usr'
        }), None)

        body = json.loads(response['body'])
        self.assertEqual(response['statusCode'], 200)
        self.assertEqual(body['ai_resolution_path'], 'NACH_REREGISTER')
        self.assertIn('not valid json', body['ai_case_summary'])
        self.assertEqual(body['priority'], 'MEDIUM')

    @patch('handler.boto3.client')
    def test_bedrock_exception_returns_500(self, mock_client):
        mock_client.return_value.invoke_model.side_effect = Exception('Throttled')

        response = lambda_handler(_make_event({
            'loan_id': 'LOAN-001',
            'system_prompt': 'sys',
            'user_prompt': 'usr'
        }), None)

        self.assertEqual(response['statusCode'], 500)
        body = json.loads(response['body'])
        self.assertIn('Throttled', body['error'])

    def test_missing_required_field_returns_400(self):
        response = lambda_handler(_make_event({'loan_id': 'LOAN-001'}), None)

        self.assertEqual(response['statusCode'], 400)
        body = json.loads(response['body'])
        self.assertIn('error', body)


if __name__ == '__main__':
    unittest.main()
```

- [ ] **Step 3: Run tests — confirm they fail**

```bash
# WSL — from lambda/case_analysis/
cd ./lambda/case_analysis
python -m pytest test_handler.py -v
```

Expected: `ModuleNotFoundError: No module named 'handler'`

- [ ] **Step 4: Write the handler**

Create `lambda/case_analysis/handler.py`:

```python
import json
import boto3

MODEL_ID = 'global.anthropic.claude-sonnet-4-6'
REGION = 'ap-south-1'


def lambda_handler(event, context):
    try:
        body = json.loads(event.get('body') or '{}')
        loan_id = body['loan_id']
        system_prompt = body['system_prompt']
        user_prompt = body['user_prompt']
    except KeyError as e:
        return _response(400, {'error': f'Missing required field: {e}'})
    except json.JSONDecodeError as e:
        return _response(400, {'error': f'Invalid JSON body: {e}'})

    try:
        client = boto3.client('bedrock-runtime', region_name=REGION)
        raw = client.invoke_model(
            modelId=MODEL_ID,
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 1024,
                'system': system_prompt,
                'messages': [{'role': 'user', 'content': user_prompt}]
            }),
            contentType='application/json',
            accept='application/json'
        )

        response_body = json.loads(raw['body'].read())
        content_text = response_body['content'][0]['text']

        try:
            parsed = json.loads(content_text)
        except json.JSONDecodeError:
            parsed = {
                'resolution_path': 'NACH_REREGISTER',
                'case_summary': content_text[:200],
                'tele_brief': 'Assist customer with NACH re-registration.',
                'priority': 'MEDIUM'
            }

        return _response(200, {
            'loan_id': loan_id,
            'ai_resolution_path': parsed.get('resolution_path', 'NACH_REREGISTER'),
            'ai_case_summary': parsed.get('case_summary', ''),
            'tele_brief': parsed.get('tele_brief', ''),
            'priority': parsed.get('priority', 'MEDIUM')
        })

    except Exception as e:
        return _response(500, {'error': str(e)})


def _response(status_code, body_dict):
    return {
        'statusCode': status_code,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps(body_dict)
    }
```

- [ ] **Step 5: Run tests — confirm they pass**

```bash
# WSL — from lambda/case_analysis/
python -m pytest test_handler.py -v
```

Expected:
```
test_success_returns_structured_fields PASSED
test_invalid_json_from_bedrock_uses_fallback PASSED
test_bedrock_exception_returns_500 PASSED
test_missing_required_field_returns_400 PASSED
4 passed
```

- [ ] **Step 6: Commit**

```bash
# Git Bash — from repo root
git add lambda/case_analysis/handler.py lambda/case_analysis/test_handler.py
git commit -m "feat: add Lambda handler for Bedrock case analysis

Receives {loan_id, system_prompt, user_prompt}, calls Bedrock
global.anthropic.claude-sonnet-4-6, returns structured
{ai_resolution_path, ai_case_summary, tele_brief, priority}.
Falls back to NACH_REREGISTER on unparseable Bedrock output.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 2: Deploy Script

**Files:**
- Create: `scripts/deploy_lambda.py`

- [ ] **Step 1: Write deploy_lambda.py**

Create `scripts/deploy_lambda.py`:

```python
"""
deploy_lambda.py

One-shot boto3 script: creates IAM role, Lambda, API Gateway REST API,
usage plan, and API key for the Bedrock case analysis proxy.

Run from repo root:
  PowerShell: python scripts/deploy_lambda.py

Prints CASE_ANALYSIS_API_URL and CASE_ANALYSIS_API_KEY at the end.
Add them to .env, set CASE_ANALYSIS_API_URL in n8n Settings → Variables,
then run: python scripts/setup_n8n.py
"""

import boto3
import json
import os
import sys
import time
import zipfile
import io

REGION = 'ap-south-1'
LAMBDA_NAME = 'case-analysis-bedrock'
ROLE_NAME = 'case-analysis-bedrock-role'
API_NAME = 'collections-api'
STAGE_NAME = 'prod'


def load_env():
    env_path = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', '.env'))
    if not os.path.exists(env_path):
        print('ERROR: .env not found. Run from repo root.')
        sys.exit(1)
    env = {}
    with open(env_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, _, v = line.partition('=')
            env[k.strip()] = v.strip()
    return env


def zip_handler():
    handler_path = os.path.normpath(
        os.path.join(os.path.dirname(__file__), '..', 'lambda', 'case_analysis', 'handler.py')
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(handler_path, 'handler.py')
    buf.seek(0)
    return buf.read()


def get_or_create_role(iam):
    try:
        role = iam.get_role(RoleName=ROLE_NAME)
        print(f'  ✓ IAM role exists: {ROLE_NAME}')
        return role['Role']['Arn']
    except iam.exceptions.NoSuchEntityException:
        pass

    trust = json.dumps({
        'Version': '2012-10-17',
        'Statement': [{'Effect': 'Allow', 'Principal': {'Service': 'lambda.amazonaws.com'},
                       'Action': 'sts:AssumeRole'}]
    })
    role = iam.create_role(RoleName=ROLE_NAME, AssumeRolePolicyDocument=trust,
                           Description='Lambda role for Bedrock case analysis')
    role_arn = role['Role']['Arn']

    iam.attach_role_policy(RoleName=ROLE_NAME,
                           PolicyArn='arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole')
    iam.put_role_policy(
        RoleName=ROLE_NAME,
        PolicyName='bedrock-invoke',
        PolicyDocument=json.dumps({
            'Version': '2012-10-17',
            'Statement': [{'Effect': 'Allow', 'Action': 'bedrock:InvokeModel',
                           'Resource': f'arn:aws:bedrock:{REGION}::foundation-model/*'}]
        })
    )
    print(f'  ✓ IAM role created: {ROLE_NAME}')
    print('  Waiting 15s for IAM propagation...')
    time.sleep(15)
    return role_arn


def deploy_lambda(lam, role_arn, zip_bytes):
    try:
        lam.get_function(FunctionName=LAMBDA_NAME)
        lam.update_function_code(FunctionName=LAMBDA_NAME, ZipFile=zip_bytes)
        fn = lam.get_function_configuration(FunctionName=LAMBDA_NAME)
        print(f'  ✓ Lambda updated: {LAMBDA_NAME}')
        return fn['FunctionArn']
    except lam.exceptions.ResourceNotFoundException:
        pass

    resp = lam.create_function(
        FunctionName=LAMBDA_NAME,
        Runtime='python3.12',
        Role=role_arn,
        Handler='handler.lambda_handler',
        Code={'ZipFile': zip_bytes},
        Timeout=30,
        MemorySize=256,
        Description='Bedrock case analysis proxy for n8n collections workflow'
    )
    print(f'  ✓ Lambda created: {LAMBDA_NAME}')
    return resp['FunctionArn']


def setup_api_gateway(apigw, lam, account_id, lambda_arn):
    apis = apigw.get_rest_apis()['items']
    existing_api = next((a for a in apis if a['name'] == API_NAME), None)

    if existing_api:
        api_id = existing_api['id']
        print(f'  ✓ API Gateway exists: {API_NAME} (id={api_id})')
    else:
        api = apigw.create_rest_api(
            name=API_NAME,
            description='Collections orchestration REST API',
            endpointConfiguration={'types': ['REGIONAL']}
        )
        api_id = api['id']
        print(f'  ✓ API Gateway created: {API_NAME} (id={api_id})')

    resources = apigw.get_resources(restApiId=api_id)['items']
    root = next(r for r in resources if r['path'] == '/')
    analyze = next((r for r in resources if r.get('pathPart') == 'analyze'), None)

    if not analyze:
        analyze = apigw.create_resource(restApiId=api_id, parentId=root['id'], pathPart='analyze')
        print('  ✓ Resource /analyze created')
    else:
        print('  ✓ Resource /analyze exists')

    try:
        apigw.get_method(restApiId=api_id, resourceId=analyze['id'], httpMethod='POST')
        print('  ✓ POST method exists')
    except apigw.exceptions.NotFoundException:
        apigw.put_method(restApiId=api_id, resourceId=analyze['id'],
                         httpMethod='POST', authorizationType='NONE', apiKeyRequired=True)

        lambda_uri = (
            f'arn:aws:apigateway:{REGION}:lambda:path/2015-03-31/functions/'
            f'{lambda_arn}/invocations'
        )
        apigw.put_integration(restApiId=api_id, resourceId=analyze['id'],
                              httpMethod='POST', type='AWS_PROXY',
                              integrationHttpMethod='POST', uri=lambda_uri)

        try:
            lam.add_permission(
                FunctionName=LAMBDA_NAME,
                StatementId='apigateway-invoke',
                Action='lambda:InvokeFunction',
                Principal='apigateway.amazonaws.com',
                SourceArn=f'arn:aws:execute-api:{REGION}:{account_id}:{api_id}/*/POST/analyze'
            )
        except lam.exceptions.ResourceConflictException:
            pass
        print('  ✓ POST method + Lambda proxy integration created')

    apigw.create_deployment(restApiId=api_id, stageName=STAGE_NAME)
    print(f'  ✓ Deployed to stage: {STAGE_NAME}')

    plans = apigw.get_usage_plans()['items']
    plan = next((p for p in plans if p['name'] == 'collections-plan'), None)
    if not plan:
        plan = apigw.create_usage_plan(
            name='collections-plan',
            apiStages=[{'apiId': api_id, 'stage': STAGE_NAME}]
        )
        print('  ✓ Usage plan created')
    else:
        print('  ✓ Usage plan exists')

    keys = apigw.get_api_keys(includeValues=True)['items']
    key = next((k for k in keys if k['name'] == 'collections-key'), None)
    if not key:
        key = apigw.create_api_key(name='collections-key', enabled=True)
        apigw.create_usage_plan_key(usagePlanId=plan['id'], keyId=key['id'], keyType='API_KEY')
        print('  ✓ API key created')
    else:
        print('  ✓ API key exists')

    key_detail = apigw.get_api_key(apiKey=key['id'], includeValue=True)
    api_url = f'https://{api_id}.execute-api.{REGION}.amazonaws.com/{STAGE_NAME}/analyze'
    return api_url, key_detail['value']


def main():
    env = load_env()
    account_id = env.get('AWS_ACCOUNT_ID', '')
    region = env.get('REGION', REGION)

    session = boto3.Session(
        aws_access_key_id=env['AWS_ACCESS_KEY_ID'],
        aws_secret_access_key=env['AWS_SECRET_ACCESS_KEY'],
        region_name=region
    )
    iam = session.client('iam')
    lam = session.client('lambda', region_name=region)
    apigw = session.client('apigateway', region_name=region)

    print('─' * 50)
    print('Step 1: IAM Role')
    print('─' * 50)
    role_arn = get_or_create_role(iam)

    print()
    print('─' * 50)
    print('Step 2: Lambda Function')
    print('─' * 50)
    lambda_arn = deploy_lambda(lam, role_arn, zip_handler())

    print()
    print('─' * 50)
    print('Step 3: API Gateway')
    print('─' * 50)
    api_url, api_key_value = setup_api_gateway(apigw, lam, account_id, lambda_arn)

    print()
    print('─' * 50)
    print('Done! Add these to .env:')
    print('─' * 50)
    print(f'CASE_ANALYSIS_API_URL={api_url}')
    print(f'CASE_ANALYSIS_API_KEY={api_key_value}')
    print()
    print('Then:')
    print('  1. Set CASE_ANALYSIS_API_URL in n8n Settings → Variables')
    print('  2. PowerShell: python scripts/setup_n8n.py')


if __name__ == '__main__':
    main()
```

- [ ] **Step 2: Commit**

```bash
# Git Bash
git add scripts/deploy_lambda.py
git commit -m "feat: add deploy_lambda.py — IAM + Lambda + API Gateway one-shot setup

Creates case-analysis-bedrock Lambda, collections-api Gateway,
usage plan and API key in ap-south-1. Prints URL and key to add to .env.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 3: Update wf_case_analysis Workflow JSON

**Files:**
- Modify: `n8n/workflows/08_wf_case_analysis.json`

Current nodes to remove: `Call AWS Bedrock Claude` (id: `b8c9d0e1-0008-0008-0008-000000000004`), `Parse AI Response` (id: `b8c9d0e1-0008-0008-0008-000000000005`)

New node to add: `Call Analysis Lambda` at position `[940, 300]`

Current connections to remove: `Build Bedrock Prompt → Call AWS Bedrock Claude`, `Call AWS Bedrock Claude → Parse AI Response`, `Parse AI Response → Write Resolution Path`

New connections to add: `Build Bedrock Prompt → Call Analysis Lambda`, `Call Analysis Lambda → Write Resolution Path`

- [ ] **Step 1: Remove the two Code nodes from the nodes array**

Read `n8n/workflows/08_wf_case_analysis.json`. In the `nodes` array, delete the two objects where `"name"` is `"Call AWS Bedrock Claude"` and `"name"` is `"Parse AI Response"`.

- [ ] **Step 2: Add the HTTP Request node**

In the `nodes` array, add this object (after `Build Bedrock Prompt`):

```json
{
  "id": "b8c9d0e1-0008-0008-0008-000000000008",
  "name": "Call Analysis Lambda",
  "type": "n8n-nodes-base.httpRequest",
  "typeVersion": 4.2,
  "position": [940, 300],
  "parameters": {
    "method": "POST",
    "url": "={{ $vars.CASE_ANALYSIS_API_URL }}",
    "authentication": "predefinedCredentialType",
    "nodeCredentialType": "httpHeaderAuth",
    "sendBody": true,
    "contentType": "json",
    "bodyParameters": {
      "parameters": [
        {"name": "loan_id", "value": "={{ $json.loan_id }}"},
        {"name": "system_prompt", "value": "={{ $json.system_prompt }}"},
        {"name": "user_prompt", "value": "={{ $json.user_prompt }}"}
      ]
    },
    "options": {}
  },
  "credentials": {
    "httpHeaderAuth": {
      "id": "REPLACE_AFTER_SETUP",
      "name": "Case Analysis API Key"
    }
  }
}
```

- [ ] **Step 3: Fix the connections**

In the `connections` object:

Replace the `"Build Bedrock Prompt"` entry:
```json
"Build Bedrock Prompt": {
  "main": [[{"node": "Call Analysis Lambda", "type": "main", "index": 0}]]
}
```

Remove the entries for `"Call AWS Bedrock Claude"` and `"Parse AI Response"` entirely.

Add a new entry:
```json
"Call Analysis Lambda": {
  "main": [[{"node": "Write Resolution Path", "type": "main", "index": 0}]]
}
```

- [ ] **Step 4: Verify the JSON is valid**

```bash
# WSL
python3 -c "import json; json.load(open('./n8n/workflows/08_wf_case_analysis.json', encoding='utf-8')); print('valid')"
```

Expected: `valid`

- [ ] **Step 5: Verify node count**

```bash
# WSL
python3 -c "
import json
with open('./n8n/workflows/08_wf_case_analysis.json', encoding='utf-8') as f:
    wf = json.load(f)
for n in wf['nodes']:
    print(n['name'], '--', n['type'])
print()
print('connections:', list(wf['connections'].keys()))
"
```

Expected output:
```
Called after COLLECTED -- n8n-nodes-base.executeWorkflowTrigger
Get Full Case Thread -- n8n-nodes-base.postgres
Build Bedrock Prompt -- n8n-nodes-base.code
Call Analysis Lambda -- n8n-nodes-base.httpRequest
Write Resolution Path -- n8n-nodes-base.postgres
Trigger Tele Rehab -- n8n-nodes-base.executeWorkflow

connections: ['Called after COLLECTED', 'Get Full Case Thread', 'Build Bedrock Prompt', 'Call Analysis Lambda', 'Write Resolution Path']
```

- [ ] **Step 6: Commit**

```bash
# Git Bash
git add n8n/workflows/08_wf_case_analysis.json
git commit -m "feat: replace SigV4 Code node with HTTP Request to Lambda in wf_case_analysis

Removes 'Call AWS Bedrock Claude' and 'Parse AI Response' Code nodes.
Adds 'Call Analysis Lambda' HTTP Request node — POST to API Gateway
with httpHeaderAuth credential 'Case Analysis API Key'.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 4: Update setup_n8n.py

**Files:**
- Modify: `scripts/setup_n8n.py`

Two changes: add "Case Analysis API Key" credential to `CREDENTIALS`, add `CASE_ANALYSIS_API_URL` to `N8N_VARIABLES`.

- [ ] **Step 1: Add credential to CREDENTIALS list**

In `scripts/setup_n8n.py`, find the `CREDENTIALS` list. Add this entry after the Sarvam AI entry:

```python
    {
        "name": "Case Analysis API Key",
        "type": "httpHeaderAuth",
        "check_keys": ["CASE_ANALYSIS_API_KEY"],
        "build_data": lambda e: {
            "name": "x-api-key",
            "value": e["CASE_ANALYSIS_API_KEY"],
        },
    },
```

- [ ] **Step 2: Add variable to N8N_VARIABLES list**

In `scripts/setup_n8n.py`, find the `N8N_VARIABLES` list. Add this entry:

```python
    {"key": "CASE_ANALYSIS_API_URL", "env_key": "CASE_ANALYSIS_API_URL"},
```

- [ ] **Step 3: Add CASE_ANALYSIS_API_KEY to PLACEHOLDERS set**

Find the `PLACEHOLDERS` set. Add:
```python
    "replace_with_api_gateway_url",
    "replace_with_api_key",
```

- [ ] **Step 4: Verify the script is syntactically valid**

```bash
# WSL
python3 -c "import ast; ast.parse(open('./scripts/setup_n8n.py', encoding='utf-8').read()); print('syntax ok')"
```

Expected: `syntax ok`

- [ ] **Step 5: Commit**

```bash
# Git Bash
git add scripts/setup_n8n.py
git commit -m "feat: add Case Analysis API Key credential and variable to setup_n8n.py

Adds httpHeaderAuth credential 'Case Analysis API Key' (x-api-key header)
and CASE_ANALYSIS_API_URL n8n variable to the automated setup script.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 5: Update docker-compose.yml and .env.example

**Files:**
- Modify: `docker-compose.yml`
- Modify: `.env.example`

- [ ] **Step 1: Update docker-compose.yml**

Remove these 4 lines from the n8n `environment` block:
```yaml
      - AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}
      - AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}
      - AWS_REGION=${REGION}
      - N8N_BLOCK_ENV_ACCESS_IN_NODE=false
```

- [ ] **Step 2: Update .env.example**

Add these two lines after the AWS block:

```env
# Case Analysis Lambda — from deploy_lambda.py output
CASE_ANALYSIS_API_URL=https://replace.execute-api.ap-south-1.amazonaws.com/prod/analyze
CASE_ANALYSIS_API_KEY=replace_with_api_key
```

- [ ] **Step 3: Verify docker-compose.yml is valid YAML**

```bash
# WSL
python3 -c "import yaml; yaml.safe_load(open('./docker-compose.yml', encoding='utf-8')); print('valid yaml')"
```

Expected: `valid yaml` (install pyyaml if needed: `pip install pyyaml`)

- [ ] **Step 4: Commit**

```bash
# Git Bash
git add docker-compose.yml .env.example
git commit -m "chore: remove AWS env vars from n8n container, add Lambda API vars to .env.example

n8n no longer needs AWS_ACCESS_KEY_ID/SECRET for Bedrock signing.
CASE_ANALYSIS_API_URL and CASE_ANALYSIS_API_KEY replace them.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 6: Update SETUP.md and open-decisions.md

**Files:**
- Modify: `docs/open-decisions.md`
- Modify: `SETUP.md`

- [ ] **Step 1: Update open-decisions.md Issue #1**

Find the Issue #1 section. Update `**Status:**` line to:
```
**Status:** ✅ Fixed — Lambda proxy via API Gateway (Option C)
```

Update the summary table row for Issue #1:
```
| 1 | Bedrock SigV4 | ✅ Fixed (Lambda + API Gateway) | — | — |
```

- [ ] **Step 2: Update SETUP.md**

In the **Script Reference** table, add a row:
```
| `python scripts/deploy_lambda.py` | PowerShell | Creates Lambda + API Gateway + API key | Run once; prints CASE_ANALYSIS_API_URL and CASE_ANALYSIS_API_KEY |
```

In the **First-Time Setup** section, add a Step 6.5 (between Step 6 and Step 7):

```markdown
### Step 6.5 — Deploy case analysis Lambda

```
PowerShell: python scripts/deploy_lambda.py
```

Copy the printed `CASE_ANALYSIS_API_URL` and `CASE_ANALYSIS_API_KEY` into `.env`.

Also set `CASE_ANALYSIS_API_URL` in n8n UI → **Settings → Variables** (same as `WEBHOOK_URL`).
```

- [ ] **Step 3: Commit**

```bash
# Git Bash
git add docs/open-decisions.md SETUP.md
git commit -m "docs: mark Bedrock SigV4 issue resolved via Lambda proxy, update SETUP.md

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 7: End-to-End Test

After completing all above tasks, run the full deploy and test sequence.

- [ ] **Step 1: Deploy the Lambda and API Gateway**

```
# PowerShell
python scripts/deploy_lambda.py
```

Expected output:
```
Step 1: IAM Role
  ✓ IAM role created: case-analysis-bedrock-role
  Waiting 15s for IAM propagation...

Step 2: Lambda Function
  ✓ Lambda created: case-analysis-bedrock

Step 3: API Gateway
  ✓ API Gateway created: collections-api (id=xxxxxxxxxx)
  ✓ Resource /analyze created
  ✓ POST method + Lambda proxy integration created
  ✓ Deployed to stage: prod
  ✓ Usage plan created
  ✓ API key created

Done! Add these to .env:
CASE_ANALYSIS_API_URL=https://xxxxxxxxxx.execute-api.ap-south-1.amazonaws.com/prod/analyze
CASE_ANALYSIS_API_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- [ ] **Step 2: Add URL and key to .env**

Open `.env`, add the two printed values.

- [ ] **Step 3: Set CASE_ANALYSIS_API_URL in n8n Settings → Variables**

Open http://localhost:5679 → Settings → Variables → Add `CASE_ANALYSIS_API_URL` = the API Gateway URL.

- [ ] **Step 4: Run setup_n8n.py to create credential and wire workflow**

```
# PowerShell
python scripts/setup_n8n.py
```

Expected: `✓ Case Analysis API Key — created` (Step 2), then workflow node `Call Analysis Lambda` patched (Step 3).

- [ ] **Step 5: Re-import and activate workflows**

```bash
# Git Bash
bash n8n/import.sh
```
```
# PowerShell
python scripts/activate_workflows.py
```

Expected: `wf_case_analysis` shows `UPDATED (200)` then `✓`.

- [ ] **Step 6: Smoke test the Lambda directly**

```bash
# Git Bash — replace with your actual URL and key
curl -s -X POST "https://YOUR_API_URL/analyze" \
  -H "Content-Type: application/json" \
  -H "x-api-key: YOUR_API_KEY" \
  -d '{
    "loan_id": "LOAN-PK-2024-001",
    "system_prompt": "You are an AI collections case analyst. Respond ONLY with valid JSON.",
    "user_prompt": "Analyze: LOAN-PK-2024-001, NACH return RTRN-005, account seized. Respond: {\"resolution_path\":\"NACH_REREGISTER\",\"case_summary\":\"test\",\"tele_brief\":\"test\",\"priority\":\"HIGH\"}"
  }' | python3 -m json.tool
```

Expected:
```json
{
  "loan_id": "LOAN-PK-2024-001",
  "ai_resolution_path": "NACH_REREGISTER",
  "ai_case_summary": "...",
  "tele_brief": "...",
  "priority": "HIGH"
}
```

- [ ] **Step 7: Full E2E test — trigger the case analysis step**

Reset the demo case to `COLLECTED` state:

```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "
UPDATE case_state SET
  case_status = 'COLLECTED',
  field_status = 'COLLECTED',
  field_receipt_number = 'RCP-001',
  reason_code = 'CUSTOMER_STATED_ACCT_SEIZED',
  ocr_bank_detected = 'HDFC',
  ocr_confidence = 0.95,
  ocr_classification = 'ACCOUNT_SEIZED',
  ocr_extracted_text = 'Your account has been seized under court order'
WHERE loan_id = 'LOAN-PK-2024-001';"
```

Then trigger wf_case_analysis via the field-collected webhook:

```bash
# Git Bash
curl -s "http://localhost:5679/webhook/field-collected?loan_id=LOAN-PK-2024-001"
```

Wait ~10 seconds, then check DB for AI output:

```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "
SELECT case_status, ai_resolution_path, ai_case_summary, tele_brief
FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
```

Expected: `case_status = REHAB_ALLOCATED`, `ai_resolution_path = NACH_REREGISTER` (or another valid value), non-empty `ai_case_summary` and `tele_brief`.

- [ ] **Step 8: Commit final state**

```bash
# Git Bash
git add .
git commit -m "chore: final Lambda Bedrock proxy integration — e2e verified

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```
