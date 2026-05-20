import json
import boto3

MODEL_ID = 'global.anthropic.claude-sonnet-4-6'
REGION = 'ap-south-1'

_client = boto3.client('bedrock-runtime', region_name=REGION)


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
        raw = _client.invoke_model(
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

        # Strip markdown code fences if Claude wrapped the JSON
        clean = content_text.strip()
        if clean.startswith('```'):
            clean = clean.split('\n', 1)[-1]  # remove ```json line
            clean = clean.rsplit('```', 1)[0].strip()  # remove closing ```

        try:
            parsed = json.loads(clean)
            if not isinstance(parsed, dict):
                parsed = {
                    'resolution_path': 'NACH_REREGISTER',
                    'case_summary': clean[:200],
                    'tele_brief': 'Assist customer with NACH re-registration.',
                    'priority': 'MEDIUM'
                }
        except json.JSONDecodeError:
            parsed = {
                'resolution_path': 'NACH_REREGISTER',
                'case_summary': clean[:200],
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
