import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.answering import ask_gemini, selected_provider


class GeminiAnsweringTests(unittest.TestCase):
    def test_gemini_key_auto_selects_gemini_without_exposing_key(self):
        with patch.dict(
            os.environ,
            {
                "LLM_PROVIDER": "",
                "GEMINI_API_KEY": "test-key",
                "ANTHROPIC_API_KEY": "",
            },
        ):
            self.assertEqual(selected_provider(), "gemini")

    def test_gemini_structured_answer_uses_only_retrieved_citations(self):
        payload = {
            "can_answer": True,
            "answer": "Only opted-in members should receive this email.",
            "cited_source_ids": ["12", "external-id"],
        }
        response = SimpleNamespace(
            text=json.dumps(payload),
            usage_metadata=SimpleNamespace(
                prompt_token_count=31, candidates_token_count=14
            ),
        )
        client = SimpleNamespace(
            models=SimpleNamespace(generate_content=lambda **_: response),
            close=lambda: None,
        )
        sources = [
            {
                "id": 12,
                "title": "Email policy",
                "source_url": "https://support.example.test/email",
                "content": "Only opted-in members should receive emails.",
            }
        ]

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), patch(
            "app.answering.genai.Client", return_value=client
        ):
            result, usage = ask_gemini("Who can receive email?", sources)

        self.assertTrue(result["can_answer"])
        self.assertEqual(result["cited_source_ids"], ["12"])
        self.assertEqual(usage, {"input_tokens": 31, "output_tokens": 14})

    def test_gemini_response_without_valid_citation_abstains(self):
        response = SimpleNamespace(
            text=json.dumps(
                {
                    "can_answer": True,
                    "answer": "The provided pages do not say.",
                    "cited_source_ids": ["not-a-source"],
                }
            ),
            usage_metadata=None,
        )
        client = SimpleNamespace(
            models=SimpleNamespace(generate_content=lambda **_: response),
            close=lambda: None,
        )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), patch(
            "app.answering.genai.Client", return_value=client
        ):
            result, usage = ask_gemini(
                "Question",
                [
                    {
                        "id": 1,
                        "title": "Article",
                        "source_url": "https://support.example.test/article",
                        "content": "Article text.",
                    }
                ],
            )

        self.assertFalse(result["can_answer"])
        self.assertEqual(result["cited_source_ids"], [])
        self.assertEqual(usage, {"input_tokens": 0, "output_tokens": 0})


if __name__ == "__main__":
    unittest.main()
