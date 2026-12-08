# Job Scam Checker

**Live demo:** _link coming once deployed_

Paste an internship or job listing and get a **risk score (0–100)** plus a list
of **red flags, each with the reason it was raised** and the text that triggered it.

Rules first. Every decision can be traced to a specific rule and a quoted piece
of the listing, so there is no black box to trust.

## Results on the example set

`python evaluate.py` scores the checker against 24 labelled listings in
[`data/listings.json`](data/listings.json) (12 scams, 12 legitimate):

| | |
|---|---|
| correct | **22 / 24** (92%) |
| scams caught | 10 / 12 (recall 83%) |
| false alarms on real listings | **0 / 12** |

The two misses are printed by `evaluate.py` with their reasons. Both score 35,
just under the "high" cutoff of 40, and both land in the **unclear** band:

- a fake employer whose only signals are 240 postings vs 3 hires and a thin description
- a polite, realistic offer whose only red flag is asking for bank details before the interview

**Read these numbers with care.** I wrote the rules and the examples, so this is
not a held-out test. The set deliberately includes hard cases (a real startup
founder writing from Gmail, a recruiting agency on a different domain, a real
offer that says "confirm within 7 days", a scam with no fee keywords), but an
honest accuracy figure needs listings collected by someone else.

The first run scored 21/24. The extra catch came from fixing a parser bug
(pay written without ₹, e.g. "earn 3000 to 8000 daily"). Rule weights were
**not** tuned to the set.

## The rules

| Rule | Points | Fires when |
|---|---|---|
| Asks you to pay | 45 | registration / training / processing fee, refundable deposit, "pay ₹…" |
| Lookalike sender domain | 40 | `acme.in` vs `acme.com`, `acrne.com` (≤ 2 letters off), `acme-careers.com` |
| ID or bank details up front | 35 | Aadhaar, PAN, bank account, IFSC, OTP **and** a request verb in the same sentence, unless it says "after joining/offer" |
| Pay far above market | 25 | a "fresher / no experience / intern" role paying > ₹40k/month (intern) or > ₹1L/month (fresher) |
| Recruiter uses free email | 25 | sender on gmail, outlook, yahoo, rediffmail, … |
| Sender domain doesn't match | 20 | an unrelated domain (could be an agency, so lower weight) |
| Commission-only pay | 20 | "commission only", "no fixed salary", "earn per joining", "unlimited earning" |
| Posts a lot, hires almost no one | 20 | ≥ 10 postings and < 5% of them led to a hire (optional inputs) |
| Pressure deadline | 15 | "within 24 hours", "today only", "only 3 seats left" |
| Vague role | 15 | "simple online work", "copy paste", "like and subscribe", or a very short post with no duties or skills |
| Generic greeting | 10 | "Dear Candidate", "Hello Applicant", "Dear Sir/Madam" |

Score = sum of points, capped at 100. **High ≥ 40, medium 20–39, low < 20.**
A single strong signal (payment request, lookalike domain) is enough for "high";
weak signals have to stack up. The weights are judgement calls, kept in one
dict (`POINTS` in `scamcheck/rules.py`) so they are easy to argue about.

## How it works

```
scamcheck/
  domains.py   registered domain, free-email list, edit distance, lookalike check
  rules.py     the rules: each takes a Listing, returns a Flag or None
  checker.py   runs every rule, sums points, picks the risk level
app.py         Flask: the form at /, JSON at POST /api/check
evaluate.py    accuracy on data/listings.json
tests/         unit tests: every rule has cases that must fire and must not
```

Some design choices:

- **Rules are independent functions.** Adding a rule means writing one function
  and adding it to `RULES`; nothing else changes, and each rule is tested alone.
- **Every rule has negative tests.** A rule that fires on everything is as
  useless as one that never fires, so each test class checks both.
- **Lookalike domains use edit distance.** Levenshtein distance ≤ 2 catches
  one-letter swaps and the `rn` → `m` trick (`acrne` vs `acme`). Names shorter
  than 4 letters are skipped, because almost every short name is "close" to
  another.
- **The registered domain is compared, not the full host.** That way
  `hr@mail.acme.com` matches `careers.acme.com`, and `.co.in` is handled as one suffix.
- **Salary is normalised to rupees per month.** "₹3,000 per day", "6 LPA" and
  "25k/month" are all compared on the same scale. The period word must come
  right after the number, so "pay ₹500 within 24 hours" isn't read as hourly pay.

## Run it

```
pip install -r requirements.txt
python app.py                 # http://localhost:5000
python -m unittest -v         # 43 tests
python evaluate.py --all      # accuracy, with every listing's score and flags
```

API:

```
curl -X POST localhost:5000/api/check -H "Content-Type: application/json" \
  -d '{"text": "Dear Candidate, pay registration fee Rs 499", "email": "hr@gmail.com"}'
```

## Next: an optional LLM layer

Same idea as my other project [Recoup](https://github.com/ChethanM27/recoup):
rules first, model only for unclear cases. `check()` already returns
`"unclear": true` for the medium band, and only those listings would be sent to
a model. The model's answer would be treated as untrusted input: it could add
one flag from a fixed list, with a capped number of points, and it could never
remove a flag a rule raised.

## Limits

- English (and Roman-script Hinglish) keyword rules only; a scam written to
  avoid these phrases will get through.
- No live lookups: it doesn't check WHOIS domain age, company registries or
  job-board data. Postings and hires are typed in by hand.
- All companies, people and domains in the examples are fictional.
