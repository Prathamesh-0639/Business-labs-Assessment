import tempfile
import unittest
from pathlib import Path

from app.store import KnowledgeStore


class KnowledgeStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = KnowledgeStore(Path(self.temp_dir.name) / "test.db")
        self.store.initialize()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_search_returns_relevant_source(self):
        self.store.upsert_document(
            source_url="https://example.test/mailboxes",
            title="Create email accounts",
            content="Open Domain Manager and choose Mailboxes to create an email mailbox.",
        )
        self.store.upsert_document(
            source_url="https://example.test/colors",
            title="Change site colors",
            content="Choose a theme color in the design settings.",
        )

        results = self.store.search("How do I create a mailbox?", limit=5)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["source_url"], "https://example.test/mailboxes")
        self.assertGreaterEqual(results[0]["overlap"], 2)

    def test_updated_content_replaces_search_index(self):
        url = "https://example.test/article"
        self.store.upsert_document(
            source_url=url, title="Payment", content="Refunds are handled by email."
        )
        self.store.upsert_document(
            source_url=url, title="Payment", content="Invoices are managed in settings."
        )

        self.assertEqual(self.store.search("refund email"), [])
        self.assertEqual(len(self.store.search("invoices settings")), 1)

    def test_removed_web_article_is_not_searchable(self):
        self.store.upsert_document(
            source_url="https://example.test/removed",
            title="Email account",
            content="Manage the email account mailbox.",
        )
        self.store.deactivate_missing_web_documents(set())

        self.assertEqual(self.store.search("email account"), [])
        self.assertEqual(self.store.stats()["active_articles"], 0)

    def test_expert_answer_is_searchable_and_closes_task(self):
        task_id = self.store.create_expert_task("How do I configure invoices?")
        self.store.upsert_document(
            source_url="expert://verified-1",
            title="Human expert answer: invoices",
            content="Question: How do I configure invoices? Expert answer: Open billing settings.",
            source_type="expert",
        )

        self.assertTrue(self.store.answer_expert_task(task_id))
        self.assertEqual(self.store.open_expert_tasks(), [])
        self.assertEqual(len(self.store.search("configure invoices billing")), 1)


if __name__ == "__main__":
    unittest.main()
