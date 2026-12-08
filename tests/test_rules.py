"""
One TestCase per rule. Each has cases that must fire and cases that must not:
a rule that fires on everything is as useless as one that never fires.

Run:  python -m unittest -v
"""

import unittest

from scamcheck.rules import (
    Listing, payment_request, sensitive_documents, pressure_deadline,
    generic_greeting, domain_check, free_email_domain, unrealistic_salary,
    commission_only, posting_hire_ratio, vague_role, monthly_amounts, POINTS,
)

# A long, specific, honest description used wherever a rule needs "normal" text.
DETAILED = ("We are hiring a backend intern for our payments team. You will build "
            "REST APIs in Python, write unit tests, and review pull requests. "
            "Requirements: comfortable with SQL and Git. Responsibilities include "
            "on-call shadowing and documenting services. Stipend is discussed in "
            "the interview.")


def L(text="", **kw):
    return Listing(text=text, **kw)


class TestPaymentRequest(unittest.TestCase):
    def test_fires(self):
        for text in ["Pay a registration fee of Rs 499 to confirm your seat.",
                     "A refundable deposit is needed for the laptop.",
                     "Please pay ₹1500 for your training kit.",
                     "Training fees of INR 2,000 apply."]:
            with self.subTest(text=text):
                self.assertEqual(payment_request(L(text)).rule, "payment_request")

    def test_quiet(self):
        for text in [DETAILED, "We pay a stipend of ₹15,000 per month.",
                     "There is no fee at any stage."]:
            with self.subTest(text=text):
                self.assertIsNone(payment_request(L(text)))


class TestSensitiveDocuments(unittest.TestCase):
    def test_fires(self):
        for text in ["Send your Aadhaar and PAN card on WhatsApp to proceed.",
                     "Please share your bank account number and IFSC for salary setup.",
                     "Kindly share the OTP you received to verify your profile."]:
            with self.subTest(text=text):
                self.assertIsNotNone(sensitive_documents(L(text)))

    def test_quiet(self):
        for text in [DETAILED,
                     "Bank account details will be collected after joining.",
                     "We hire pan-India. Send your resume to careers@acme.com.",
                     "Aadhaar is accepted as ID proof at the office."]:  # no request
            with self.subTest(text=text):
                self.assertIsNone(sensitive_documents(L(text)))


class TestPressureDeadline(unittest.TestCase):
    def test_fires(self):
        for text in ["Confirm within 24 hours or the offer is cancelled.",
                     "Only 3 seats left!", "Offer valid today only.",
                     "Reply before midnight."]:
            with self.subTest(text=text):
                self.assertIsNotNone(pressure_deadline(L(text)))

    def test_quiet(self):
        for text in [DETAILED, "Applications close on 30 January.",
                     "We aim to respond within two weeks."]:
            with self.subTest(text=text):
                self.assertIsNone(pressure_deadline(L(text)))


class TestGenericGreeting(unittest.TestCase):
    def test_fires(self):
        for text in ["Dear Candidate, you are selected.", "Hello applicant,",
                     "Dear Sir/Madam, greetings."]:
            with self.subTest(text=text):
                self.assertIsNotNone(generic_greeting(L(text)))

    def test_quiet(self):
        for text in ["Hi Priya, thanks for applying.", DETAILED]:
            with self.subTest(text=text):
                self.assertIsNone(generic_greeting(L(text)))


class TestDomainCheck(unittest.TestCase):
    def test_lookalike_tld(self):
        f = domain_check(L(email="hr@acmetech.in", website="https://acmetech.com"))
        self.assertEqual(f.rule, "lookalike_domain")
        self.assertEqual(f.points, POINTS["lookalike_domain"])

    def test_lookalike_one_letter(self):
        f = domain_check(L(email="jobs@acrnetech.com", website="acmetech.com"))
        self.assertEqual(f.rule, "lookalike_domain")

    def test_lookalike_extra_word(self):
        f = domain_check(L(email="hr@acmetech-careers.com", website="acmetech.com"))
        self.assertEqual(f.rule, "lookalike_domain")

    def test_unrelated_domain(self):
        f = domain_check(L(email="talent@hirewell.io", website="acmetech.com"))
        self.assertEqual(f.rule, "domain_mismatch")

    def test_match_with_subdomains(self):
        self.assertIsNone(domain_check(
            L(email="hr@mail.acmetech.com", website="https://careers.acmetech.com/jobs")))

    def test_match_two_part_suffix(self):
        self.assertIsNone(domain_check(L(email="hr@acmetech.co.in", website="www.acmetech.co.in")))

    def test_skips_when_missing_or_free(self):
        self.assertIsNone(domain_check(L(email="", website="acmetech.com")))
        self.assertIsNone(domain_check(L(email="hr@acmetech.com", website="")))
        self.assertIsNone(domain_check(L(email="acme.hr@gmail.com", website="acmetech.com")))


