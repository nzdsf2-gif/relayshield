#!/usr/bin/env python3
"""Well-Architected SEC 7 (data classification): map every data store to a class, tag it, check it weekly. Dry run by default.

    AWS_PROFILE=relayshield python3 tools/wafr_data_classification.py                 # read-only, all steps
    AWS_PROFILE=relayshield python3 tools/wafr_data_classification.py --report        # read-only, every resource and its class
    AWS_PROFILE=relayshield python3 tools/wafr_data_classification.py --step s3       # one step
    AWS_PROFILE=relayshield python3 tools/wafr_data_classification.py --apply         # add the tag where it is missing
    AWS_PROFILE=relayshield python3 tools/wafr_data_classification.py --check         # read-only, exit 1 on ANY gap

Steps: dynamodb (every table), s3 (every bucket in the region), sqs (every queue). The class scheme is the five-class
table in the adopted Information Security Policy section 4; the mapping from resource name to class is
tools/wafr_data_classification_spec.json (first matching rule wins). The class is written as the tag DataClass.

States:
  ok            tagged, and the tag agrees with the spec (or the tag is a valid class and the spec has no rule)
  todo          untagged and the spec has a rule: APPLY adds the tag
  conflict      tagged with a value the spec does not allow, or one that differs from the spec. NEVER overwritten:
                a human decided that tag, and the tool does not know better
  unclassified  untagged and no rule matches: a new store nobody has classified. The owner adds a rule; the tool
                never guesses a class
  blocked       could not be read, or (S3) cannot be tagged without losing tags; reported, never touched

WHAT THIS EVIDENCES, AND WHAT IT DOES NOT. It supports "Understand your data classification scheme" (a written scheme,
adopted, applied to every store and visible on the resource) and "Automate identification and classification" (a
scheduled check that goes red on any store with no class, which is how a new table is caught the week it appears).
It does not inspect the CONTENTS of a store: it classifies by name and by tag. Content scanning is Amazon Macie, a paid
service, and is deliberately not used. Say so in the Note. A mapping with owner_reviewed false is a proposal.

S3 put_bucket_tagging REPLACES the whole tag set, so applying merges the new tag into the existing ones, and refuses to
touch a bucket that has aws: tags (they cannot be re-sent) or ten tags already.

Refuses to run unless the credentials resolve to the RelayShield account, because the shell default profile is the
pre-audit account.
"""
import argparse
import fnmatch
import json
import sys
from pathlib import Path

SPEC = Path(__file__).resolve().parent / "wafr_data_classification_spec.json"
STEPS = ("dynamodb", "s3", "sqs")
ATTENTION = ("conflict", "unclassified", "blocked")
S3_TAG_LIMIT = 10


def code(e):
    return getattr(e, "response", {}).get("Error", {}).get("Code", type(e).__name__)


def paged(fn, key, token_in, token_out, **kw):
    token = None
    while True:
        r = fn(**kw, **({token_in: token} if token else {}))
        yield from r.get(key, [])
        token = r.get(token_out)
        if not token:
            return


def classify(name, kind, spec):
    """(class, proposed) from the first rule that matches, else (None, False)."""
    for rule in spec["rules"]:
        if rule.get("kind", "any") not in ("any", kind):
            continue
        if fnmatch.fnmatchcase(name, rule["match"]):
            return rule["class"], bool(rule.get("proposed"))
    return None, False


def decide(name, kind, spec, tags):
    """Pure decision. tags is a dict of the resource's existing tags. Returns (state, detail, cls_to_apply, proposed)."""
    key = spec["tag_key"]
    classes = spec["classes"]
    expected, proposed = classify(name, kind, spec)
    current = tags.get(key)
    if current is not None:
        if current in spec.get("not_held", []):
            return "conflict", f"tagged {current!r}, but the policy says RelayShield holds no such data; NOT changed, check the store", None, False
        if current not in classes:
            return "conflict", f"tag {key}={current!r} is not one of the classes in the spec; NOT changed", None, False
        if expected and expected != current:
            return "conflict", f"tagged {current!r} but the spec says {expected!r}; NOT changed, decide which is right", None, False
        return "ok", current, None, proposed
    if expected:
        return "todo", f"add {key}={expected}", expected, proposed
    return "unclassified", "no tag and no rule matches; add a rule to the spec (never guessed)", None, False


# ------------------------------------------------------------------- readers
def ddb_tags(ddb, arn):
    return {t["Key"]: t["Value"] for t in paged(ddb.list_tags_of_resource, "Tags", "NextToken", "NextToken", ResourceArn=arn)}


def s3_tags(s3, bucket):
    try:
        return {t["Key"]: t["Value"] for t in s3.get_bucket_tagging(Bucket=bucket).get("TagSet", [])}
    except Exception as e:
        if code(e) == "NoSuchTagSet":
            return {}
        raise


def sqs_tags(sqs, url):
    return dict(sqs.list_queue_tags(QueueUrl=url).get("Tags") or {})


# --------------------------------------------------------------------- plans
def plan_dynamodb(c, spec):
    rows = []
    for t in paged(c["dynamodb"].list_tables, "TableNames", "ExclusiveStartTableName", "LastEvaluatedTableName"):
        try:
            arn = c["dynamodb"].describe_table(TableName=t)["Table"]["TableArn"]
            tags = ddb_tags(c["dynamodb"], arn)
        except Exception as e:
            rows.append((t, "blocked", f"cannot read ({code(e)})", None, False))
            continue
        state, detail, cls, prop = decide(t, "dynamodb", spec, tags)
        rows.append((t, state, detail, {"arn": arn, "cls": cls} if cls else None, prop))
    return rows


