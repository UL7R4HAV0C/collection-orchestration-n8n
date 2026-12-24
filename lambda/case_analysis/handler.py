import json
import os
import re
import base64
import urllib.request
from datetime import datetime

import boto3

MODEL_ID = 'global.anthropic.claude-sonnet-4-6'
REGION   = 'ap-south-1'
S3_BUCKET = os.environ.get('S3_BUCKET', '')

_bedrock = boto3.client('bedrock-runtime', region_name=REGION)
_agent   = boto3.client('bedrock-agent',   region_name=REGION)
_s3      = boto3.client('s3', region_name=REGION)

# BEDROCK_PROMPT_VERSION / VOICE_PROMPT_VERSION default to DRAFT.
# Set to a version number (e.g. "1") in Lambda env vars to pin for rollback.

_PROMPTS = {}  # prompt_name → (system_prompt, user_template)


def _fetch_prompt(arn_env_key, version_env_key):
    arn = os.environ.get(arn_env_key)
    if not arn:
        return None
    version = os.environ.get(version_env_key, 'DRAFT')
    resp = _agent.get_prompt(promptIdentifier=arn, promptVersion=version)
    text = resp['variants'][0]['templateConfiguration']['text']['text']
    # Split at the input section marker — prompts use either heading
    for marker in ('## Input', '## Case Data'):
        if marker in text:
            idx = text.index(marker)
            return text[:idx].strip(), text[idx:].strip()
    return text.strip(), ''


def _load_prompts():
    case = _fetch_prompt('CASE_ANALYSIS_PROMPT_ARN', 'CASE_ANALYSIS_PROMPT_VERSION')
    if case:
        _PROMPTS['case_analysis'] = case

    voice = _fetch_prompt('VOICE_ANALYSIS_PROMPT_ARN', 'VOICE_PROMPT_VERSION')
    if voice:
        _PROMPTS['voice_analysis'] = voice

    ocr = _fetch_prompt('OCR_ANALYSIS_PROMPT_ARN', 'OCR_PROMPT_VERSION')
    if ocr:
        _PROMPTS['ocr_analysis'] = ocr


# Fetch at cold start — cached for the container lifetime.
# To pick up a DRAFT change: update any Lambda env var to force a cold start.
_load_prompts()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fill(template, data):
    for key, value in data.items():
        template = template.replace('{{' + key + '}}', str(value) if value is not None else '')
    return template


def _call_claude(system_prompt, user_message):
    resp = _bedrock.converse(
        modelId=MODEL_ID,
        system=[{'text': system_prompt}],
        messages=[{'role': 'user', 'content': [{'text': user_message}]}],
        inferenceConfig={'maxTokens': 1024}
    )
    text = resp['output']['message']['content'][0]['text'].strip()
    if text.startswith('```'):
        text = text.split('\n', 1)[-1]
        text = text.rsplit('```', 1)[0].strip()
    try:
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise ValueError('not a dict')
        return parsed
    except (json.JSONDecodeError, ValueError):
        return None, text  # raw fallback


# The request to this address carries the Twilio login, so nothing else may ever be fetched.
TWILIO_RECORDING = re.compile(r'https://api\.twilio\.com/2010-04-01/Accounts/AC[0-9a-f]{32}/Recordings/RE[0-9a-f]{32}(\.mp3)?')


class _DropLoginOnRedirect(urllib.request.HTTPRedirectHandler):
    """Twilio may redirect to the media file. The login must not travel along."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith('https://'):
            return None
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new:
            new.remove_header('Authorization')
        return new


_twilio = urllib.request.build_opener(_DropLoginOnRedirect)


def _upload_recording_to_s3(recording_url, loan_id):
    """Download recording from Twilio and upload to S3. Returns s3:// URL or None."""
    if not recording_url or recording_url == 'mock' or not S3_BUCKET:
        print('S3 upload skipped: no recording or no bucket')
        return None
    if not isinstance(recording_url, str) or not TWILIO_RECORDING.fullmatch(recording_url):
        print('S3 upload refused: not a Twilio recording address')
        return None

    account_sid = os.environ.get('TWILIO_ACCOUNT_SID', '')
    auth_token  = os.environ.get('TWILIO_AUTH_TOKEN', '')
    if not account_sid or not auth_token:
        print(f'S3 upload skipped: missing Twilio creds (sid={bool(account_sid)} token={bool(auth_token)})')
        return None

    # Twilio RecordingUrl from <Record recordingStatusCallback> has no extension.
    # Append .mp3 to get audio — without it Twilio returns a redirect to the media file.
    mp3_url = recording_url if recording_url.endswith('.mp3') else recording_url + '.mp3'

    try:
        req = urllib.request.Request(mp3_url)
        creds = base64.b64encode(f'{account_sid}:{auth_token}'.encode()).decode()
        req.add_header('Authorization', f'Basic {creds}')
        with _twilio.open(req, timeout=15) as r:
            audio_data = r.read()
        print(f'S3 upload: downloaded {len(audio_data)} bytes')

        key = f'voice/recordings/{loan_id}/{datetime.utcnow().strftime("%Y-%m-%d-%H%M%S")}.mp3'
        _s3.put_object(Bucket=S3_BUCKET, Key=key, Body=audio_data, ContentType='audio/mpeg')
        s3_url = f's3://{S3_BUCKET}/{key}'
        print(f'S3 upload: success → {s3_url}')
        return s3_url
    except Exception as e:
        print(f'S3 upload failed: {type(e).__name__}: {e}')
        return None


