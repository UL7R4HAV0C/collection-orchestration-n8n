import json
import os
import boto3

MODEL_ID = 'global.anthropic.claude-sonnet-4-6'
REGION = 'ap-south-1'

_bedrock = boto3.client('bedrock-runtime', region_name=REGION)
_agent = boto3.client('bedrock-agent', region_name=REGION)

REQUIRED_FIELDS = ['loan_id', 'customer_name', 'nach_return_code']
_SPLIT = '## Case Data'

# BEDROCK_PROMPT_VERSION defaults to DRAFT (latest editable).
# Set to a number e.g. "1" in Lambda env vars to pin a stable version for rollback.
_PROMPT_ARN = os.environ['BEDROCK_PROMPT_ARN']
_PROMPT_VERSION = os.environ.get('BEDROCK_PROMPT_VERSION', 'DRAFT')


def _load_prompt():
    resp = _agent.get_prompt(
        promptIdentifier=_PROMPT_ARN,
        promptVersion=_PROMPT_VERSION
    )
    text = resp['variants'][0]['templateConfiguration']['text']['text']
    idx = text.index(_SPLIT)
    return text[:idx].strip(), text[idx:].strip()


# Fetch at cold start — cached for the lifetime of this Lambda container.
# To pick up a DRAFT change without a code deploy, force a cold start by
# updating any Lambda env var (e.g. bump a CACHE_BUST value).
_SYSTEM_PROMPT, _USER_TEMPLATE = _load_prompt()


def _fill(template, data):
    for key, value in data.items():
        template = template.replace('{{' + key + '}}', str(value) if value is not None else '')
    return template


def lambda_handler(event, context):
    try:
        body = json.loads(event.get('body') or '{}')
        for field in REQUIRED_FIELDS:
            if field not in body:
                raise KeyError(field)
        loan_id = body['loan_id']
    except KeyError as e:
        return _response(400, {'error': f'Missing required field: {e}'})
    except json.JSONDecodeError as e:
        return _response(400, {'error': f'Invalid JSON body: {e}'})

    user_message = _fill(_USER_TEMPLATE, body)

    try:
        resp = _bedrock.converse(
            modelId=MODEL_ID,
            system=[{'text': _SYSTEM_PROMPT}],
            messages=[{'role': 'user', 'content': [{'text': user_message}]}],
            inferenceConfig={'maxTokens': 1024}
        )

        content_text = resp['output']['message']['content'][0]['text']

        clean = content_text.strip()
        if clean.startswith('```'):
            clean = clean.split('\n', 1)[-1]
            clean = clean.rsplit('```', 1)[0].strip()

        try:
            parsed = json.loads(clean)
            if not isinstance(parsed, dict):
                raise ValueError('not a dict')
        except (json.JSONDecodeError, ValueError):
            parsed = {
                'resolution_path': 'MANUAL_REVIEW',
                'case_summary': clean[:200],
                'tele_brief': 'Manual review required.',
                'priority': 'MEDIUM'
            }

        return _response(200, {
            'loan_id': loan_id,
            'ai_resolution_path': parsed.get('resolution_path', 'MANUAL_REVIEW'),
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