def plan_s3(c, spec):
    rows = []
    s3 = c["s3"]
    for b in s3.list_buckets().get("Buckets", []):
        name = b["Name"]
        try:
            loc = s3.get_bucket_location(Bucket=name).get("LocationConstraint") or "us-east-1"
            if loc != spec["region"]:
                rows.append((name, "skipped", f"lives in {loc}, not {spec['region']}", None, False))
                continue
            tags = s3_tags(s3, name)
        except Exception as e:
            rows.append((name, "blocked", f"cannot read ({code(e)})", None, False))
            continue
        state, detail, cls, prop = decide(name, "s3", spec, tags)
        if state == "todo":
            reserved = [k for k in tags if k.lower().startswith("aws:")]
            if reserved:
                rows.append((name, "blocked", f"has aws: tags ({', '.join(sorted(reserved))}) that put_bucket_tagging cannot preserve; tag it by hand", None, prop))
                continue
            if len(tags) >= S3_TAG_LIMIT:
                rows.append((name, "blocked", f"already has {len(tags)} tags, the S3 limit is {S3_TAG_LIMIT}; free one by hand", None, prop))
                continue
        rows.append((name, state, detail, {"tags": tags, "cls": cls} if cls else None, prop))
    return rows


def plan_sqs(c, spec):
    rows = []
    for url in paged(c["sqs"].list_queues, "QueueUrls", "NextToken", "NextToken"):
        name = url.rsplit("/", 1)[-1]
        try:
            tags = sqs_tags(c["sqs"], url)
        except Exception as e:
            rows.append((name, "blocked", f"cannot read ({code(e)})", None, False))
            continue
        state, detail, cls, prop = decide(name, "sqs", spec, tags)
        rows.append((name, state, detail, {"url": url, "cls": cls} if cls else None, prop))
    return rows


# ------------------------------------------------------------------- appliers
def apply_dynamodb(c, rows, spec):
    for name, state, _d, act, _p in rows:
        if state == "todo":
            c["dynamodb"].tag_resource(ResourceArn=act["arn"], Tags=[{"Key": spec["tag_key"], "Value": act["cls"]}])
            yield f"{name}: {spec['tag_key']}={act['cls']}"


def apply_s3(c, rows, spec):
    for name, state, _d, act, _p in rows:
        if state == "todo":
            merged = [{"Key": k, "Value": v} for k, v in act["tags"].items()] + [{"Key": spec["tag_key"], "Value": act["cls"]}]
            c["s3"].put_bucket_tagging(Bucket=name, Tagging={"TagSet": merged})
            yield f"{name}: {spec['tag_key']}={act['cls']}"


def apply_sqs(c, rows, spec):
    for name, state, _d, act, _p in rows:
        if state == "todo":
            c["sqs"].tag_queue(QueueUrl=act["url"], Tags={spec["tag_key"]: act["cls"]})
            yield f"{name}: {spec['tag_key']}={act['cls']}"


PLAN = {"dynamodb": plan_dynamodb, "s3": plan_s3, "sqs": plan_sqs}
APPLY = {"dynamodb": apply_dynamodb, "s3": apply_s3, "sqs": apply_sqs}


# ----------------------------------------------------------------------- main
def run(clients, account_of, spec, apply, steps, check=False, report=False, out=print):
    got = account_of()
    if got != spec["account"]:
        out(f"Refusing to run: credentials resolve to account {got}, not {spec['account']}. Use AWS_PROFILE=relayshield.")
        return 2
    if apply and check:
        out("--apply and --check are opposites; pick one.")
        return 2
    if not spec.get("owner_reviewed"):
        out("NOTE: the class mapping in the spec is a PROPOSAL (owner_reviewed is false). Read --report and correct it before relying on it.")
    attention = todo_any = False
    totals = {}
    for step in steps:
        out(f"\n== {step}")
        rows = PLAN[step](clients, spec)
        done = list(APPLY[step](clients, rows, spec)) if apply else []
        for name, state, detail, _a, prop in rows:
            if state in ("ok",) and report:
                out(f"  {'ok':<12} {name}  {detail}{'  (proposed)' if prop else ''}")
            elif state != "ok":
                out(f"  {state.upper():<12} {name}  {detail}".rstrip())
        for name, state, detail, act, _p in rows:
            cls = detail if state == "ok" else (act or {}).get("cls")
            if cls and state in ("ok", "todo"):
                totals[cls] = totals.get(cls, 0) + 1
        ok = sum(r[1] == "ok" for r in rows)
        todo = sum(r[1] == "todo" for r in rows)
        bad = [r for r in rows if r[1] in ATTENTION]
        attention |= bool(bad)
        todo_any |= bool(todo)
        for d in done:
            out(f"  CHANGED      {d}")
        out(f"  {step}: {ok} classified, {todo} to tag, {len(bad)} need attention, {sum(r[1] == 'skipped' for r in rows)} skipped.")
    out("\nBy class (classified or about to be): " + (", ".join(f"{k} {v}" for k, v in sorted(totals.items())) or "none"))
    if not apply:
        out("\nDry run only. Re-run with --apply to add the tags." if not check else "\nCheck only.")
    return 1 if attention or (check and todo_any) else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--step", choices=STEPS + ("all",), default="all")
    ap.add_argument("--spec", default=str(SPEC))
    a = ap.parse_args(argv)
    spec = json.load(open(a.spec))
    import boto3
    r = spec["region"]
    clients = {n: boto3.client(n, region_name=r) for n in ("s3", "sqs", "dynamodb")}
    sts = boto3.client("sts", region_name=r)
    steps = STEPS if a.step == "all" else (a.step,)
    return run(clients, lambda: sts.get_caller_identity()["Account"], spec, a.apply, steps, a.check, a.report)


if __name__ == "__main__":
    sys.exit(main())
