import json
import os
import boto3

MODEL_ID = 'global.anthropic.claude-sonnet-4-6'
REGION = 'ap-south-1'

_client = boto3.client('bedrock-runtime', region_name=REGION)

# Load prompt template once at cold start — /var/task/config/prompts/...
_PROMPT_PATH = os.path.join(
    os.path.dirname(__file__), 'config', 'prompts', 'case-analysis-prompt.json'
)
with open(_PROMPT_PATH, encoding='utf-8') as _f:
    _template_text = (
        json.load(_f)['variants'][0]['templateConfiguration']['text']['text']
    )

# Split at ## Case Data: everything above = system prompt, below = user message template
_SPLIT = '## Case Data'
_split_idx = _template_text.index(_SPLIT)
_SYSTEM_PROMPT = _template_text[:_split_idx].strip()
_USER_TEMPLATE = _template_text[_split_idx:].strip()

REQUIRED_FIELDS = ['loan_id', 'customer_name', 'nach_return_code']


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
        raw = _client.invoke_model(
            modelId=MODEL_ID,
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 1024,
                'system': _SYSTEM_PROMPT,
                'messages': [{'role': 'user', 'content': user_message}]
            }),
            contentType='application/json',
            accept='application/json'
        )

        content_text = json.loads(raw['body'].read())['content'][0]['text']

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
