"""
Score the checker against the labelled examples in data/listings.json.

    python evaluate.py            # summary + every mistake
    python evaluate.py --all      # also print each listing's score and flags

A listing counts as "flagged" when check() says likely_scam (score >= HIGH_RISK).
"""

import json
import os
import sys

from scamcheck import check

HERE = os.path.dirname(os.path.abspath(__file__))


def main(show_all=False):
    with open(os.path.join(HERE, "data", "listings.json"), encoding="utf-8") as f:
        listings = json.load(f)

    tp = fp = tn = fn = 0
    mistakes = []
    for item in listings:
        r = check(item["text"], item.get("website", ""), item.get("email", ""),
                  item.get("postings"), item.get("hires"))
        is_scam = item["label"] == "scam"
        if r["likely_scam"] and is_scam:
            tp += 1
        elif r["likely_scam"] and not is_scam:
            fp += 1
            mistakes.append(("FALSE ALARM", item, r))
        elif not r["likely_scam"] and is_scam:
            fn += 1
            mistakes.append(("MISSED SCAM", item, r))
        else:
            tn += 1
        if show_all:
            rules = ", ".join(f["rule"] for f in r["flags"]) or "-"
            print(f"  {item['id']:<8} {item['label']:<5} score {r['score']:>3} "
                  f"{r['level']:<6} {rules}")

    total = len(listings)
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    print(f"\n  {total} listings ({tp + fn} scam, {tn + fp} legit)")
    print(f"  correct           {tp + tn}/{total}  ({(tp + tn) / total:.0%})")
    print(f"  scams caught      {tp}/{tp + fn}  (recall {recall:.0%})")
    print(f"  false alarms      {fp}/{tn + fp}")
    print(f"  precision         {precision:.0%}  (of listings flagged, share that were scams)")

    if mistakes:
        print("\n  Mistakes:")
    for kind, item, r in mistakes:
        rules = ", ".join(f["rule"] for f in r["flags"]) or "no flags"
        print(f"    {kind:<12} {item['id']:<8} score {r['score']:>3}  [{rules}]")
        print(f"                 {item['note']}")
    return tp + tn, total


if __name__ == "__main__":
    main(show_all="--all" in sys.argv)
