import sys, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import terminate_orphan_tenant as t

INST = [{"id": f"i-{n}", "state": "running", "tags": {}} for n in "abcd"]
ADDR = [{"ip": f"1.1.1.{n}", "instance": f"i-{c}", "allocation": f"eipalloc-{c}"} for n, c in enumerate("abcd")]
def rows(statuses):
    return [{"tenant_id": f"tnt_{c}", "status": s, "instance_id": f"i-{c}", "subdomain": f"{c}.proxy.example.net"}
            for c, s in zip("abcd", statuses)]


class Plan(unittest.TestCase):
    def test_one_orphan_found_by_instance_id(self):
        table, orphans = t.build_plan(rows(["active", "terminated", "active", "active"]), INST, ADDR)
        self.assertEqual([o["tenant"] for o in orphans], ["tnt_b"])
        self.assertEqual(orphans[0]["allocation"], "eipalloc-b")

    def test_instance_without_registry_record_is_never_an_orphan(self):
        table, orphans = t.build_plan(rows(["active"] * 3), INST, ADDR)
        self.assertEqual(orphans, [])
        self.assertEqual(table[3]["registry"], "none")


class Run(unittest.TestCase):
    def _clients(self, statuses):
        ddb, ec2 = mock.MagicMock(), mock.MagicMock()
        ddb.scan.return_value = {"Items": rows(statuses)}
        ec2.describe_instances.return_value = {"Reservations": [{"Instances": [
            {"InstanceId": i["id"], "State": {"Name": i["state"]}} for i in INST]}]}
        ec2.describe_addresses.return_value = {"Addresses": [
            {"PublicIp": a["ip"], "InstanceId": a["instance"], "AllocationId": a["allocation"]} for a in ADDR]}
        return ddb, ec2

    def test_wrong_account_refused(self):
        ddb, ec2 = self._clients(["active"] * 4)
        self.assertEqual(t.run(ddb, ec2, lambda: "111", True, out=lambda *_: None), 2)
        ec2.terminate_instances.assert_not_called()

    def test_dry_run_changes_nothing(self):
        ddb, ec2 = self._clients(["active", "terminated", "active", "active"])
        self.assertEqual(t.run(ddb, ec2, lambda: t.ACCOUNT, False, out=lambda *_: None), 0)
        ec2.terminate_instances.assert_not_called(); ec2.release_address.assert_not_called()

    def test_two_orphans_refuses_to_act(self):
        ddb, ec2 = self._clients(["terminated", "terminated", "active", "active"])
        self.assertEqual(t.run(ddb, ec2, lambda: t.ACCOUNT, True, out=lambda *_: None), 1)
        ec2.terminate_instances.assert_not_called()

    def test_apply_terminates_then_releases_when_dns_is_absent(self):
        ddb, ec2 = self._clients(["active", "terminated", "active", "active"])
        self.assertEqual(t.run(ddb, ec2, lambda: t.ACCOUNT, True, out=lambda *_: None, dns_absent=lambda h: True), 0)
        ec2.terminate_instances.assert_called_once_with(InstanceIds=["i-b"])
        ec2.release_address.assert_called_once_with(AllocationId="eipalloc-b")

    def test_apply_keeps_the_ip_while_dns_still_resolves(self):
        ddb, ec2 = self._clients(["active", "terminated", "active", "active"])
        self.assertEqual(t.run(ddb, ec2, lambda: t.ACCOUNT, True, out=lambda *_: None, dns_absent=lambda h: False), 1)
        ec2.terminate_instances.assert_called_once()
        ec2.release_address.assert_not_called()


class Named(unittest.TestCase):
    def _clients(self, statuses, drop_record=None):
        ddb, ec2 = mock.MagicMock(), mock.MagicMock()
        rs = [r for r in rows(statuses) if r["tenant_id"] != drop_record]
        ddb.scan.return_value = {"Items": rs}
        ec2.describe_instances.return_value = {"Reservations": [{"Instances": [
            {"InstanceId": i["id"], "State": {"Name": i["state"]},
             "Tags": [{"Key": "tenant_id", "Value": "tnt_" + i["id"][-1]}]} for i in INST]}]}
        ec2.describe_addresses.return_value = {"Addresses": [
            {"PublicIp": a["ip"], "InstanceId": a["instance"], "AllocationId": a["allocation"]} for a in ADDR]}
        return ddb, ec2

    def test_named_untracked_instance_is_removed_and_ip_kept_while_dns_resolves(self):
        ddb, ec2 = self._clients(["active"] * 4, drop_record="tnt_b")
        rc = t.run(ddb, ec2, lambda: t.ACCOUNT, True, out=lambda *_: None, dns_absent=lambda h: False, only="i-b")
        self.assertEqual(rc, 1)
        ec2.terminate_instances.assert_called_once_with(InstanceIds=["i-b"])
        ec2.release_address.assert_not_called()

    def test_named_untracked_instance_derives_hostname_from_tenant_tag(self):
        ddb, ec2 = self._clients(["active"] * 4, drop_record="tnt_b")
        seen = []
        t.run(ddb, ec2, lambda: t.ACCOUNT, True, out=lambda *_: None, dns_absent=lambda h: seen.append(h) or True, only="i-b")
        self.assertEqual(seen, ["tnt-b.proxy.relayshield.net"])
        ec2.release_address.assert_called_once_with(AllocationId="eipalloc-b")

    def test_named_instance_with_an_active_or_provisioning_record_is_refused(self):
        for status in ("active", "provisioning"):
            ddb, ec2 = self._clients([status] * 4)
            rc = t.run(ddb, ec2, lambda: t.ACCOUNT, True, out=lambda *_: None, only="i-b")
            self.assertEqual(rc, 1)
            ec2.terminate_instances.assert_not_called()

    def test_unknown_instance_id_is_refused(self):
        ddb, ec2 = self._clients(["active"] * 4)
        self.assertEqual(t.run(ddb, ec2, lambda: t.ACCOUNT, True, out=lambda *_: None, only="i-zzz"), 1)
        ec2.terminate_instances.assert_not_called()


if __name__ == "__main__":
    unittest.main()
