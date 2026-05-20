import json
import sys
import unittest
from unittest.mock import patch, MagicMock

# Patch boto3.client before importing handler to intercept module-level client creation
with patch('boto3.client') as mock_boto3_client:
    mock_boto3_client.return_value = MagicMock()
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

    @patch('handler._client')
    def test_success_returns_structured_fields(self, mock_client):
        ai_output = json.dumps({
            'resolution_path': 'NACH_REREGISTER',
            'case_summary': 'Account seized by court.',
            'tele_brief': 'Re-register NACH on ICICI.',
            'priority': 'HIGH'
        })
        mock_client.invoke_model.return_value = _bedrock_response(ai_output)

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

    @patch('handler._client')
    def test_invalid_json_from_bedrock_uses_fallback(self, mock_client):
        mock_client.invoke_model.return_value = _bedrock_response('not valid json {{')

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

    @patch('handler._client')
    def test_bedrock_exception_returns_500(self, mock_client):
        mock_client.invoke_model.side_effect = Exception('Throttled')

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

    def test_invalid_json_body_returns_400(self):
        response = lambda_handler({'body': 'not valid json at all'}, None)
        self.assertEqual(response['statusCode'], 400)
        body = json.loads(response['body'])
        self.assertIn('error', body)

    def test_missing_body_key_returns_400(self):
        response = lambda_handler({}, None)
        self.assertEqual(response['statusCode'], 400)
        body = json.loads(response['body'])
        self.assertIn('error', body)


if __name__ == '__main__':
    unittest.main()
