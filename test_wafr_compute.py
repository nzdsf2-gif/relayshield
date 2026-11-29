"""tools/wafr_compute.py: SEC 6, compute protection (EC2 tenant fleet + Lambda runtimes).

Two layers, because a fake written by the same hand as the code proves nothing about the library:
  * Fake clients test the DECISIONS (IMDSv2 is applied only to named instances and never fleet-wide, patches are never
    installed, a world-open SSH rule is a gap, an unmanaged instance is a gap, an unlisted image is a gap, a failed read
    is BLOCKED and never reads as clean, dry run writes nothing, check fails on a gap, wrong account refused).
  * botocore's Stubber over the REAL ec2 / ssm / lambda / ecs / eks models tests the SHAPES: every request the tool makes
    is validated against the model and every response it parses is a legal one.
    Skipped (and said so) where boto3 is not installed; CI installs it from tests_requirements.txt."""
import datetime
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import wafr_compute as T  # noqa: E402

SPEC = json.load(open(ROOT / "tools" / "wafr_compute_spec.json"))
ACCT = SPEC["account"]
AMI = SPEC["approved_amis"][0]
NOW = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
FRESH = "2026-06-01T00:00:00.000Z"
OLD = "2024-01-01T00:00:00.000Z"


class CE(Exception):
    def __init__(self, c):
        self.response = {"Error": {"Code": c}}


def inst(iid="i-1", ami=AMI, tokens="required", profile=True, sg="sg-1", key="kp", project="relayshield", tenant="t1"):
    d = {"InstanceId": iid, "ImageId": ami, "MetadataOptions": {"HttpTokens": tokens, "HttpEndpoint": "enabled"},
         "SecurityGroups": [{"GroupId": sg}], "Tags": [{"Key": "tenant_id", "Value": tenant}]}
    if project:
        d["Tags"].append({"Key": "Project", "Value": project})
    if profile:
        d["IamInstanceProfile"] = {"Arn": "arn:aws:iam::1:instance-profile/p"}
    if key:
        d["KeyName"] = key
    return d


class FakeEC2:
    def __init__(self, instances, sgs=None, images=None):
        self.i, self.sgs, self.images, self.mods = instances, sgs or {"sg-1": []}, images or {AMI: {"ImageId": AMI, "CreationDate": FRESH}}, []

    def describe_instances(self, **kw):
        return {"Reservations": [{"Instances": [i]} for i in self.i]} if self.i else {"Reservations": []}

    def describe_security_groups(self, GroupIds):
        v = self.sgs[GroupIds[0]]
        if isinstance(v, str):
            raise CE(v)
        return {"SecurityGroups": [{"GroupId": GroupIds[0], "IpPermissions": v}]}

    def describe_images(self, ImageIds):
        v = self.images.get(ImageIds[0])
        if isinstance(v, str):
            raise CE(v)
        return {"Images": [v] if v else []}

    def modify_instance_metadata_options(self, InstanceId, HttpTokens, HttpEndpoint):
        self.mods.append((InstanceId, HttpTokens, HttpEndpoint))


class FakeSSM:
    def __init__(self, online=("i-1",), assoc=(1,), states=None, deny=None):
        self.online, self.assoc, self.states, self.deny, self.created = list(online), list(assoc), states or {}, deny, []

    def describe_instance_information(self, **kw):
        if self.deny == "info":
            raise CE("AccessDeniedException")
        return {"InstanceInformationList": [{"InstanceId": i, "PingStatus": "Online"} for i in self.online]}

    def list_associations(self, **kw):
        return {"Associations": [{"Name": "AWS-RunPatchBaseline"} for _ in self.assoc]}

    def describe_instance_patch_states(self, InstanceIds):
        return {"InstancePatchStates": [self.states[i] for i in InstanceIds if i in self.states]}

    def create_association(self, **kw):
        self.created.append(kw)


class FakeLambda:
    def __init__(self, fns):
        self.f = fns

    def list_functions(self, **kw):
        return {"Functions": self.f}


class FakeList:
    def __init__(self, key, items):
        self.key, self.items = key, items

    def list_clusters(self, **kw):
        return {self.key: self.items}


class Health:
    """Fake health fetcher: status per URL (default 200), and a log of every URL asked, in order."""
    def __init__(self, status=None, default=200):
        self.status, self.default, self.asked = status or {}, default, []

    def __call__(self, url):
        self.asked.append(url)
        return self.status.get(url, self.default)


