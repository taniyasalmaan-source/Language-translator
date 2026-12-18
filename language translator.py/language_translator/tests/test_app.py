import os
import unittest
from unittest.mock import Mock, patch

import requests

from app import AZURE_TRANSLATE_API_URL, MYMEMORY_TRANSLATE_API_URL, TRANSLATE_API_URL, app


class TranslationAppTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()
        self.api_key_patch = patch.dict(os.environ, {"GOOGLE_TRANSLATE_API_KEY": "test-key"})
        self.api_key_patch.start()
        self.addCleanup(self.api_key_patch.stop)

    def translate(self, **overrides):
        payload = {
            "text": "Good morning",
            "sourceLanguage": "en",
            "targetLanguage": "hi",
        }
        payload.update(overrides)
        return self.client.post("/translate", json=payload)

    def test_homepage_renders_language_options(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Kannada", response.data)
        self.assertIn(b"Detect language automatically", response.data)
        self.assertIn(b"MyMemory", response.data)

    def test_rejects_non_json_request(self):
        response = self.client.post("/translate", data="not json", content_type="text/plain")
        self.assertEqual(response.status_code, 400)
        self.assertIn("valid JSON", response.get_json()["error"])

    def test_rejects_empty_or_oversized_text(self):
        self.assertEqual(self.translate(text="   ").status_code, 400)
        response = self.translate(text="x" * 5001)
        self.assertEqual(response.status_code, 400)
        self.assertIn("5,000", response.get_json()["error"])

    def test_rejects_unsupported_languages_and_auto_target(self):
        self.assertEqual(self.translate(sourceLanguage="xx").status_code, 400)
        self.assertEqual(self.translate(targetLanguage="auto").status_code, 400)
        self.assertEqual(self.translate(provider="other").status_code, 400)

    @patch("app.requests.post")
    def test_sends_selected_languages_and_returns_google_translation(self, post):
        post.return_value = Mock(
            status_code=200,
            json=Mock(return_value={"data": {"translations": [{"translatedText": "नमस्ते"}]}}),
        )

        response = self.translate()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"translatedText": "नमस्ते"})
        post.assert_called_once_with(
            TRANSLATE_API_URL,
            params={"key": "test-key"},
            json={"q": "Good morning", "target": "hi", "source": "en", "format": "text"},
            timeout=(3, 15),
        )

    @patch("app.requests.post")
    def test_automatic_detection_omits_source_language(self, post):
        post.return_value = Mock(
            status_code=200,
            json=Mock(return_value={"data": {"translations": [{"translatedText": "ನಮಸ್ಕಾರ"}]}}),
        )

        response = self.translate(sourceLanguage="auto", targetLanguage="kn")

        self.assertEqual(response.get_json(), {"translatedText": "ನಮಸ್ಕಾರ"})
        self.assertNotIn("source", post.call_args.kwargs["json"])
        self.assertEqual(post.call_args.kwargs["json"]["target"], "kn")

    @patch.dict(os.environ, {
        "AZURE_TRANSLATOR_KEY": "azure-test-key",
        "AZURE_TRANSLATOR_REGION": "westus",
    })
    @patch("app.requests.post")
    def test_sends_azure_request_and_returns_translation(self, post):
        post.return_value = Mock(
            status_code=200,
            json=Mock(return_value=[{"translations": [{"text": "नमस्ते", "to": "hi"}]}]),
        )

        response = self.translate(provider="azure")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"translatedText": "नमस्ते"})
        post.assert_called_once_with(
            AZURE_TRANSLATE_API_URL,
            params={"api-version": "3.0", "to": "hi", "from": "en"},
            json=[{"Text": "Good morning"}],
            timeout=(3, 15),
            headers={
                "Ocp-Apim-Subscription-Key": "azure-test-key",
                "Ocp-Apim-Subscription-Region": "westus",
                "Content-Type": "application/json",
            },
        )

    @patch.dict(os.environ, {"AZURE_TRANSLATOR_KEY": "azure-test-key"}, clear=True)
    @patch("app.requests.post")
    def test_azure_requires_key_and_region(self, post):
        response = self.translate(provider="azure")

        self.assertEqual(response.status_code, 503)
        self.assertIn("AZURE_TRANSLATOR_REGION", response.get_json()["error"])
        post.assert_not_called()

    @patch.dict(os.environ, {}, clear=True)
    @patch("app.requests.get")
    def test_mymemory_sends_get_parameters_without_api_key(self, get):
        get.return_value = Mock(
            status_code=200,
            json=Mock(return_value={
                "responseStatus": 200,
                "responseData": {"translatedText": "नमस्ते"},
            }),
        )

        response = self.translate(provider="mymemory")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"translatedText": "नमस्ते"})
        get.assert_called_once_with(
            MYMEMORY_TRANSLATE_API_URL,
            params={"q": "Good morning", "langpair": "en|hi"},
            timeout=(3, 15),
        )

    @patch.dict(os.environ, {}, clear=True)
    @patch("app.requests.get")
    def test_mymemory_uses_autodetect_source_and_accepts_500_bytes(self, get):
        get.return_value = Mock(
            status_code=200,
            json=Mock(return_value={
                "responseStatus": 200,
                "responseData": {"translatedText": "translation"},
            }),
        )

        response = self.translate(text="x" * 500, provider="mymemory", sourceLanguage="auto")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            get.call_args.kwargs["params"],
            {"q": "x" * 500, "langpair": "autodetect|hi"},
        )

    @patch.dict(os.environ, {}, clear=True)
    @patch("app.requests.get")
    def test_mymemory_rejects_text_over_500_utf8_bytes(self, get):
        response = self.translate(text="é" * 251, provider="mymemory")

        self.assertEqual(response.status_code, 400)
        self.assertIn("500 bytes", response.get_json()["error"])
        get.assert_not_called()

    @patch("app.requests.get")
    def test_mymemory_reports_unsuccessful_api_response(self, get):
        get.return_value = Mock(
            status_code=200,
            json=Mock(return_value={
                "responseStatus": 429,
                "responseDetails": "Daily limit reached",
            }),
        )

        response = self.translate(provider="mymemory")

        self.assertEqual(response.status_code, 502)
        self.assertIn("Daily limit reached", response.get_json()["error"])

    @patch("app.requests.get", side_effect=requests.Timeout)
    def test_mymemory_reports_timeout(self, _get):
        response = self.translate(provider="mymemory")

        self.assertEqual(response.status_code, 504)
        self.assertIn("MyMemory", response.get_json()["error"])

    @patch("app.requests.post")
    def test_reports_google_credential_error(self, post):
        post.return_value = Mock(
            status_code=403,
            json=Mock(return_value={
                "error": {"message": "The caller does not have permission."}
            }),
        )

        response = self.translate()

        self.assertEqual(response.status_code, 502)
        message = response.get_json()["error"]
        self.assertIn("credentials", message)
        self.assertIn("The caller does not have permission.", message)
        self.assertNotIn("test-key", message)

    @patch("app.requests.post", side_effect=requests.Timeout)
    def test_reports_api_timeout(self, _post):
        response = self.translate()
        self.assertEqual(response.status_code, 504)
        self.assertIn("timed out", response.get_json()["error"])

    @patch("app.requests.post", side_effect=requests.ConnectionError)
    def test_reports_connection_failure(self, _post):
        response = self.translate()
        self.assertEqual(response.status_code, 502)
        self.assertIn("connect", response.get_json()["error"])

    @patch("app.requests.post")
    def test_rejects_unexpected_google_response(self, post):
        post.return_value = Mock(status_code=200, json=Mock(return_value={"unexpected": True}))

        response = self.translate()

        self.assertEqual(response.status_code, 502)
        self.assertIn("unexpected response", response.get_json()["error"])

    @patch.dict(os.environ, {}, clear=True)
    @patch("app.requests.post")
    def test_missing_api_key_returns_configuration_error(self, post):
        response = self.translate()
        self.assertEqual(response.status_code, 503)
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