# ── Request handlers ──────────────────────────────────────────────────────────

def _handle_case_analysis(body, loan_id):
    prompts = _PROMPTS.get('case_analysis')
    if not prompts:
        return _response(500, {'error': 'case_analysis prompt not loaded'})
    system_prompt, user_template = prompts
    user_message = _fill(user_template, body)
    parsed = _call_claude(system_prompt, user_message)

    if isinstance(parsed, tuple):  # raw fallback
        _, raw = parsed
        parsed = {
            'resolution_path': 'MANUAL_REVIEW',
            'case_summary': raw[:200],
            'tele_brief': 'Manual review required.',
            'priority': 'MEDIUM'
        }

    return _response(200, {
        'loan_id': loan_id,
        'ai_resolution_path': parsed.get('resolution_path', 'MANUAL_REVIEW'),
        'ai_case_summary':    parsed.get('case_summary', ''),
        'tele_brief':         parsed.get('tele_brief', ''),
        'priority':           parsed.get('priority', 'MEDIUM')
    })


def _handle_voice_analysis(body, loan_id):
    prompts = _PROMPTS.get('voice_analysis')
    if not prompts:
        return _response(500, {'error': 'voice_analysis prompt not loaded'})
    system_prompt, user_template = prompts

    transcript     = body.get('transcript', '')
    recording_url  = body.get('recording_url', '')

    # Upload recording to S3 (best-effort — failure doesn't block analysis)
    s3_url = _upload_recording_to_s3(recording_url, loan_id)

    user_message = _fill(user_template, {'loan_id': loan_id, 'transcript': transcript})
    parsed = _call_claude(system_prompt, user_message)

    if isinstance(parsed, tuple):
        _, raw = parsed
        parsed = {
            'reason_code': 'UNKNOWN',
            'confidence': 'LOW',
            'explanation': raw[:200]
        }

    return _response(200, {
        'loan_id':     loan_id,
        'reason_code': parsed.get('reason_code', 'UNKNOWN'),
        'confidence':  parsed.get('confidence', 'LOW'),
        'explanation': parsed.get('explanation', ''),
        'transcript':  transcript,
        's3_url':      s3_url or ''
    })


def _handle_ocr_analysis(body, loan_id):
    prompts = _PROMPTS.get('ocr_analysis')
    if not prompts:
        return _response(500, {'error': 'ocr_analysis prompt not loaded'})
    system_prompt, user_template = prompts
    ocr_text = body.get('ocr_text', '')
    user_message = _fill(user_template, {'loan_id': loan_id, 'ocr_text': ocr_text})
    parsed = _call_claude(system_prompt, user_message)

    if isinstance(parsed, tuple):
        _, raw = parsed
        parsed = {
            'bank_name': 'UNKNOWN',
            'error_classification': 'Unknown error',
            'confidence': 0.0,
            'explanation': raw[:200]
        }

    return _response(200, {
        'loan_id':             loan_id,
        'ocr_bank_detected':   parsed.get('bank_name', 'UNKNOWN'),
        'ocr_classification':  parsed.get('error_classification', 'Unknown error'),
        'ocr_confidence':      float(parsed.get('confidence', 0.0)),
        'explanation':         parsed.get('explanation', '')
    })


# ── Entry point ───────────────────────────────────────────────────────────────

REQUIRED = ['loan_id']


def lambda_handler(event, context):
    try:
        body    = json.loads(event.get('body') or '{}')
        loan_id = body.get('loan_id')
        if not loan_id:
            return _response(400, {'error': 'Missing required field: loan_id'})
    except (json.JSONDecodeError, AttributeError):
        return _response(400, {'error': 'The body must be a JSON object'})
    # It becomes part of the S3 path.
    if not isinstance(loan_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', loan_id):
        return _response(400, {'error': 'Invalid loan_id'})

    prompt_name = body.get('prompt_name', 'case_analysis')

    try:
        if prompt_name == 'voice_analysis':
            return _handle_voice_analysis(body, loan_id)
        elif prompt_name == 'ocr_analysis':
            return _handle_ocr_analysis(body, loan_id)
        else:
            return _handle_case_analysis(body, loan_id)
    except Exception as e:
        # The reason can hold account details, so it stays in the log.
        print(f'{prompt_name!r} failed: {type(e).__name__}: {e}')
        return _response(500, {'error': 'The analysis failed. The Lambda log has the reason.'})


def _response(status_code, body_dict):
    return {
        'statusCode': status_code,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps(body_dict)
    }