class TestFreeEmail(unittest.TestCase):
    def test_fires(self):
        for email in ["acmetech.hr@gmail.com", "recruiter@Outlook.com", "jobs@yahoo.co.in"]:
            with self.subTest(email=email):
                self.assertIsNotNone(free_email_domain(L(email=email)))

    def test_quiet(self):
        self.assertIsNone(free_email_domain(L(email="hr@acmetech.com")))
        self.assertIsNone(free_email_domain(L(email="")))


class TestMonthlyAmounts(unittest.TestCase):
    """The salary rule depends on this parser, so test it directly."""

    def test_periods(self):
        self.assertEqual(monthly_amounts("₹3,000 per day"), [75_000])
        self.assertEqual(monthly_amounts("Rs. 25k/month"), [25_000])
        self.assertEqual(monthly_amounts("₹1,000 a week"), [4_330])
        self.assertAlmostEqual(monthly_amounts("6 LPA")[0], 50_000)
        self.assertAlmostEqual(monthly_amounts("₹12 lakh per annum")[0], 1_00_000)
        self.assertEqual(monthly_amounts("₹500 hourly"), [80_000])

    def test_no_currency_symbol_after_earn(self):
        self.assertEqual(monthly_amounts("Earn 3000 to 8000 daily"), [200_000])
        self.assertEqual(monthly_amounts("Earn up to 50000 per week"), [216_500])

    def test_range_keeps_top_end(self):
        self.assertEqual(monthly_amounts("₹15,000 - ₹20,000 per month"), [20_000])

    def test_plain_numbers_are_not_pay(self):
        self.assertEqual(monthly_amounts("Batch of 2026, 60% throughout, 3000 students"), [])

    def test_period_must_follow_number(self):
        # "24 hours" later in the sentence is not an hourly rate.
        self.assertEqual(monthly_amounts("Pay ₹500 within 24 hours"), [500])


class TestUnrealisticSalary(unittest.TestCase):
    def test_fires(self):
        for text in ["No experience needed! Earn ₹5,000 per day from home.",
                     "Freshers welcome. Salary ₹1,50,000 per month.",
                     "Internship with stipend of ₹60,000/month."]:
            with self.subTest(text=text):
                self.assertIsNotNone(unrealistic_salary(L(text)))

    def test_quiet(self):
        for text in ["Internship, stipend ₹15,000 per month.",
                     "Freshers: 6 LPA.",
                     "Senior engineer, 8+ years, ₹3,00,000 per month.",  # not a fresher role
                     DETAILED]:
            with self.subTest(text=text):
                self.assertIsNone(unrealistic_salary(L(text)))


class TestCommissionOnly(unittest.TestCase):
    def test_fires(self):
        for text in ["This is a commission-only role.", "No fixed salary, earn per sale.",
                     "Unlimited earning potential!"]:
            with self.subTest(text=text):
                self.assertIsNotNone(commission_only(L(text)))

    def test_quiet(self):
        for text in ["Fixed salary plus a performance bonus.", DETAILED]:
            with self.subTest(text=text):
                self.assertIsNone(commission_only(L(text)))


class TestPostingHireRatio(unittest.TestCase):
    def test_fires(self):
        f = posting_hire_ratio(L(postings=120, hires=2))
        self.assertIn("120 postings", f.reason)

    def test_quiet(self):
        self.assertIsNone(posting_hire_ratio(L(postings=40, hires=10)))   # healthy
        self.assertIsNone(posting_hire_ratio(L(postings=5, hires=0)))     # too few to judge
        self.assertIsNone(posting_hire_ratio(L()))                        # no data given


class TestVagueRole(unittest.TestCase):
    def test_fires_on_vague_phrase(self):
        for text in ["Simple online work, just need a smartphone.",
                     "Copy paste job, work 2 hours daily.",
                     "Like and subscribe to YouTube videos and get paid."]:
            with self.subTest(text=text):
                self.assertIsNotNone(vague_role(L(text)))

    def test_fires_on_short_and_empty(self):
        self.assertIsNotNone(vague_role(L("Urgent hiring. Work from home. Good salary. Apply now.")))

    def test_quiet(self):
        self.assertIsNone(vague_role(L(DETAILED)))
        self.assertIsNone(vague_role(L("Short post. Skills: Python, SQL.")))


if __name__ == "__main__":
    unittest.main()
