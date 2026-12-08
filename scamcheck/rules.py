"""
The red-flag rules.

Every rule is a plain function: it takes a Listing and returns either a Flag
(with a human-readable reason that quotes what it found) or None. Rules never
depend on each other, so each one can be unit-tested alone and the list can
grow without touching the others.

POINTS says how much each flag adds to the risk score. They are judgement
calls, not measurements: asking for money is close to proof of a scam on its
own, while "Dear Candidate" is only weak evidence.
"""

import re
from dataclasses import dataclass
from typing import Optional

from .domains import compare_domains, is_free_email, host_from_email, registered_domain

POINTS = {
    "payment_request": 45,
    "sensitive_documents": 35,
    "lookalike_domain": 40,
    "domain_mismatch": 20,
    "free_email_domain": 25,
    "unrealistic_salary": 25,
    "commission_only": 20,
    "posting_hire_ratio": 20,
    "pressure_deadline": 15,
    "vague_role": 15,
    "generic_greeting": 10,
}


@dataclass
class Listing:
    text: str
    website: str = ""            # company website, e.g. "acme.com"
    email: str = ""              # sender email, e.g. "hr@acme.com"
    postings: Optional[int] = None   # how many jobs this company has posted
    hires: Optional[int] = None      # how many people it actually hired


@dataclass
class Flag:
    rule: str        # machine name, e.g. "payment_request"
    title: str       # short label for the UI
    reason: str      # one sentence explaining why, quoting the evidence
    points: int


def _flag(rule, title, reason):
    return Flag(rule, title, reason, POINTS[rule])


def _find(patterns, text):
    """Return the first matching snippet for any regex in patterns, or None."""
    for p in patterns:
        m = re.search(p, text, flags=re.IGNORECASE)
        if m:
            return m.group(0).strip()
    return None


def _sentences(text):
    """Rough sentence split; good enough to keep a request and its object together."""
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


# --------------------------------------------------------------- 1. money

PAYMENT_PATTERNS = [
    r"\b(registration|processing|training|joining|verification|onboarding|"
    r"application|kit|id card|interview|security)\s+(fee|fees|charge|charges|amount|deposit)\b",
    r"\b(refundable|security)\s+deposit\b",
    r"\bpay\s+(?:a\s+|the\s+|only\s+)?(?:₹|rs\.?|inr)\s*\d",
    r"\b(?:transfer|deposit|send)\s+(?:₹|rs\.?|inr)\s*\d",
    r"\bfee\s+of\s+(?:₹|rs\.?|inr)\s*\d",
]


def payment_request(l: Listing):
    hit = _find(PAYMENT_PATTERNS, l.text)
    if hit:
        return _flag("payment_request", "Asks you to pay",
                     f'Mentions "{hit}". Real employers never charge candidates '
                     f"to apply, train or join.")
    return None


# ------------------------------------------------- 2. documents too early

# Bare "pan" is left out on purpose: it would match "pan-India".
DOC_WORDS = (r"\b(aadhaar|aadhar|pan\s*card|pan\s*number|pan\s*details|bank\s*account|"
             r"account\s*number|ifsc|passbook|cancelled\s*cheque|debit\s*card|"
             r"atm\s*card|upi\s*pin|otp)\b")
REQUEST_WORDS = r"\b(send|share|submit|upload|provide|whatsapp|fill|mail|email|attach)\b"
AFTER_OFFER = r"\b(after|post|upon|on)\s+(selection|joining|offer|onboarding|being selected)\b"


def sensitive_documents(l: Listing):
    for s in _sentences(l.text):
        doc = re.search(DOC_WORDS, s, re.IGNORECASE)
        if doc and re.search(REQUEST_WORDS, s, re.IGNORECASE) \
                and not re.search(AFTER_OFFER, s, re.IGNORECASE):
            return _flag("sensitive_documents", "Wants ID or bank details up front",
                         f'Asks for "{doc.group(0)}" before any interview or offer. '
                         f"KYC and bank details are collected only after you join.")
    return None


# ----------------------------------------------------------- 3. deadlines

PRESSURE_PATTERNS = [
    r"\bwithin\s+\d+\s*(hours?|hrs?|minutes?|mins?)\b",
    r"\bin\s+(the\s+)?next\s+\d+\s*(hours?|hrs?)\b",
    r"\b24\s*(hours?|hrs?)\b",
    r"\btoday\s+only\b", r"\bby\s+(today|tonight)\b", r"\bbefore\s+midnight\b",
    r"\blast\s+date\s+(is\s+)?today\b",
    r"\b(limited|only\s+\d+)\s+(seats?|slots?|positions?)\s*(left|remaining|available)?\b",
    r"\bact\s+(now|fast)\b", r"\bimmediately\s+or\b", r"\boffer\s+expires\b",
]


