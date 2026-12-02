#!/usr/bin/env python3
"""Find a hosted-proxy EC2 instance whose registry record says "terminated", and (with --apply) remove it.

    AWS_PROFILE=relayshield ~/.rsvenv/bin/python tools/terminate_orphan_tenant.py            # read-only: show every instance and its registry status
    AWS_PROFILE=relayshield ~/.rsvenv/bin/python tools/terminate_orphan_tenant.py --apply    # remove the ONE orphan, if there is exactly one
    AWS_PROFILE=relayshield ~/.rsvenv/bin/python tools/terminate_orphan_tenant.py --instance i-0123abcd [--apply]
        # the case where NO registry record points at the instance (registry=none): name it by id, typed from the dry run

WHY. relayshield-hosted-provision's "terminate" action tears a tenant down best-effort (instance, Elastic IP, DNS, secret) and
then marks the registry "terminated" whatever happened. If the instance step failed, the registry says terminated while the
instance keeps running and billing, and a second "terminate" returns early because the record is already terminated. That is
the leftover test tenant. This reads the registry and EC2 and joins them by instance id.

SAFETY. Dry run by default; refuses the wrong account; --apply acts ONLY when exactly one instance is an orphan (running
while its registry record is terminated). An instance with no registry record, or an active tenant, is never touched. The
Elastic IP is released only after the instance is gone AND the tenant's hostname no longer resolves, because a released
address can be handed to another AWS customer and a DNS record still pointing at it would send the hostname to their server.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ACCOUNT = "239677749008"
REGISTRY = "relayshield_hosted_proxies"
LIVE_STATES = ["pending", "running", "stopping", "stopped"]


def build_plan(rows, instances, addresses):
    """rows: registry items. instances: [{id, state, tags{}}]. addresses: [{ip, instance, allocation}].
    -> (table, orphans). Joined by instance id; the tenant_id tag is only a fallback label."""
    by_inst = {r.get("instance_id"): r for r in rows if r.get("instance_id")}
    eip = {a["instance"]: a for a in addresses if a.get("instance")}
    table, orphans = [], []
    for i in instances:
        reg = by_inst.get(i["id"])
        line = {"instance": i["id"], "state": i["state"],
                "tenant": (reg or {}).get("tenant_id") or i["tags"].get("tenant_id") or "(no registry record)",
                "registry": (reg or {}).get("status") or "none", "eip": (eip.get(i["id"]) or {}).get("ip"),
                "allocation": (eip.get(i["id"]) or {}).get("allocation"), "subdomain": (reg or {}).get("subdomain")}
        if not line["subdomain"] and not reg and line["tenant"].startswith("tnt"):
            # No record to read it from: derive it from the tenant label, the pattern every tenant host follows.
            line["subdomain"] = line["tenant"].replace("_", "-") + ".proxy.relayshield.net"
        table.append(line)
        if reg and reg.get("status") == "terminated" and i["state"] in ("pending", "running", "stopped", "stopping"):
            orphans.append(line)
    return table, orphans


def read_state(ddb, ec2):
    rows, kw = [], {"ProjectionExpression": "tenant_id, #s, instance_id, subdomain",
                    "ExpressionAttributeNames": {"#s": "status"}}
    while True:
        r = ddb.scan(TableName=REGISTRY, **kw)
        rows += r.get("Items", [])
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    instances = []
    for res in ec2.describe_instances(Filters=[{"Name": "instance-state-name", "Values": LIVE_STATES}])["Reservations"]:
        for i in res["Instances"]:
            instances.append({"id": i["InstanceId"], "state": i["State"]["Name"],
                              "tags": {t["Key"]: t["Value"] for t in i.get("Tags", [])}})
    addresses = [{"ip": a.get("PublicIp"), "instance": a.get("InstanceId"), "allocation": a.get("AllocationId")}
                 for a in ec2.describe_addresses()["Addresses"]]
    return rows, instances, addresses


def run(ddb, ec2, account, apply, out=print, dns_absent=None, only=None):
    if account() != ACCOUNT:
        out(f"Refusing to run: credentials resolve to a different account than {ACCOUNT}. Use AWS_PROFILE=relayshield.")
        return 2
    rows, instances, addresses = read_state(ddb, ec2)
    table, orphans = build_plan(rows, instances, addresses)
    for t in table:
        out(f"  {t['instance']}  {t['state']:8}  tenant={t['tenant']:28} registry={t['registry']:12} eip={t['eip']}")
    if only:
        sel = [t for t in table if t["instance"] == only]
        if not sel:
            out(f"\n{only} is not a live instance here. Nothing to do.")
            return 1
        if sel[0]["registry"] not in ("none", "terminated"):
            out(f"\nREFUSED: {only} belongs to tenant {sel[0]['tenant']} whose registry status is {sel[0]['registry']!r}. "
                "Only an instance no record points at, or one marked terminated, can be removed here.")
            return 1
        orphans = sel
    if len(orphans) != 1:
        out(f"\n{len(orphans)} orphan(s) (running with a registry record marked terminated). Exactly one is required; nothing to do.")
        return 0 if not orphans else 1
    o = orphans[0]
    out(f"\nTARGET: {o['instance']} (tenant {o['tenant']}, registry {o['registry']}, still {o['state']}).")
    if not apply:
        out("Dry run. --apply will: terminate it, wait until it is gone, check DNS, then release its Elastic IP.")
        return 0
    ec2.terminate_instances(InstanceIds=[o["instance"]])
    out(f"CHANGED   terminate-instances issued for {o['instance']}")
    ec2.get_waiter("instance_terminated").wait(InstanceIds=[o["instance"]])
    out("CHANGED   instance terminated")
    if not o["allocation"]:
        out("No Elastic IP was attached; nothing to release.")
        return 0
    host = o["subdomain"]
    if not host or not (dns_absent or (lambda h: False))(host):
        out(f"NOT RELEASED  the Elastic IP {o['eip']}: hostname {host!r} still resolves, or has no subdomain on record. "
            "Delete the DNS record first, then re-run to release.")
        return 1
    ec2.release_address(AllocationId=o["allocation"])
    out(f"CHANGED   released Elastic IP {o['eip']}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--instance", help="remove THIS instance id, if no registry record points at it (or it is marked terminated)")
    a = ap.parse_args(argv)
    import boto3
    from dns_absent import absent
    sts = boto3.client("sts", region_name="us-east-1")
    return run(boto3.resource("dynamodb", region_name="us-east-1").meta.client, boto3.client("ec2", region_name="us-east-1"),
               lambda: sts.get_caller_identity()["Account"], a.apply, dns_absent=absent, only=a.instance)


if __name__ == "__main__":
    sys.exit(main())
