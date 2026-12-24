"""Unit tests for the case-analysis Lambda. Nothing here calls AWS: boto3 clients are
replaced before the handler is imported, and Bedrock replies are faked per test."""
import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

with patch('boto3.client') as _mock_boto3_client:
    _mock_boto3_client.return_value = MagicMock()
    import handler
    from handler import lambda_handler

PROMPTS = {
    'case_analysis': ('You are an analyst.', '## Case Data\nLoan {{loan_id}} reason {{reason_code}}'),
    'voice_analysis': ('You classify calls.', '## Input\n{{loan_id}} {{transcript}}'),
    'ocr_analysis': ('You read screenshots.', '## Input\n{{loan_id}} {{ocr_text}}'),
}


def _event(body):
    return {'body': json.dumps(body)}


def _converse_reply(text):
    return {'output': {'message': {'content': [{'text': text}]}}}


class TestLambdaHandler(unittest.TestCase):

    def setUp(self):
        p = patch.dict(handler._PROMPTS, PROMPTS, clear=True)
        p.start()
        self.addCleanup(p.stop)
        b = patch.object(handler, '_bedrock')
        self.bedrock = b.start()
        self.addCleanup(b.stop)

    def test_case_analysis_returns_structured_fields(self):
        self.bedrock.converse.return_value = _converse_reply(json.dumps({
            'resolution_path': 'NACH_REREGISTER',
            'case_summary': 'Account seized by court.',
            'tele_brief': 'Re-register NACH on a new account.',
            'priority': 'HIGH',
        }))
        r = lambda_handler(_event({'loan_id': 'LOAN-TEST-001', 'reason_code': 'ACCOUNT_FROZEN'}), None)
        body = json.loads(r['body'])
        self.assertEqual(r['statusCode'], 200)
        self.assertEqual(body['loan_id'], 'LOAN-TEST-001')
        self.assertEqual(body['ai_resolution_path'], 'NACH_REREGISTER')
        self.assertEqual(body['ai_case_summary'], 'Account seized by court.')
        self.assertEqual(body['tele_brief'], 'Re-register NACH on a new account.')
        self.assertEqual(body['priority'], 'HIGH')

    def test_prompt_is_filled_with_case_data(self):
        self.bedrock.converse.return_value = _converse_reply('{}')
        lambda_handler(_event({'loan_id': 'LOAN-TEST-002', 'reason_code': 'LOST_JOB'}), None)
        sent = self.bedrock.converse.call_args.kwargs['messages'][0]['content'][0]['text']
        self.assertIn('Loan LOAN-TEST-002 reason LOST_JOB', sent)

    def test_json_inside_code_fence_is_parsed(self):
        self.bedrock.converse.return_value = _converse_reply(
            '```json\n{"resolution_path": "FIELD_VISIT", "case_summary": "s", "tele_brief": "b", "priority": "LOW"}\n```')
        body = json.loads(lambda_handler(_event({'loan_id': 'L1'}), None)['body'])
        self.assertEqual(body['ai_resolution_path'], 'FIELD_VISIT')
        self.assertEqual(body['priority'], 'LOW')

    def test_unparseable_reply_falls_back_to_manual_review(self):
        self.bedrock.converse.return_value = _converse_reply('not valid json {{')
        r = lambda_handler(_event({'loan_id': 'L1'}), None)
        body = json.loads(r['body'])
        self.assertEqual(r['statusCode'], 200)
        self.assertEqual(body['ai_resolution_path'], 'MANUAL_REVIEW')
        self.assertIn('not valid json', body['ai_case_summary'])
        self.assertEqual(body['priority'], 'MEDIUM')

    def test_missing_fields_in_reply_get_safe_defaults(self):
        self.bedrock.converse.return_value = _converse_reply('{}')
        body = json.loads(lambda_handler(_event({'loan_id': 'L1'}), None)['body'])
        self.assertEqual(body['ai_resolution_path'], 'MANUAL_REVIEW')
        self.assertEqual(body['priority'], 'MEDIUM')

    def test_bedrock_exception_returns_500(self):
        self.bedrock.converse.side_effect = Exception('Throttled')
        r = lambda_handler(_event({'loan_id': 'L1'}), None)
        self.assertEqual(r['statusCode'], 500)
        self.assertNotIn('Throttled', r['body'])

    def test_prompt_not_loaded_returns_500(self):
        with patch.dict(handler._PROMPTS, {}, clear=True):
            r = lambda_handler(_event({'loan_id': 'L1'}), None)
        self.assertEqual(r['statusCode'], 500)
        self.assertIn('not loaded', json.loads(r['body'])['error'])

    def test_voice_analysis_route(self):
        self.bedrock.converse.return_value = _converse_reply(json.dumps(
            {'reason_code': 'SALARY_DELAY', 'confidence': 'HIGH', 'explanation': 'Salary came late.'}))
        r = lambda_handler(_event({'loan_id': 'L1', 'prompt_name': 'voice_analysis',
                                   'transcript': 'my salary is late', 'recording_url': 'mock'}), None)
        body = json.loads(r['body'])
        self.assertEqual(r['statusCode'], 200)
        self.assertEqual(body['reason_code'], 'SALARY_DELAY')
        self.assertEqual(body['s3_url'], '')
        self.assertEqual(body['transcript'], 'my salary is late')

    def test_twilio_login_only_goes_to_twilio_recordings(self):
        good = 'https://api.twilio.com/2010-04-01/Accounts/AC' + '0' * 32 + '/Recordings/RE' + '1' * 32
        env = {'TWILIO_ACCOUNT_SID': 'sid', 'TWILIO_AUTH_TOKEN': 'token'}
        with patch.dict(os.environ, env), patch.object(handler, 'S3_BUCKET', 'b'), \
             patch.object(handler, '_s3'), patch.object(handler, '_twilio') as twilio:
            twilio.open.return_value.__enter__.return_value.read.return_value = b'audio'
            for bad in ('https://evil.test/x', 'file:///etc/passwd', 'https://api.twilio.com@evil.test/x',
                        'http://169.254.169.254/latest', good + '/../../x', good.replace('https', 'http'), 7):
                self.assertIsNone(handler._upload_recording_to_s3(bad, 'L1'), bad)
            twilio.open.assert_not_called()
            self.assertTrue(handler._upload_recording_to_s3(good, 'L1'))
            twilio.open.assert_called_once()

    def test_redirect_drops_the_twilio_login(self):
        req = handler.urllib.request.Request('https://api.twilio.com/x', headers={'Authorization': 'Basic x'})
        follow = lambda url: handler._DropLoginOnRedirect().redirect_request(req, None, 302, '', {}, url)
        self.assertFalse(follow('https://media.example/x').has_header('Authorization'))
        self.assertIsNone(follow('http://media.example/x'))

    def test_loan_id_cannot_leave_its_folder(self):
        for bad in ('../x', 'a/b', 7, ''):
            self.assertEqual(lambda_handler(_event({'loan_id': bad}), None)['statusCode'], 400)
        self.assertEqual(lambda_handler({'body': '[]'}, None)['statusCode'], 400)

    def test_voice_analysis_fallback_is_unknown(self):
        self.bedrock.converse.return_value = _converse_reply('garbled')
        body = json.loads(lambda_handler(_event({'loan_id': 'L1', 'prompt_name': 'voice_analysis'}), None)['body'])
        self.assertEqual(body['reason_code'], 'UNKNOWN')
        self.assertEqual(body['confidence'], 'LOW')

    def test_ocr_analysis_route(self):
        self.bedrock.converse.return_value = _converse_reply(json.dumps(
            {'bank_name': 'HDFC', 'error_classification': 'Insufficient funds', 'confidence': 0.9, 'explanation': 'x'}))
        r = lambda_handler(_event({'loan_id': 'L1', 'prompt_name': 'ocr_analysis', 'ocr_text': 'debit failed'}), None)
        body = json.loads(r['body'])
        self.assertEqual(body['ocr_bank_detected'], 'HDFC')
        self.assertEqual(body['ocr_confidence'], 0.9)

    def test_missing_loan_id_returns_400(self):
        r = lambda_handler(_event({'reason_code': 'X'}), None)
        self.assertEqual(r['statusCode'], 400)
        self.assertIn('error', json.loads(r['body']))

    def test_invalid_json_body_returns_400(self):
        r = lambda_handler({'body': 'not valid json at all'}, None)
        self.assertEqual(r['statusCode'], 400)

    def test_missing_body_key_returns_400(self):
        r = lambda_handler({}, None)
        self.assertEqual(r['statusCode'], 400)
        self.bedrock.converse.assert_not_called()


if __name__ == '__main__':
    unittest.main()