def pressure_deadline(l: Listing):
    hit = _find(PRESSURE_PATTERNS, l.text)
    if hit:
        return _flag("pressure_deadline", "Pressure deadline",
                     f'Says "{hit}". Artificial urgency is meant to stop you checking '
                     f"the offer before you act.")
    return None


# ------------------------------------------------------------ 4. greeting

GREETING_PATTERNS = [
    r"\b(dear|hello|hi)\s+(candidate|applicant|job\s*seeker|aspirant|student|"
    r"selected\s+candidate|sir\s*/\s*madam|sir\s+or\s+madam|sir/mam)\b",
]


def generic_greeting(l: Listing):
    hit = _find(GREETING_PATTERNS, l.text)
    if hit:
        return _flag("generic_greeting", "Generic greeting",
                     f'Opens with "{hit}" instead of your name, which suggests a mass '
                     f"message rather than a reply to your application.")
    return None


# ---------------------------------------------------------- 5. the domain

def domain_check(l: Listing):
    """One rule, two possible flags: a lookalike is far worse than a mismatch."""
    if not l.email or not l.website or is_free_email(l.email):
        return None                        # free email is its own rule below
    result = compare_domains(l.email, l.website)
    sender = registered_domain(host_from_email(l.email))
    if result == "lookalike":
        return _flag("lookalike_domain", "Lookalike sender domain",
                     f"Email comes from {sender}, which imitates the company website "
                     f"{l.website}. Scammers register near-copies of real domains.")
    if result == "different":
        return _flag("domain_mismatch", "Sender domain doesn't match",
                     f"Email comes from {sender}, not the company website {l.website}. "
                     f"Could be a recruiting agency, but check it.")
    return None


# ------------------------------------------------------ 6. free webmail HR

def free_email_domain(l: Listing):
    if l.email and is_free_email(l.email):
        sender = registered_domain(host_from_email(l.email))
        return _flag("free_email_domain", "Recruiter uses free email",
                     f"Sent from {sender}. Company HR teams write from the company's "
                     f"own domain, not a free webmail account.")
    return None


# ---------------------------------------------------------- 7. the salary

FRESHER_PATTERNS = [
    r"\bno\s+(prior\s+)?experience\b", r"\bfreshers?\b", r"\b0\s+years?\b",
    r"\bintern(ship)?\b", r"\bstudents?\b", r"\bhousewi(fe|ves)\b",
    r"\banyone\s+can\s+(apply|join)\b", r"\b(10th|12th)\s+pass\b",
]

# Monthly pay above these is "far above market" for someone with no experience.
# Judgement calls, deliberately generous so real offers don't trip them.
MAX_MONTHLY_INTERN = 40_000
MAX_MONTHLY_FRESHER = 1_00_000

# A pay figure: "₹25,000", "Rs. 25k", or after "earn" with no symbol ("earn 3000").
# An optional range ("3000 to 8000", "₹15,000 - ₹20,000") keeps the top end.
MONEY_RE = re.compile(
    r"(?:(?:₹|rs\.?|inr)\s*|\bearn\s+(?:up\s+to\s+)?)"
    r"(\d[\d,]*(?:\.\d+)?)"
    r"(?:\s*(?:to|-)\s*(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?))?"
    r"\s*(k|lakhs?|lacs?|l)?\b", re.IGNORECASE)
LPA_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:lpa|lakhs?\s+per\s+annum)\b", re.IGNORECASE)
# The period word must come right after the number ("₹500 per day", "₹500/day",
# "₹500 daily"), so "₹500 within 24 hours" is not read as hourly pay.
PERIOD_PREFIX = r"\s*(?:/-)?\s*(?:per|a|an|every|each|/)?\s*"
PERIODS = [  # (period word, multiplier to get a monthly figure)
    (r"(hour|hr)s?\b|hourly\b", 160),
    (r"(day|daily)\b", 25),
    (r"(week|weekly)\b", 4.33),
    (r"(month|monthly|mo)\b", 1),
    (r"(year|yearly|annum|annually)\b|p\.?a\.?(?![a-z])", 1 / 12),
]


