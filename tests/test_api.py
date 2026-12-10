import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from app import main
from app.seed import load_seed_articles
from app.store import KnowledgeStore


class KnowledgeApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_store = main.store
        main.store = KnowledgeStore(Path(self.temp_dir.name) / "api.db")
        self.lifespan = main.app.router.lifespan_context(main.app)
        await self.lifespan.__aenter__()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app),
            base_url="http://test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.lifespan.__aexit__(None, None, None)
        main.store = self.original_store
        self.temp_dir.cleanup()

    async def test_unmatched_question_creates_human_task(self):
        response = await self.client.post(
            "/api/ask", json={"question": "What is the lunar rover temperature?"}
        )

        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertTrue(result["needs_human"])
        self.assertTrue(result["task_id"])
        tasks = (await self.client.get("/api/tasks")).json()["tasks"]
        self.assertEqual(tasks[0]["id"], result["task_id"])

    async def test_answer_returns_only_validated_source_citations(self):
        load_seed_articles(main.store)

        def fake_answer(question, sources):
            return (
                {
                    "can_answer": True,
                    "answer": "Use the built-in email system for opted-in members.",
                    "cited_source_ids": [str(sources[0]["id"]), "unknown-source"],
                },
                {"input_tokens": 25, "output_tokens": 12},
            )

        with patch("app.main.ask_model", side_effect=fake_answer):
            response = await self.client.post(
                "/api/ask",
                json={"question": "Can I send mass email to imported contacts?"},
            )

        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertFalse(result["needs_human"])
        self.assertEqual(len(result["sources"]), 1)
        self.assertTrue(result["sources"][0]["url"].startswith("https://"))

    async def test_missing_claude_key_is_an_explicit_error(self):
        load_seed_articles(main.store)

        with patch.dict(
            "os.environ",
            {
                "LLM_PROVIDER": "anthropic",
                "ANTHROPIC_API_KEY": "",
                "GEMINI_API_KEY": "",
            },
        ):
            response = await self.client.post(
                "/api/ask",
                json={"question": "Can I send mass email to imported contacts?"},
            )

        self.assertEqual(response.status_code, 502)
        self.assertIn("ANTHROPIC_API_KEY is missing", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