def go(clients, apply=False, check=False, steps=T.STEPS, acct=ACCT, only=(), spec=SPEC, health=None, gate=True):
    lines = []
    rc = T.run(clients, lambda: acct, spec, apply, steps, check, only, NOW, out=lines.append,
               health=health or Health(), gate=gate)
    return rc, "\n".join(lines)


def clients(ec2=None, ssm=None, lam=None, ecs=None, eks=None):
    return {"ec2": ec2 or FakeEC2([inst()]), "ssm": ssm or FakeSSM(), "lambda": lam or FakeLambda([]),
            "ecs": ecs or FakeList("clusterArns", []), "eks": eks or FakeList("clusters", [])}


class Ec2Decisions(unittest.TestCase):
    def test_wrong_account_refused_and_nothing_written(self):
        e = FakeEC2([inst(tokens="optional")])
        rc, out = go(clients(ec2=e), apply=True, steps=("ec2",), acct="620534471984", only=("i-1",))
        self.assertEqual((rc, e.mods), (2, []))

    def test_clean_instance_is_ok(self):
        rc, out = go(clients(), steps=("ec2",))
        self.assertEqual(rc, 0)

    def test_no_instances_is_ok_and_says_so(self):
        rc, out = go(clients(ec2=FakeEC2([])), steps=("ec2",))
        self.assertEqual(rc, 0)

    def test_imds_v1_allowed_is_a_todo_and_dry_run_writes_nothing(self):
        e = FakeEC2([inst(tokens="optional")])
        rc, out = go(clients(ec2=e), steps=("ec2",))
        self.assertEqual((rc, e.mods), (0, []))
        self.assertIn("IMDSv2 not required", out)

    def test_apply_imds_refused_fleet_wide_without_a_named_instance(self):
        e = FakeEC2([inst(tokens="optional")])
        rc, out = go(clients(ec2=e), apply=True, steps=("ec2",))
        self.assertEqual((rc, e.mods), (2, []))
        self.assertIn("--instance", out)

    def test_apply_imds_only_on_the_named_instance(self):
        e = FakeEC2([inst("i-1", tokens="optional"), inst("i-2", tokens="optional")])
        go(clients(ec2=e, ssm=FakeSSM(online=("i-1", "i-2"))), apply=True, steps=("ec2",), only=("i-2",))
        self.assertEqual(e.mods, [("i-2", "required", "enabled")])

    def test_apply_all_steps_without_instance_skips_ec2_but_still_runs_patching(self):
        e, s = FakeEC2([inst(tokens="optional")]), FakeSSM(assoc=())
        rc, out = go(clients(ec2=e, ssm=s), apply=True)
        self.assertEqual(e.mods, [])
        self.assertEqual(len(s.created), 1)

    def test_world_open_ssh_is_a_gap(self):
        e = FakeEC2([inst()], sgs={"sg-1": [{"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}]})
        rc, out = go(clients(ec2=e), steps=("ec2",))
        self.assertEqual(rc, 1)
        self.assertIn("opens SSH", out)

    def test_ssh_from_a_single_address_is_not_world_open(self):
        e = FakeEC2([inst()], sgs={"sg-1": [{"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "IpRanges": [{"CidrIp": "203.0.113.5/32"}]}]})
        self.assertEqual(go(clients(ec2=e), steps=("ec2",))[0], 0)

    def test_all_traffic_rule_open_to_the_world_counts_as_ssh_open(self):
        self.assertTrue(T.world_open_ssh([{"IpProtocol": "-1", "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}]))

    def test_ipv6_world_open_range_counts(self):
        self.assertTrue(T.world_open_ssh([{"IpProtocol": "tcp", "FromPort": 20, "ToPort": 30, "Ipv6Ranges": [{"CidrIpv6": "::/0"}]}]))

    def test_https_open_to_the_world_is_not_an_ssh_gap(self):
        self.assertFalse(T.world_open_ssh([{"IpProtocol": "tcp", "FromPort": 443, "ToPort": 443, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}]))

    def test_instance_not_managed_by_ssm_is_a_gap(self):
        rc, out = go(clients(ssm=FakeSSM(online=())), steps=("ec2",))
        self.assertEqual(rc, 1)
        self.assertIn("not Online in Systems Manager", out)

    def test_unlisted_image_is_a_gap(self):
        e = FakeEC2([inst(ami="ami-other")], images={"ami-other": {"ImageId": "ami-other", "CreationDate": FRESH}})
        rc, out = go(clients(ec2=e), steps=("ec2",))
        self.assertEqual(rc, 1)
        self.assertIn("not in approved_amis", out)

    def test_old_image_is_a_gap(self):
        e = FakeEC2([inst()], images={AMI: {"ImageId": AMI, "CreationDate": OLD}})
        rc, out = go(clients(ec2=e), steps=("ec2",))
        self.assertEqual(rc, 1)
        self.assertIn("days old", out)

    def test_image_that_cannot_be_described_is_a_gap_not_clean(self):
        e = FakeEC2([inst()], images={AMI: "InvalidAMIID.NotFound"})
        self.assertEqual(go(clients(ec2=e), steps=("ec2",))[0], 1)

    def test_missing_instance_profile_and_project_tag_are_gaps(self):
        e = FakeEC2([inst(profile=False, project=None)])
        rc, out = go(clients(ec2=e), steps=("ec2",))
        self.assertEqual(rc, 1)
        self.assertIn("no instance profile", out)
        self.assertIn("Project=relayshield", out)

    def test_key_pair_is_a_note_not_a_gap(self):
        rc, out = go(clients(), steps=("ec2",))
        self.assertEqual(rc, 0)

    def test_unreadable_ssm_inventory_is_blocked_never_clean(self):
        rc, out = go(clients(ssm=FakeSSM(deny="info")), steps=("ec2",))
        self.assertEqual(rc, 1)
        self.assertIn("BLOCKED", out)

    def test_unreadable_security_group_is_a_gap(self):
        e = FakeEC2([inst()], sgs={"sg-1": "UnauthorizedOperation"})
        self.assertEqual(go(clients(ec2=e), steps=("ec2",))[0], 1)

    def test_apply_and_check_together_refused(self):
        self.assertEqual(go(clients(), apply=True, check=True, only=("i-1",))[0], 2)


class HealthGate(unittest.TestCase):
    URL = "https://t1.proxy.relayshield.net/_rs/health"

    def test_a_tenant_that_is_not_answering_200_is_refused_and_nothing_is_changed(self):
        e = FakeEC2([inst(tokens="optional")])
        h = Health({self.URL: 502})
        rc, out = go(clients(ec2=e), apply=True, steps=("ec2",), only=("i-1",), health=h)
        self.assertEqual((rc, e.mods), (1, []))
        self.assertIn("REFUSED", out)
        self.assertIn("answered 502", out)
        self.assertNotIn("CHANGED", out)

    def test_a_healthy_tenant_is_changed_and_health_is_fetched_again_afterwards(self):
        e = FakeEC2([inst(tokens="optional")])
        h = Health()
        rc, out = go(clients(ec2=e), apply=True, steps=("ec2",), only=("i-1",), health=h)
        self.assertEqual(e.mods, [("i-1", "required", "enabled")])
        self.assertEqual(h.asked, [self.URL, self.URL])
        self.assertIn("health after: 200", out)

    def test_health_is_checked_BEFORE_the_change_not_only_after(self):
        order = []
        e = FakeEC2([inst(tokens="optional")])
        orig = e.modify_instance_metadata_options
        e.modify_instance_metadata_options = lambda **kw: (order.append("modify"), orig(**kw))
        go(clients(ec2=e), apply=True, steps=("ec2",), only=("i-1",), health=lambda u: (order.append("health"), 200)[1])
        self.assertEqual(order, ["health", "modify", "health"])

    def test_an_instance_with_no_tenant_tag_is_refused_because_health_cannot_be_checked(self):
        e = FakeEC2([inst(tokens="optional", tenant="")])
        e.i[0]["Tags"] = [t for t in e.i[0]["Tags"] if t["Key"] != "tenant_id"]
        rc, out = go(clients(ec2=e), apply=True, steps=("ec2",), only=("i-1",))
        self.assertEqual((rc, e.mods), (1, []))
        self.assertIn("no tenant_id tag", out)

    def test_no_health_gate_flag_changes_an_unhealthy_tenant(self):
        e = FakeEC2([inst(tokens="optional")])
        h = Health({self.URL: 502})
        go(clients(ec2=e), apply=True, steps=("ec2",), only=("i-1",), health=h, gate=False)
        self.assertEqual(e.mods, [("i-1", "required", "enabled")])
        self.assertEqual(h.asked, [])

    def test_tenant_id_underscores_become_hyphens_in_the_health_url(self):
        self.assertEqual(T.health_url(SPEC, "tnt_test_e2e_001"), "https://tnt-test-e2e-001.proxy.relayshield.net/_rs/health")

    def test_fetch_status_never_raises_and_returns_zero_when_nothing_answers(self):
        self.assertEqual(T.fetch_status("http://127.0.0.1:9/_rs/health"), 0)


class PatchingDecisions(unittest.TestCase):
    def test_no_association_is_a_todo_and_apply_creates_a_SCAN_ONLY_one(self):
        s = FakeSSM(assoc=(), states={"i-1": {"InstanceId": "i-1", "MissingCount": 0, "FailedCount": 0}})
        rc, _ = go(clients(ssm=s), steps=("patching",))
        self.assertEqual(s.created, [])
        go(clients(ssm=s), apply=True, steps=("patching",))
        (kw,) = s.created
        self.assertEqual(kw["Parameters"], {"Operation": ["Scan"]})
        self.assertEqual(kw["Targets"], [{"Key": "tag:Project", "Values": ["relayshield"]}])
        self.assertNotIn("Install", json.dumps(kw))

    def test_existing_association_is_not_recreated(self):
        s = FakeSSM(assoc=(1,), states={"i-1": {"InstanceId": "i-1", "MissingCount": 0, "FailedCount": 0}})
        go(clients(ssm=s), apply=True, steps=("patching",))
        self.assertEqual(s.created, [])

    def test_missing_patches_are_reported_and_never_installed(self):
        s = FakeSSM(states={"i-1": {"InstanceId": "i-1", "MissingCount": 3, "FailedCount": 0}})
        rc, out = go(clients(ssm=s), apply=True, steps=("patching",))
        self.assertEqual(rc, 1)
        self.assertIn("3 patches missing", out)
        self.assertEqual(s.created, [])

    def test_instance_that_never_scanned_is_a_gap(self):
        rc, out = go(clients(ssm=FakeSSM()), steps=("patching",))
        self.assertEqual(rc, 1)
        self.assertIn("no patch scan has ever reported", out)


class LambdaAndOther(unittest.TestCase):
    def test_supported_runtime_ok_and_unsupported_is_a_gap(self):
        ok = go(clients(lam=FakeLambda([{"FunctionName": "a", "Runtime": "python3.12"}])), steps=("lambda",))
        self.assertEqual(ok[0], 0)
        bad = go(clients(lam=FakeLambda([{"FunctionName": "a", "Runtime": "python3.8"}])), steps=("lambda",))
        self.assertEqual(bad[0], 1)
        self.assertIn("python3.8", bad[1])

    def test_container_image_function_is_skipped_and_said_so(self):
        rc, out = go(clients(lam=FakeLambda([{"FunctionName": "c", "PackageType": "Image"}])), steps=("lambda",))
        self.assertEqual(rc, 0)
        self.assertIn("container image", out)

    def test_runtime_histogram_is_printed(self):
        _, out = go(clients(lam=FakeLambda([{"FunctionName": "a", "Runtime": "python3.12"}, {"FunctionName": "b", "Runtime": "python3.12"}])), steps=("lambda",))
        self.assertIn("python3.12 x2", out)

    def test_any_ecs_or_eks_cluster_is_reported_as_unchecked_compute(self):
        rc, out = go(clients(ecs=FakeList("clusterArns", ["arn:x"])), steps=("other",))
        self.assertEqual(rc, 1)
        self.assertIn("does not check them", out)
        self.assertEqual(go(clients(), steps=("other",))[0], 0)


class ShippedSpec(unittest.TestCase):
    def test_the_provisioners_launch_image_is_approved(self):
        src = (ROOT / "relayshield_hosted_provision.py").read_text()
        import re
        m = re.search(r'^AMI_ID\s*=\s*"(ami-[0-9a-f]+)"', src, re.M)
        self.assertIsNotNone(m)
        self.assertIn(m.group(1), SPEC["approved_amis"], "AMI_ID changed in the provisioner but not in wafr_compute_spec.json")

    def test_every_runtime_the_workflows_deploy_is_in_the_supported_list(self):
        import re
        seen = set()
        for p in (ROOT / ".github" / "workflows").glob("*.yml"):
            seen |= set(re.findall(r"runtime[\"' :=]+(python3\.\d+|nodejs\d+\.x)", p.read_text()))
        for r in seen:
            self.assertIn(r, SPEC["supported_lambda_runtimes"])

    def test_account_is_the_relayshield_account(self):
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

    def test_ec2_full_audit_and_imds_apply_requests_are_valid(self):
        ec2, se = self.client("ec2")
        ssm, ss = self.client("ssm")
        flt = [{"Name": "instance-state-name", "Values": ["pending", "running", "stopping", "stopped", "shutting-down"]}]
        ss.add_response("describe_instance_information", {"InstanceInformationList": [{"InstanceId": "i-1", "PingStatus": "Online"}]})
        se.add_response("describe_instances", {"Reservations": [{"Instances": [{
            "InstanceId": "i-1", "ImageId": AMI, "KeyName": "kp",
            "MetadataOptions": {"HttpTokens": "optional", "HttpEndpoint": "enabled"},
            "SecurityGroups": [{"GroupId": "sg-1", "GroupName": "g"}],
            "IamInstanceProfile": {"Arn": "arn:aws:iam::1:instance-profile/p", "Id": "x"},
            "Tags": [{"Key": "Project", "Value": "relayshield"}]}]}]}, {"Filters": flt})
        se.add_response("describe_images", {"Images": [{"ImageId": AMI, "CreationDate": FRESH}]}, {"ImageIds": [AMI]})
        se.add_response("describe_security_groups", {"SecurityGroups": [{"GroupId": "sg-1", "IpPermissions": [
            {"IpProtocol": "tcp", "FromPort": 443, "ToPort": 443, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}]}]}, {"GroupIds": ["sg-1"]})
        se.add_response("modify_instance_metadata_options", {"InstanceId": "i-1"}, {"InstanceId": "i-1", "HttpTokens": "required", "HttpEndpoint": "enabled"})
        with se, ss:
            c = {"ec2": ec2, "ssm": ssm}
            rows = T.plan_ec2(c, SPEC, NOW)
            self.assertEqual([r[1] for r in rows], ["todo"])
            self.assertEqual(len(list(T.apply_ec2(c, rows, SPEC, {"i-1"}))), 1)
            se.assert_no_pending_responses()
            ss.assert_no_pending_responses()

    def test_ssm_patching_requests_and_scan_only_association_are_valid(self):
        ssm, st = self.client("ssm")
        st.add_response("describe_instance_information", {"InstanceInformationList": [{"InstanceId": "i-1", "PingStatus": "Online"}]})
        st.add_response("list_associations", {"Associations": []}, {"AssociationFilterList": [{"key": "Name", "value": "AWS-RunPatchBaseline"}]})
        st.add_response("describe_instance_patch_states", {"InstancePatchStates": [{
            "InstanceId": "i-1", "PatchGroup": "g", "BaselineId": "pb-0123456789abcdef0", "OperationStartTime": NOW, "OperationEndTime": NOW,
            "Operation": "Scan", "MissingCount": 0, "FailedCount": 0}]}, {"InstanceIds": ["i-1"]})
        st.add_response("create_association", {"AssociationDescription": {}}, {
            "Name": "AWS-RunPatchBaseline", "AssociationName": T.ASSOC_NAME, "Parameters": {"Operation": ["Scan"]},
            "Targets": [{"Key": "tag:Project", "Values": ["relayshield"]}], "ScheduleExpression": "rate(1 day)"})
        with st:
            rows = T.plan_patching({"ssm": ssm}, SPEC, NOW)
            self.assertEqual([r[1] for r in rows], ["todo", "ok"])
            self.assertEqual(len(list(T.apply_patching({"ssm": ssm}, rows, SPEC, set()))), 1)
            st.assert_no_pending_responses()

    def test_lambda_list_functions_marker_is_a_real_parameter(self):
        lam, st = self.client("lambda")
        st.add_response("list_functions", {"Functions": [{"FunctionName": "a", "Runtime": "python3.12"}], "NextMarker": "m"})
        st.add_response("list_functions", {"Functions": [{"FunctionName": "b", "Runtime": "python3.8"}]}, {"Marker": "m"})
        with st:
            rows = T.plan_lambda({"lambda": lam}, SPEC, NOW)
            self.assertEqual([r[1] for r in rows], ["ok", "conflict", "info"])

    def test_ecs_and_eks_list_requests_and_pagination_token(self):
        ecs, se = self.client("ecs")
        eks, sk = self.client("eks")
        se.add_response("list_clusters", {"clusterArns": []})
        sk.add_response("list_clusters", {"clusters": ["c1"], "nextToken": "n"})
        sk.add_response("list_clusters", {"clusters": []}, {"nextToken": "n"})
        with se, sk:
            rows = T.plan_other({"ecs": ecs, "eks": eks}, SPEC, NOW)
            self.assertEqual([r[1] for r in rows], ["ok", "conflict"])


if __name__ == "__main__":
    unittest.main()
