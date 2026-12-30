"""Tests for webhook authentication (issue #15).

Run with: python3 -m unittest tests_webhook_auth -v
"""
import os
import unittest

from src import main as main_module


class StubHandler:
    def __init__(self):
        self.calls = []

    def process_alert(self, alert):
        self.calls.append(alert)
        return {'healed': True}


class WebhookAuthTest(unittest.TestCase):
    def setUp(self):
        self.app = main_module.app
        self.client = self.app.test_client()
        self.stub = StubHandler()
        self._saved_handler = main_module.alert_handler
        main_module.alert_handler = self.stub
        self._saved_token = os.environ.pop('WEBHOOK_TOKEN', None)

    def tearDown(self):
        main_module.alert_handler = self._saved_handler
        os.environ.pop('WEBHOOK_TOKEN', None)
        if self._saved_token is not None:
            os.environ['WEBHOOK_TOKEN'] = self._saved_token

    def _post(self, headers=None):
        return self.client.post('/webhook', json={'alerts': []}, headers=headers or {})

    def test_refuses_everything_when_no_token_is_configured(self):
        response = self._post()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.stub.calls, [])

    def test_rejects_missing_token(self):
        os.environ['WEBHOOK_TOKEN'] = 's3cret-token'
        response = self._post()
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.stub.calls, [])

    def test_rejects_wrong_token(self):
        os.environ['WEBHOOK_TOKEN'] = 's3cret-token'
        response = self._post({'X-Webhook-Token': 'not-the-token'})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.stub.calls, [])

    def test_accepts_header_token(self):
        os.environ['WEBHOOK_TOKEN'] = 's3cret-token'
        response = self._post({'X-Webhook-Token': 's3cret-token'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.stub.calls), 1)

    def test_accepts_bearer_token(self):
        os.environ['WEBHOOK_TOKEN'] = 's3cret-token'
        response = self._post({'Authorization': 'Bearer s3cret-token'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.stub.calls), 1)


if __name__ == '__main__':
    unittest.main()
