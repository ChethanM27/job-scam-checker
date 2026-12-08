import unittest

from scamcheck import check
from scamcheck.domains import edit_distance, registered_domain
from scamcheck.checker import risk_level, HIGH_RISK, MEDIUM_RISK


class TestDomainsHelpers(unittest.TestCase):
    def test_edit_distance(self):
        self.assertEqual(edit_distance("acme", "acme"), 0)
        self.assertEqual(edit_distance("acme", "acne"), 1)
        self.assertEqual(edit_distance("acme", "acrne"), 2)   # the rn -> m trick
        self.assertEqual(edit_distance("", "abc"), 3)

    def test_registered_domain(self):
        self.assertEqual(registered_domain("www.careers.acme.com"), "acme.com")
        self.assertEqual(registered_domain("mail.acme.co.in"), "acme.co.in")


class TestChecker(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(risk_level(0), "low")
        self.assertEqual(risk_level(MEDIUM_RISK), "medium")
        self.assertEqual(risk_level(HIGH_RISK), "high")

    def test_clean_listing_is_low(self):
        r = check("Backend intern. You will write Python services and tests. "
                  "Requirements: SQL, Git. Stipend ₹20,000 per month.",
                  website="acme.com", email="hr@acme.com")
        self.assertEqual(r["score"], 0)
        self.assertEqual(r["flags"], [])
        self.assertFalse(r["likely_scam"])

    def test_obvious_scam_is_high_and_explained(self):
        r = check("Dear Candidate, you are selected! Pay registration fee Rs 999 "
                  "within 24 hours.", email="acme.hr@gmail.com")
        self.assertEqual(r["level"], "high")
        self.assertTrue(r["likely_scam"])
        rules = {f["rule"] for f in r["flags"]}
        self.assertTrue({"payment_request", "pressure_deadline",
                         "generic_greeting", "free_email_domain"} <= rules)
        self.assertTrue(all(f["reason"] for f in r["flags"]))   # every flag says why

    def test_score_is_capped(self):
        r = check("Dear Candidate. No experience. Earn ₹9,000 per day. Pay registration "
                  "fee Rs 500 within 24 hours. Send Aadhaar on WhatsApp. Commission only. "
                  "Simple online work.", website="acme.com", email="hr@acme.in",
                  postings=200, hires=1)
        self.assertEqual(r["score"], 100)

    def test_medium_band_is_marked_unclear(self):
        r = check("Dear Candidate, we reviewed your profile. You will support the sales "
                  "team with research and reports. Requirements: Excel, good English. "
                  "Please reply within 24 hours.")
        self.assertEqual(r["level"], "medium")
        self.assertTrue(r["unclear"])


if __name__ == "__main__":
    unittest.main()