def monthly_amounts(text):
    """
    Every pay figure in the text, converted to rupees per month.
    '₹3,000 per day' -> 75000, '6 LPA' -> 50000, '₹25k/month' -> 25000.
    A figure with no period word nearby is assumed to be monthly.
    """
    out = []
    for m in MONEY_RE.finditer(text):
        value = float((m.group(2) or m.group(1)).replace(",", ""))   # top of a range
        unit = (m.group(3) or "").lower()
        if unit == "k":
            value *= 1_000
        elif unit:                                   # lakh / lac / l
            value *= 1_00_000
        after = text[m.end(): m.end() + 20].lower()  # look just past the number
        multiplier = 1
        for pattern, mult in PERIODS:
            if re.match(PERIOD_PREFIX + "(?:" + pattern + ")", after):
                multiplier = mult
                break
        out.append(value * multiplier)
    for m in LPA_RE.finditer(text):
        out.append(float(m.group(1)) * 1_00_000 / 12)
    return out


def unrealistic_salary(l: Listing):
    fresher = _find(FRESHER_PATTERNS, l.text)
    amounts = monthly_amounts(l.text)
    if not fresher or not amounts:
        return None
    is_intern = re.search(r"\bintern(ship)?\b", l.text, re.IGNORECASE)
    limit = MAX_MONTHLY_INTERN if is_intern else MAX_MONTHLY_FRESHER
    top = max(amounts)
    if top > limit:
        return _flag("unrealistic_salary", "Pay far above market",
                     f"Offers about ₹{top:,.0f} a month for a \"{fresher}\" role; "
                     f"typical is under ₹{limit:,}. Too-good pay is the bait.")
    return None


# -------------------------------------------------------- 8. commission only

COMMISSION_PATTERNS = [
    r"\b(commission[\s-]+only|only\s+commission|100\s*%\s*commission)\b",
    r"\bcommission[\s-]+(basis|based)\b",
    r"\bno\s+(fixed|basic)\s+(salary|pay|stipend)\b",
    r"\bearn\s+(per|for\s+every|on\s+every)\s+(sale|referral|joining|task|order)\b",
    r"\bunlimited\s+(earning|earnings|income)\b",
]


def commission_only(l: Listing):
    hit = _find(COMMISSION_PATTERNS, l.text)
    if hit:
        return _flag("commission_only", "Commission-only pay",
                     f'Says "{hit}". With no fixed pay, you carry all the risk; this is '
                     f"common in pyramid and recruitment-fee schemes.")
    return None


# ----------------------------------------------------- 9. postings vs hires

MIN_POSTINGS = 10
MAX_HIRE_RATE = 0.05   # fewer than 1 hire per 20 postings


def posting_hire_ratio(l: Listing):
    if l.postings is None or l.hires is None or l.postings < MIN_POSTINGS:
        return None
    rate = l.hires / l.postings
    if rate < MAX_HIRE_RATE:
        return _flag("posting_hire_ratio", "Posts a lot, hires almost no one",
                     f"{l.postings} postings but only {l.hires} hires ({rate:.0%}). "
                     f"Fake employers post constantly to harvest applicants.")
    return None


# ------------------------------------------------------------ 10. vagueness

VAGUE_PATTERNS = [
    r"\b(simple|easy)\s+(online\s+)?(work|task|tasks|job)\b",
    r"\bcopy[\s-]*paste\b", r"\btyping\s+work\b",
    r"\bdata\s+entry\s+from\s+(home|mobile|phone)\b",
    r"\blike\s+(and|&)\s+subscribe\b",
    r"\b(rate|review|like)\s+(products|hotels|videos|youtube)\b",
    r"\bno\s+(skills?|qualifications?)\s+(required|needed)\b",
    r"\bjust\s+need\s+a\s+(smart\s*phone|phone|mobile)\b",
    r"\bwork\s+(only\s+)?(1|2|one|two)[\s-]+hours?\b",
]
DETAIL_WORDS = (r"\b(responsibilit|requirement|qualification|skill|dut(y|ies)|"
                r"you will|you'll|tech stack|experience with)")
MIN_WORDS_WITHOUT_DETAILS = 40


def vague_role(l: Listing):
    hit = _find(VAGUE_PATTERNS, l.text)
    if hit:
        return _flag("vague_role", "Vague role description",
                     f'Describes the job as "{hit}" with no real duties. Real roles say '
                     f"what you will do and what skills you need.")
    words = len(l.text.split())
    if words < MIN_WORDS_WITHOUT_DETAILS and not re.search(DETAIL_WORDS, l.text, re.IGNORECASE):
        return _flag("vague_role", "Vague role description",
                     f"Only {words} words and no responsibilities, requirements or "
                     f"skills are listed.")
    return None


# Every rule, in the order flags are shown.
RULES = [
    payment_request, sensitive_documents, domain_check, free_email_domain,
    unrealistic_salary, commission_only, posting_hire_ratio,
    pressure_deadline, vague_role, generic_greeting,
]
