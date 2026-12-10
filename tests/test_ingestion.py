import unittest

from app.ingestion import IngestionError, _is_article_url, extract_article, parse_sitemap


class IngestionTests(unittest.TestCase):
    def test_sitemap_keeps_articles_and_last_modified_date_only(self):
        xml = """<?xml version="1.0"?>
        <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>https://support.brilliantdirectories.com/support/solutions</loc></url>
          <url>
            <loc>https://support.brilliantdirectories.com/support/solutions/articles/123-topic</loc>
            <lastmod>2026-12-06T08:01:04+00:00</lastmod>
          </url>
          <url><loc>https://evil.example/support/solutions/articles/456</loc></url>
        </urlset>"""

        articles = parse_sitemap(xml)

        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].lastmod, "2026-12-06T08:01:04+00:00")

    def test_article_url_validation_rejects_non_https_and_other_hosts(self):
        self.assertTrue(
            _is_article_url(
                "https://support.brilliantdirectories.com/support/solutions/articles/123"
            )
        )
        self.assertFalse(_is_article_url("http://support.brilliantdirectories.com/support/solutions/articles/123"))
        self.assertFalse(_is_article_url("https://evil.example/support/solutions/articles/123"))

    def test_extract_article_keeps_image_alt_and_discards_navigation(self):
        html = """
        <html><body>
          <nav>Ignore this navigation</nav>
          <main><h1>Mailbox setup</h1>
            <p>Connect a custom domain before creating a mailbox in settings.</p>
            <img alt="Mailbox settings screenshot">
          </main>
        </body></html>"""

        title, content = extract_article(
            html, "https://support.brilliantdirectories.com/support/solutions/articles/123"
        )

        self.assertEqual(title, "Mailbox setup")
        self.assertIn("Mailbox settings screenshot", content)
        self.assertNotIn("Ignore this navigation", content)

    def test_malformed_sitemap_is_reported(self):
        with self.assertRaises(IngestionError):
            parse_sitemap("<not-xml")


if __name__ == "__main__":
    unittest.main()
