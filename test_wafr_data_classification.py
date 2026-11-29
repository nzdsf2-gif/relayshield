"""tools/wafr_data_classification.py: SEC 7, data classification.

Two layers, because a fake written by the same hand as the code proves nothing about the library:
  * Fake clients test the DECISIONS (never overwrite a tag a human set, never guess a class, S3 apply MERGES
    into existing tags, aws: tags and the ten-tag limit block rather than lose data, dry run writes nothing,
    check mode fails on a gap, wrong account refused, the shipped spec is internally consistent).
  * botocore's Stubber over the REAL dynamodb / s3 / sqs models tests the SHAPES: every request the tool makes is
    validated against the model and every response it parses is a legal one.
    Skipped (and said so) where boto3 is not installed; CI installs it from tests_requirements.txt."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import wafr_data_classification as T  # noqa: E402

SPEC = json.load(open(ROOT / "tools" / "wafr_data_classification_spec.json"))
ACCT = SPEC["account"]
KEY = SPEC["tag_key"]
P, M, S, I = ("customer-personal-data", "customer-proxy-metadata", "secrets-and-keys", "public-or-internal")


class CE(Exception):
    def __init__(self, c):
        self.response = {"Error": {"Code": c}}


class FakeDDB:
    def __init__(self, tables):  # name -> tags dict
        self.t, self.tagged = tables, []

    def list_tables(self, **kw):
        return {"TableNames": list(self.t)}

    def describe_table(self, TableName):
        return {"Table": {"TableArn": f"arn:aws:dynamodb:us-east-1:{ACCT}:table/{TableName}"}}

    def list_tags_of_resource(self, ResourceArn, **kw):
        n = ResourceArn.rsplit("/", 1)[-1]
        return {"Tags": [{"Key": k, "Value": v} for k, v in self.t[n].items()]}

    def tag_resource(self, ResourceArn, Tags):
        self.tagged.append((ResourceArn.rsplit("/", 1)[-1], Tags))


class FakeS3:
    def __init__(self, buckets):  # name -> dict(tags, region)
        self.b, self.puts = buckets, []

    def list_buckets(self):
        return {"Buckets": [{"Name": n} for n in self.b]}

    def get_bucket_location(self, Bucket):
        r = self.b[Bucket].get("region", "us-east-1")
        return {"LocationConstraint": None if r == "us-east-1" else r}

    def get_bucket_tagging(self, Bucket):
        tags = self.b[Bucket].get("tags", {})
        if not tags:
            raise CE("NoSuchTagSet")
        return {"TagSet": [{"Key": k, "Value": v} for k, v in tags.items()]}

    def put_bucket_tagging(self, Bucket, Tagging):
        self.puts.append((Bucket, Tagging["TagSet"]))


class FakeSQS:
    def __init__(self, q):
        self.q, self.tagged = q, []

    def list_queues(self, **kw):
        return {"QueueUrls": [f"https://sqs/x/{n}" for n in self.q]}

    def list_queue_tags(self, QueueUrl):
        return {"Tags": self.q[QueueUrl.rsplit("/", 1)[-1]]} if self.q[QueueUrl.rsplit("/", 1)[-1]] else {}

    def tag_queue(self, QueueUrl, Tags):
        self.tagged.append((QueueUrl.rsplit("/", 1)[-1], Tags))


def go(clients, apply=False, check=False, report=False, steps=T.STEPS, acct=ACCT, spec=SPEC):
    lines = []
    rc = T.run(clients, lambda: acct, spec, apply, steps, check, report, out=lines.append)
    return rc, "\n".join(lines)


class Decisions(unittest.TestCase):
    def test_wrong_account_refused_and_nothing_written(self):
        d = FakeDDB({"relayshield_users": {}})
        rc, out = go({"dynamodb": d}, apply=True, steps=("dynamodb",), acct="620534471984")
        self.assertEqual((rc, d.tagged), (2, []))
        self.assertIn("Refusing to run", out)

    def test_dry_run_writes_nothing_and_says_so(self):
        d = FakeDDB({"relayshield_users": {}})
        rc, out = go({"dynamodb": d}, steps=("dynamodb",))
        self.assertEqual((rc, d.tagged), (0, []))
        self.assertIn("Dry run only", out)

    def test_apply_tags_an_untagged_known_table_with_the_spec_class(self):
        d = FakeDDB({"relayshield_users": {}})
        go({"dynamodb": d}, apply=True, steps=("dynamodb",))
        self.assertEqual(d.tagged, [("relayshield_users", [{"Key": KEY, "Value": P}])])

    def test_correct_tag_is_left_alone(self):
        d = FakeDDB({"relayshield_users": {KEY: P}})
        rc, out = go({"dynamodb": d}, apply=True, steps=("dynamodb",))
        self.assertEqual((rc, d.tagged), (0, []))

    def test_a_tag_that_disagrees_with_the_spec_is_never_overwritten(self):
        d = FakeDDB({"relayshield_users": {KEY: I}})
        rc, out = go({"dynamodb": d}, apply=True, steps=("dynamodb",))
        self.assertEqual((rc, d.tagged), (1, []))
        self.assertIn("CONFLICT", out)

    def test_an_invalid_tag_value_is_a_conflict_not_ignored(self):
        d = FakeDDB({"relayshield_users": {KEY: "top-secret"}})
        rc, out = go({"dynamodb": d}, apply=True, steps=("dynamodb",))
        self.assertEqual((rc, d.tagged), (1, []))

    def test_payment_data_tag_is_flagged_because_the_policy_says_none_is_held(self):
        d = FakeDDB({"some_new_table": {KEY: "payment-data"}})
        rc, out = go({"dynamodb": d}, steps=("dynamodb",))
        self.assertEqual(rc, 1)
        self.assertIn("holds no such data", out)

    def test_unknown_store_is_unclassified_and_never_guessed(self):
        d = FakeDDB({"brand_new_table": {}})
        rc, out = go({"dynamodb": d}, apply=True, steps=("dynamodb",))
        self.assertEqual((rc, d.tagged), (1, []))
        self.assertIn("UNCLASSIFIED", out)

    def test_valid_tag_with_no_rule_is_accepted_so_tag_driven_classification_works(self):
        d = FakeDDB({"brand_new_table": {KEY: S}})
        rc, _ = go({"dynamodb": d}, steps=("dynamodb",))
        self.assertEqual(rc, 0)

    def test_check_fails_on_an_untagged_known_table_and_passes_when_clean(self):
        self.assertEqual(go({"dynamodb": FakeDDB({"relayshield_users": {}})}, check=True, steps=("dynamodb",))[0], 1)
        self.assertEqual(go({"dynamodb": FakeDDB({"relayshield_users": {KEY: P}})}, check=True, steps=("dynamodb",))[0], 0)

    def test_apply_and_check_together_refused(self):
        self.assertEqual(go({"dynamodb": FakeDDB({})}, apply=True, check=True, steps=("dynamodb",))[0], 2)

    def test_first_matching_rule_wins_so_exact_names_beat_wildcards(self):
        spec = dict(SPEC, rules=[{"match": "relayshield_intel_x", "class": S}, {"match": "relayshield_intel_*", "class": I}])
        self.assertEqual(T.classify("relayshield_intel_x", "dynamodb", spec)[0], S)
        self.assertEqual(T.classify("relayshield_intel_y", "dynamodb", spec)[0], I)

    def test_s3_apply_MERGES_into_existing_tags_instead_of_replacing_them(self):
        s3 = FakeS3({"relayshield-intel-archive": {"tags": {"owner": "andrew", "env": "prod"}}})
        spec = dict(SPEC, rules=[{"match": "relayshield-intel-archive", "class": I}])
        go({"s3": s3}, apply=True, steps=("s3",), spec=spec)
        (bucket, tagset), = s3.puts
        self.assertEqual({t["Key"]: t["Value"] for t in tagset}, {"owner": "andrew", "env": "prod", KEY: I})

    def test_s3_bucket_with_aws_tags_is_blocked_not_written(self):
        s3 = FakeS3({"b": {"tags": {"aws:cloudformation:stack-name": "x"}}})
        spec = dict(SPEC, rules=[{"match": "b", "class": I}])
        rc, out = go({"s3": s3}, apply=True, steps=("s3",), spec=spec)
        self.assertEqual((rc, s3.puts), (1, []))
        self.assertIn("aws: tags", out)

    def test_s3_bucket_at_the_ten_tag_limit_is_blocked_not_written(self):
        s3 = FakeS3({"b": {"tags": {f"k{i}": "v" for i in range(10)}}})
        spec = dict(SPEC, rules=[{"match": "b", "class": I}])
        rc, out = go({"s3": s3}, apply=True, steps=("s3",), spec=spec)
        self.assertEqual((rc, s3.puts), (1, []))

    def test_s3_other_region_bucket_is_skipped_not_touched(self):
        s3 = FakeS3({"b": {"region": "eu-west-1"}})
        rc, out = go({"s3": s3}, apply=True, steps=("s3",))
        self.assertEqual((rc, s3.puts), (0, []))

    def test_sqs_queue_tagged_with_the_tag_key_and_class(self):
        q = FakeSQS({"relayshield_stripe_events": {}})
        spec = dict(SPEC, rules=[{"match": "relayshield_stripe_events", "class": M}])
        go({"sqs": q}, apply=True, steps=("sqs",), spec=spec)
        self.assertEqual(q.tagged, [("relayshield_stripe_events", {KEY: M})])

    def test_unreadable_resource_is_blocked_and_check_goes_red(self):
        class Deny(FakeDDB):
            def list_tags_of_resource(self, ResourceArn, **kw):
                raise CE("AccessDeniedException")
        rc, out = go({"dynamodb": Deny({"relayshield_users": {}})}, check=True, steps=("dynamodb",))
        self.assertEqual(rc, 1)
        self.assertIn("BLOCKED", out)

    def test_proposed_mapping_notice_shows_until_owner_reviews(self):
        _, out = go({"dynamodb": FakeDDB({})}, steps=("dynamodb",), spec=dict(SPEC, owner_reviewed=False))
        self.assertIn("PROPOSAL", out)
        _, out2 = go({"dynamodb": FakeDDB({})}, steps=("dynamodb",), spec=dict(SPEC, owner_reviewed=True))
        self.assertNotIn("PROPOSAL", out2)

    def test_report_lists_classified_resources(self):
        _, out = go({"dynamodb": FakeDDB({"relayshield_users": {KEY: P}})}, report=True, steps=("dynamodb",))
        self.assertIn("relayshield_users", out)

    def test_class_totals_are_printed(self):
        _, out = go({"dynamodb": FakeDDB({"relayshield_users": {KEY: P}, "relayshield_api_keys": {KEY: S}})}, steps=("dynamodb",))
        self.assertIn(f"{P} 1", out)
        self.assertIn(f"{S} 1", out)


class ShippedSpec(unittest.TestCase):
    def test_every_rule_names_a_class_that_exists(self):
        for r in SPEC["rules"]:
            self.assertIn(r["class"], SPEC["classes"], r)

    def test_exactly_the_five_policy_classes_minus_the_one_not_held(self):
        self.assertEqual(set(SPEC["classes"]), {P, M, S, I})
        self.assertEqual(SPEC["not_held"], ["payment-data"])

    def test_no_wildcard_rule_shadows_a_later_exact_rule_with_a_different_class(self):
        rules = SPEC["rules"]
        for i, wild in enumerate(rules):
            if "*" not in wild["match"]:
                continue
            for later in rules[i + 1:]:
                if "*" in later["match"]:
                    continue
                if T.classify(later["match"], "any", {"rules": [wild]})[0] and wild["class"] != later["class"]:
                    self.fail(f"{wild['match']} -> {wild['class']} shadows {later['match']} -> {later['class']}")

    def test_subscriber_personal_data_tables_are_never_public_or_internal(self):
        for n in ("relayshield_users", "relayshield_monitored_emails", "relayshield_push_tokens"):
            self.assertEqual(T.classify(n, "dynamodb", SPEC)[0], P)

    def test_secrets_tables_are_classed_as_secrets(self):
        for n in ("relayshield_api_keys", "relayshield_bot_tokens", "relayshield_licenses"):
            self.assertEqual(T.classify(n, "dynamodb", SPEC)[0], S)

    def test_the_spec_account_is_the_relayshield_account_never_the_audit_account(self):
        self.assertEqual(ACCT, "239677749008")


try:
    import boto3
    from botocore.stub import Stubber
except ImportError:  # pragma: no cover
    boto3 = None


@unittest.skipIf(boto3 is None, "boto3 not installed: the Stubber shape checks did not run")
class RealServiceModels(unittest.TestCase):
    def client(self, name):
        c = boto3.client(name, region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="y")
        return c, Stubber(c)

    def err(self, st, op, c, **p):
        st.add_client_error(op, service_error_code=c, service_message="m", **({"expected_params": p} if p else {}))

    def test_dynamodb_requests_responses_and_tag_write(self):
        d, st = self.client("dynamodb")
        arn = f"arn:aws:dynamodb:us-east-1:{ACCT}:table/relayshield_users"
        st.add_response("list_tables", {"TableNames": ["relayshield_users"]})
        st.add_response("describe_table", {"Table": {"TableName": "relayshield_users", "TableArn": arn}}, {"TableName": "relayshield_users"})
        st.add_response("list_tags_of_resource", {"Tags": []}, {"ResourceArn": arn})
        st.add_response("tag_resource", {}, {"ResourceArn": arn, "Tags": [{"Key": KEY, "Value": P}]})
        with st:
            rows = T.plan_dynamodb({"dynamodb": d}, SPEC)
            self.assertEqual([r[1] for r in rows], ["todo"])
            self.assertEqual(len(list(T.apply_dynamodb({"dynamodb": d}, rows, SPEC))), 1)
            st.assert_no_pending_responses()

    def test_dynamodb_tag_list_pagination_token_is_a_real_parameter(self):
        d, st = self.client("dynamodb")
        arn = f"arn:aws:dynamodb:us-east-1:{ACCT}:table/t"
        st.add_response("list_tags_of_resource", {"Tags": [{"Key": "a", "Value": "1"}], "NextToken": "n1"}, {"ResourceArn": arn})
        st.add_response("list_tags_of_resource", {"Tags": [{"Key": KEY, "Value": I}]}, {"ResourceArn": arn, "NextToken": "n1"})
        with st:
            self.assertEqual(T.ddb_tags(d, arn), {"a": "1", KEY: I})

    def test_s3_untagged_bucket_error_code_is_the_real_one_and_put_merges_validly(self):
        s3, st = self.client("s3")
        spec = dict(SPEC, rules=[{"match": "b", "class": I}])
        st.add_response("list_buckets", {"Buckets": [{"Name": "b"}], "Owner": {}})
        st.add_response("get_bucket_location", {}, {"Bucket": "b"})
        st.add_response("get_bucket_tagging", {"TagSet": [{"Key": "owner", "Value": "andrew"}]}, {"Bucket": "b"})
        st.add_response("put_bucket_tagging", {}, {"Bucket": "b", "Tagging": {"TagSet": [{"Key": "owner", "Value": "andrew"}, {"Key": KEY, "Value": I}]}})
        with st:
            rows = T.plan_s3({"s3": s3}, spec)
            self.assertEqual([r[1] for r in rows], ["todo"])
            self.assertEqual(len(list(T.apply_s3({"s3": s3}, rows, spec))), 1)
            st.assert_no_pending_responses()

    def test_s3_no_tag_set_error_means_empty_not_blocked(self):
        s3, st = self.client("s3")
        self.err(st, "get_bucket_tagging", "NoSuchTagSet", Bucket="b")
        with st:
            self.assertEqual(T.s3_tags(s3, "b"), {})

    def test_sqs_requests_and_responses(self):
        q, st = self.client("sqs")
        url = f"https://sqs.us-east-1.amazonaws.com/{ACCT}/relayshield_stripe_events"
        spec = dict(SPEC, rules=[{"match": "relayshield_stripe_events", "class": M}])
        st.add_response("list_queues", {"QueueUrls": [url]})
        st.add_response("list_queue_tags", {}, {"QueueUrl": url})
        st.add_response("tag_queue", {}, {"QueueUrl": url, "Tags": {KEY: M}})
        with st:
            rows = T.plan_sqs({"sqs": q}, spec)
            self.assertEqual([r[1] for r in rows], ["todo"])
            self.assertEqual(len(list(T.apply_sqs({"sqs": q}, rows, spec))), 1)
            st.assert_no_pending_responses()


if __name__ == "__main__":
    unittest.main()
