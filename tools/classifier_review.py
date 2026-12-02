#!/usr/bin/env python3
"""READ-ONLY. Is the OSINT-2 classifier right to reject almost everything, or too strict?

    AWS_PROFILE=relayshield python3 tools/classifier_review.py
    AWS_PROFILE=relayshield python3 tools/classifier_review.py --sample 40

WHY. The first scheduled-style run (2026-12-02) processed 200 pending_review channels and approved 1, rejected 199. That is
either keyword search returning mostly noise (plausible: search hits are channels that merely contain the word) or a classifier
prompt set too strict (it defaults to REJECT). A count cannot tell those apart; reading the reasons can. This prints the
approve/reject split by the keyword that found each channel, and a random sample of rejections with the classifier's own
reason, so a human can judge whether real criminal channels are being thrown away. It writes nothing.
"""
import argparse
import random
import sys
from collections import Counter

ACCOUNT = "239677749008"
TABLE = "relayshield_intel_channels"


def summarise(rows, sample, rng=random):
    rejected = [r for r in rows if r.get("category") == "rejected_by_classifier"]
    approved = [r for r in rows if r.get("classifier_reason") and r.get("active") is True]
    by_kw = Counter(r.get("keyword_match") or r.get("discovery_method") or "n/a" for r in rejected)
    ok_kw = Counter(r.get("keyword_match") or r.get("discovery_method") or "n/a" for r in approved)
    picks = rng.sample(rejected, min(sample, len(rejected)))
    return {"rejected": len(rejected), "approved": len(approved), "rejected_by_keyword": by_kw,
            "approved_by_keyword": ok_kw, "sample": picks}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=25)
    a = ap.parse_args(argv)
    import boto3
    got = boto3.client("sts", region_name="us-east-1").get_caller_identity()["Account"]
    if got != ACCOUNT:
        print(f"Refusing to run: credentials resolve to {got}, not {ACCOUNT}. Use AWS_PROFILE=relayshield.")
        return 2
    t = boto3.resource("dynamodb", region_name="us-east-1").Table(TABLE)
    resp = t.scan(ProjectionExpression="username, category, active, keyword_match, discovery_method, "
                                       "classifier_reason, description, member_count")
    rows = list(resp.get("Items", []))
    while "LastEvaluatedKey" in resp:
        resp = t.scan(ExclusiveStartKey=resp["LastEvaluatedKey"],
                      ProjectionExpression="username, category, active, keyword_match, discovery_method, "
                                           "classifier_reason, description, member_count")
        rows.extend(resp.get("Items", []))
    s = summarise(rows, a.sample)
    print(f"rejected_by_classifier: {s['rejected']}   approved by classifier (active, has a reason): {s['approved']}")
    print("\nAPPROVED by the keyword or method that found them:")
    for k, n in s["approved_by_keyword"].most_common(15):
        print(f"  {n:4d}  {k}")
    print("\nREJECTED by the keyword or method that found them (top 15):")
    for k, n in s["rejected_by_keyword"].most_common(15):
        print(f"  {n:4d}  {k}")
    print(f"\nRANDOM SAMPLE of {len(s['sample'])} rejections. Read these: a real criminal channel here means the prompt is too strict.")
    for r in s["sample"]:
        print(f"- @{r.get('username')}  members={r.get('member_count')}  found by: {r.get('keyword_match') or r.get('discovery_method')}")
        print(f"    title: {str(r.get('description'))[:90]}")
        print(f"    reason: {str(r.get('classifier_reason'))[:160]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
