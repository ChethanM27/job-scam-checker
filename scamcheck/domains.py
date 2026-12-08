"""
Small helpers for comparing a sender's email domain with a company website.

We only need three questions answered:
  1. What is the "registered" domain? (careers.acme.com -> acme.com)
  2. Is this a free webmail provider? (gmail.com, outlook.com, ...)
  3. Do two domains look deceptively alike? (acme.com vs acme.in, acrne.com)
"""

from urllib.parse import urlparse

# Free webmail providers. A real company's HR team writes from the company's
# own domain, not from one of these.
FREE_EMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "ymail.com",
    "outlook.com", "hotmail.com", "live.com", "msn.com", "rediffmail.com",
    "icloud.com", "aol.com", "proton.me", "protonmail.com", "zoho.com",
}

# Suffixes where the registered domain has three labels, not two.
# careers.acme.co.in -> acme.co.in (not co.in)
TWO_PART_SUFFIXES = {
    "co.in", "net.in", "org.in", "firm.in", "gen.in", "ind.in", "ac.in",
    "co.uk", "org.uk", "ac.uk", "com.au", "co.jp", "com.sg",
}


def host_from_url(url: str) -> str:
    """'https://www.Acme.com/careers' -> 'www.acme.com'. Accepts bare hosts too."""
    url = (url or "").strip().lower()
    if not url:
        return ""
    if "://" not in url:
        url = "http://" + url          # urlparse needs a scheme to find the host
    return (urlparse(url).hostname or "").strip(".")


def host_from_email(email: str) -> str:
    """'HR@Acme.com' -> 'acme.com'. Returns '' if there is no '@'."""
    email = (email or "").strip().lower()
    if "@" not in email:
        return ""
    return email.rsplit("@", 1)[1].strip(".")


def registered_domain(host: str) -> str:
    """'mail.careers.acme.co.in' -> 'acme.co.in', 'www.acme.com' -> 'acme.com'."""
    labels = [p for p in (host or "").lower().split(".") if p]
    if len(labels) < 2:
        return ".".join(labels)
    if ".".join(labels[-2:]) in TWO_PART_SUFFIXES and len(labels) >= 3:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def split_name_suffix(domain: str) -> tuple:
    """'acme.co.in' -> ('acme', 'co.in'), 'acme.com' -> ('acme', 'com')."""
    name, _, suffix = domain.partition(".")
    return name, suffix


def edit_distance(a: str, b: str) -> int:
    """
    Levenshtein distance: the fewest single-letter inserts, deletes or swaps
    that turn a into b. 'acme' -> 'acne' is 1. Classic dynamic programming,
    keeping only the previous row.
    """
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i]
        for j, cb in enumerate(b, start=1):
            cur.append(min(prev[j] + 1,               # delete from a
                           cur[j - 1] + 1,            # insert into a
                           prev[j - 1] + (ca != cb)))  # substitute (free if equal)
        prev = cur
    return prev[-1]


def is_free_email(email: str) -> bool:
    return registered_domain(host_from_email(email)) in FREE_EMAIL_DOMAINS


def compare_domains(email: str, website: str) -> str:
    """
    Returns one of:
      "match"      - same registered domain (hr@careers.acme.com vs acme.com)
      "lookalike"  - same name with a different ending (acme.in vs acme.com),
                     or a name one or two letters off (acrne.com vs acme.com)
      "different"  - unrelated domains
      "unknown"    - one of the inputs is missing
    """
    e = registered_domain(host_from_email(email))
    w = registered_domain(host_from_url(website))
    if not e or not w:
        return "unknown"
    if e == w:
        return "match"
    e_name, _ = split_name_suffix(e)
    w_name, _ = split_name_suffix(w)
    if e_name == w_name:
        return "lookalike"            # acme.in pretending to be acme.com
    # Short names would make almost everything "close", so require length 4+.
    if min(len(e_name), len(w_name)) >= 4:
        if edit_distance(e_name, w_name) <= 2:
            return "lookalike"        # acrne.com, acmee.com, acm3.com vs acme.com
        if w_name in e_name:
            return "lookalike"        # acme-careers.com, acmehr.com vs acme.com
    return "different"
