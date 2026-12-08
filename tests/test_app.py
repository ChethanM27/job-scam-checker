import unittest

from app import app


class TestApp(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_form_page_loads(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Job Scam Checker", r.data)

    def test_form_post_shows_flags(self):
        r = self.client.post("/", data={"text": "Dear Candidate, pay registration fee Rs 500.",
                                        "email": "jobs@gmail.com", "postings": "", "hires": ""})
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"HIGH RISK", r.data)
        self.assertIn(b"Asks you to pay", r.data)

    def test_pasted_html_is_escaped(self):
        r = self.client.post("/", data={"text": "<script>alert(1)</script> Dear Candidate"})
        self.assertNotIn(b"<script>alert(1)</script>", r.data)

    def test_api(self):
        r = self.client.post("/api/check", json={"text": "Commission only. Simple online work."})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["level"], "medium")

    def test_api_requires_text(self):
        self.assertEqual(self.client.post("/api/check", json={}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
