import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.answering import TOOL_NAME, ask_claude


class ClaudeAnsweringTests(unittest.TestCase):
    def test_structured_answer_keeps_only_cited_retrieved_sources(self):
        response = SimpleNamespace(
            content=[
                SimpleNamespace(
                    type="tool_use",
                    name=TOOL_NAME,
                    input={
                        "can_answer": True,
                        "answer": "Use the opted-in member email system.",
                        "cited_source_ids": ["12", "999"],
                    },
                )
            ],
            usage=SimpleNamespace(input_tokens=42, output_tokens=18),
        )
        client = SimpleNamespace(
            messages=SimpleNamespace(create=lambda **_: response)
        )
        sources = [
            {
                "id": 12,
                "title": "Email policy",
                "source_url": "https://support.example.test/email",
                "content": "Only send to members who opted in.",
            }
        ]

        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key"}), patch(
            "app.answering.Anthropic", return_value=client
        ):
            result, usage = ask_claude("Who can receive email?", sources)

        self.assertEqual(result["cited_source_ids"], ["12"])
        self.assertTrue(result["can_answer"])
        self.assertEqual(usage, {"input_tokens": 42, "output_tokens": 18})

    def test_answer_without_a_valid_citation_becomes_abstention(self):
        response = SimpleNamespace(
            content=[
                SimpleNamespace(
                    type="tool_use",
                    name=TOOL_NAME,
                    input={
                        "can_answer": True,
                        "answer": "The source does not establish this.",
                        "cited_source_ids": ["missing"],
                    },
                )
            ],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )
        client = SimpleNamespace(
            messages=SimpleNamespace(create=lambda **_: response)
        )

        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key"}), patch(
            "app.answering.Anthropic", return_value=client
        ):
            result, _ = ask_claude(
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


if __name__ == "__main__":
    unittest.main()
