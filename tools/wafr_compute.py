#!/usr/bin/env python3
"""Well-Architected SEC 6 (compute protection): audit the EC2 tenant fleet and the Lambda runtimes. Dry run by default.

    AWS_PROFILE=relayshield python3 tools/wafr_compute.py                         # read-only, all steps
    AWS_PROFILE=relayshield python3 tools/wafr_compute.py --step ec2              # one step
    AWS_PROFILE=relayshield python3 tools/wafr_compute.py --apply --step ec2 --instance i-0abc...   # fix ONE instance (IMDSv2)
    AWS_PROFILE=relayshield python3 tools/wafr_compute.py --apply --step patching        # scan-only patch association
    AWS_PROFILE=relayshield python3 tools/wafr_compute.py --check                 # read-only, exit 1 on ANY gap

RelayShield compute is two things: AWS Lambda functions, and one dedicated EC2 instance per hosted MCP Proxy Firewall
tenant (relayshield_hosted_provision.py). The three SEC 6 practices are asked of both.

Steps:
  ec2       Every non-terminated instance in the region. Checks: launched from an approved image, and that image is not
            older than the spec's limit (provenance and currency, NOT CIS-benchmark conformance); instance metadata
            requires IMDSv2 (HttpTokens=required); the instance is managed by Systems Manager (so access is by SSM, not
            SSH); no attached security group opens SSH (22) to the world; an instance profile is attached; the instance
            carries the Project tag. APPLY sets IMDSv2 on the instances named with --instance, ONE AT A TIME and never
            fleet-wide, because software that still uses IMDSv1 stops getting credentials and a tenant proxy is a paying
            customer. HEALTH GATE: before changing an instance the tool fetches that tenant's health URL
            (spec health_url_template, built from the tenant_id tag) and REFUSES unless it answers 200, then fetches it
            again after the change and prints the result. An instance with no tenant_id tag is refused too, because its
            health cannot be checked. --no-health-gate bypasses the gate for an instance you know is not serving.
            Everything else is reported, never changed.
  patching  Systems Manager patch state per managed instance (missing and failed counts), and whether a State Manager
            association of AWS-RunPatchBaseline exists. APPLY creates ONE scan-only association (Operation=Scan, daily,
            all instances tagged Project=relayshield). It never installs a patch: installing can reboot a customer's
            proxy, which is a decision, so missing patches are reported and left.
  lambda    Every function's runtime against the spec's supported list. Container-image functions are skipped and said so.
  other     ECS and EKS clusters. Any is reported because this tool does not check them; zero is the evidence that the
            only compute is EC2 and Lambda.

WHAT THIS EVIDENCES, AND WHAT IT DOES NOT. "Provision compute from hardened images": image provenance, approval and age,
not benchmark conformance; say so. "Reduce manual management and interactive access": SSM-managed, IMDSv2, no world-open
SSH. A key pair attached to an instance is reported as a note, not a gap, because attaching one does not open a port.
"Automate compute protection": a scheduled check (.github/workflows/compute_check.yml) plus a scan-only patch association;
patch INSTALLATION is not automated here and the Note must not claim it. Amazon Inspector is a paid service and is not used.

Refuses to run unless the credentials resolve to the RelayShield account, because the shell default profile is the
pre-audit account.
"""
import argparse
import datetime
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

SPEC = Path(__file__).resolve().parent / "wafr_compute_spec.json"
STEPS = ("ec2", "patching", "lambda", "other")
ATTENTION = ("conflict", "blocked")
ASSOC_NAME = "relayshield-patch-scan"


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


def tag(inst, key):
    return next((t["Value"] for t in inst.get("Tags", []) if t["Key"] == key), None)


# ------------------------------------------------------------------------ ec2
def world_open_ssh(perms):
    for p in perms:
        proto = p.get("IpProtocol")
        lo, hi = p.get("FromPort"), p.get("ToPort")
        covers_22 = proto == "-1" or (proto == "tcp" and lo is not None and hi is not None and lo <= 22 <= hi)
        if not covers_22:
            continue
        if any(r.get("CidrIp") == "0.0.0.0/0" for r in p.get("IpRanges", [])) or any(
                r.get("CidrIpv6") == "::/0" for r in p.get("Ipv6Ranges", [])):
            return True
    return False


def image_facts(ec2, ami, cache):
    if ami not in cache:
        try:
            imgs = ec2.describe_images(ImageIds=[ami]).get("Images", [])
            cache[ami] = imgs[0] if imgs else None
        except Exception as e:
            cache[ami] = {"error": code(e)}
    return cache[ami]


def plan_ec2(c, spec, now):
    ec2, ssm = c["ec2"], c["ssm"]
    try:
        managed = {i["InstanceId"] for i in paged(ssm.describe_instance_information, "InstanceInformationList", "NextToken",
                                                  "NextToken") if i.get("PingStatus") == "Online"}
    except Exception as e:
        return [("ssm", "blocked", f"cannot read Systems Manager inventory ({code(e)}); every instance would look unmanaged", None)]
    rows, imgs, sgs = [], {}, {}
    flt = [{"Name": "instance-state-name", "Values": ["pending", "running", "stopping", "stopped", "shutting-down"]}]
    try:
        reservations = list(paged(ec2.describe_instances, "Reservations", "NextToken", "NextToken", Filters=flt))
    except Exception as e:
        return [("ec2", "blocked", f"cannot list instances ({code(e)})", None)]
    for res in reservations:
        for inst in res.get("Instances", []):
            iid = inst["InstanceId"]
            label = f"{iid} ({tag(inst, 'tenant_id') or tag(inst, 'Name') or 'no name'})"
            gaps, notes, fix = [], [], False
            if tag(inst, "Project") != "relayshield":
                gaps.append("no Project=relayshield tag, so the patch association would not cover it")
            ami = inst.get("ImageId")
            if ami not in spec["approved_amis"]:
                gaps.append(f"image {ami} is not in approved_amis")
            facts = image_facts(ec2, ami, imgs)
            if facts is None or "error" in (facts or {}):
                gaps.append(f"image {ami} cannot be described ({(facts or {}).get('error', 'not found')}); age unknown")
            else:
                try:
                    created = datetime.datetime.fromisoformat(facts["CreationDate"].replace("Z", "+00:00"))
                    age = (now - created).days
                    if age > spec["max_image_age_days"]:
                        gaps.append(f"image is {age} days old, limit {spec['max_image_age_days']}")
                except Exception:
                    gaps.append("image creation date unreadable")
            md = inst.get("MetadataOptions", {})
            if md.get("HttpEndpoint") == "disabled":
                notes.append("metadata endpoint disabled")
            elif md.get("HttpTokens") != "required":
                gaps.append("IMDSv2 not required (HttpTokens=%s)" % md.get("HttpTokens", "unknown"))
                fix = True
            if iid not in managed:
                gaps.append("not Online in Systems Manager, so access and patching are not by SSM")
            if not inst.get("IamInstanceProfile"):
                gaps.append("no instance profile")
            ids = [g["GroupId"] for g in inst.get("SecurityGroups", [])]
            for gid in ids:
                if gid not in sgs:
                    try:
                        sgs[gid] = ec2.describe_security_groups(GroupIds=[gid])["SecurityGroups"][0].get("IpPermissions", [])
                    except Exception as e:
                        sgs[gid] = code(e)
                if isinstance(sgs[gid], str):
                    gaps.append(f"security group {gid} unreadable ({sgs[gid]})")
                elif world_open_ssh(sgs[gid]):
                    gaps.append(f"security group {gid} opens SSH (22) to the world")
            if inst.get("KeyName"):
                notes.append(f"key pair {inst['KeyName']} attached (not a gap on its own)")
            detail = "; ".join(gaps) if gaps else "approved image, IMDSv2, SSM managed, no world-open SSH"
            if notes:
                detail += "  [" + "; ".join(notes) + "]"
            only_fixable = len(gaps) == 1 and fix
            state = "ok" if not gaps else ("todo" if only_fixable else "conflict")
            rows.append((label, state, detail, {"id": iid, "tenant": tag(inst, "tenant_id")} if fix else None))
    if not reservations:
        rows.append(("instances", "ok", "no EC2 instances in the region", None))
    return rows


def health_url(spec, tenant):
    """The tenant's health URL: the provisioner turns underscores into hyphens for DNS."""
    return spec["health_url_template"].format(subdomain=tenant.replace("_", "-"))


def fetch_status(url):
    """HTTP status of a GET, 0 when nothing answers. Never raises."""
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0


def apply_ec2(c, rows, spec, only, health=fetch_status, gate=False):
    for name, _state, _d, act in rows:
        if not (act and act["id"] in only):
            continue
        url = None
        if gate:
            if not act.get("tenant"):
                yield f"REFUSED {name}: no tenant_id tag, so its health cannot be checked first; not changed (--no-health-gate overrides)"
                continue
            url = health_url(spec, act["tenant"])
            before = health(url)
            if before != 200:
                yield f"REFUSED {name}: {url} answered {before} before the change, not 200; not changed. Find out why first (--no-health-gate overrides)"
                continue
        c["ec2"].modify_instance_metadata_options(InstanceId=act["id"], HttpTokens="required", HttpEndpoint="enabled")
        after = f"; health after: {health(url)}" if url else ""
        yield f"{name}: IMDSv2 required{after}"


# -------------------------------------------------------------------- patching
def plan_patching(c, spec, now):
    ssm = c["ssm"]
    rows = []
    try:
        managed = [i["InstanceId"] for i in paged(ssm.describe_instance_information, "InstanceInformationList", "NextToken",
                                                  "NextToken") if i.get("PingStatus") == "Online"]
        assoc = [a for a in paged(ssm.list_associations, "Associations", "NextToken", "NextToken",
                                  AssociationFilterList=[{"key": "Name", "value": "AWS-RunPatchBaseline"}])]
    except Exception as e:
        return [("patching", "blocked", f"cannot read ({code(e)})", None)]
    if assoc:
        rows.append(("patch association", "ok", f"{len(assoc)} State Manager association(s) of AWS-RunPatchBaseline exist", None))
    else:
        rows.append(("patch association", "todo", f"none; APPLY creates scan-only association {ASSOC_NAME} (daily, Project=relayshield, never installs)", {"create": True}))
    states = {}
    for i in range(0, len(managed), 50):
        try:
            for s in ssm.describe_instance_patch_states(InstanceIds=managed[i:i + 50]).get("InstancePatchStates", []):
                states[s["InstanceId"]] = s
        except Exception as e:
            return rows + [("patch states", "blocked", f"cannot read ({code(e)})", None)]
    for iid in managed:
        s = states.get(iid)
        if not s:
            rows.append((iid, "conflict", "no patch scan has ever reported for this instance (the association above fixes that for future scans)", None))
        elif s.get("FailedCount", 0) or s.get("MissingCount", 0):
            rows.append((iid, "conflict", f"{s.get('MissingCount', 0)} patches missing, {s.get('FailedCount', 0)} failed; installing is a decision (it can reboot a tenant proxy)", None))
        else:
            rows.append((iid, "ok", "scanned, nothing missing", None))
    return rows


def apply_patching(c, rows, spec, only):
    for name, state, _d, act in rows:
        if act and act.get("create") and state == "todo":
            c["ssm"].create_association(
                Name="AWS-RunPatchBaseline", AssociationName=ASSOC_NAME,
                Parameters={"Operation": ["Scan"]},
                Targets=[{"Key": "tag:Project", "Values": ["relayshield"]}],
                ScheduleExpression="rate(1 day)")
            yield f"{name}: created {ASSOC_NAME} (scan only)"


# ----------------------------------------------------------------------- lambda
def plan_lambda(c, spec, now):
    rows, hist = [], {}
    supported = set(spec["supported_lambda_runtimes"])
    try:
        fns = list(paged(c["lambda"].list_functions, "Functions", "Marker", "NextMarker"))
    except Exception as e:
        return [("lambda", "blocked", f"cannot list functions ({code(e)})", None)]
    for f in fns:
        rt = f.get("Runtime")
        if f.get("PackageType") == "Image" or rt is None:
            hist["container image"] = hist.get("container image", 0) + 1
            rows.append((f["FunctionName"], "skipped", "container image function: runtime not checked", None))
            continue
        hist[rt] = hist.get(rt, 0) + 1
        if rt in supported:
            rows.append((f["FunctionName"], "ok", rt, None))
        else:
            rows.append((f["FunctionName"], "conflict", f"runtime {rt} is not in supported_lambda_runtimes (deprecated, or the list needs updating)", None))
    rows.append(("runtimes in use", "info", ", ".join(f"{k} x{v}" for k, v in sorted(hist.items())) or "none", None))
    return rows


# ------------------------------------------------------------------------ other
def plan_other(c, spec, now):
    rows = []
    for label, fn, key in (("ECS clusters", c["ecs"].list_clusters, "clusterArns"), ("EKS clusters", c["eks"].list_clusters, "clusters")):
        try:
            items = list(paged(fn, key, "nextToken", "nextToken"))
        except Exception as e:
            rows.append((label, "blocked", f"cannot list ({code(e)})", None))
            continue
        if items:
            rows.append((label, "conflict", f"{len(items)} found; this tool does not check them", None))
        else:
            rows.append((label, "ok", "none", None))
    return rows


PLAN = {"ec2": plan_ec2, "patching": plan_patching, "lambda": plan_lambda, "other": plan_other}
APPLY = {"ec2": apply_ec2, "patching": apply_patching}


# ------------------------------------------------------------------------- main
def run(clients, account_of, spec, apply, steps, check=False, only=(), now=None, out=print, health=fetch_status, gate=True):
    got = account_of()
    if got != spec["account"]:
        out(f"Refusing to run: credentials resolve to account {got}, not {spec['account']}. Use AWS_PROFILE=relayshield.")
        return 2
    if apply and check:
        out("--apply and --check are opposites; pick one.")
        return 2
    if apply and "ec2" in steps and not only:
        out("Refusing to apply IMDSv2 fleet-wide. Name each instance: --instance i-... (repeatable), one at a time, watching the tenant.")
        if steps == ("ec2",):
            return 2
        steps = tuple(s for s in steps if s != "ec2")
    now = now or datetime.datetime.now(datetime.timezone.utc)
    attention = todo_any = refused = False
    for step in steps:
        out(f"\n== {step}")
        rows = PLAN[step](clients, spec, now)
        extra = {"health": health, "gate": gate} if step == "ec2" else {}
        done = list(APPLY[step](clients, rows, spec, set(only), **extra)) if apply and step in APPLY else []
        for name, state, detail, _a in rows:
            if state != "ok":
                out(f"  {state.upper():<9} {name}  {detail}".rstrip())
        ok = sum(r[1] == "ok" for r in rows)
        todo = sum(r[1] == "todo" for r in rows)
        bad = [r for r in rows if r[1] in ATTENTION]
        attention |= bool(bad)
        todo_any |= bool(todo)
        for d in done:
            out(f"  {d}" if d.startswith("REFUSED") else f"  CHANGED   {d}")
            refused |= d.startswith("REFUSED")
        out(f"  {step}: {ok} fine, {todo} to change, {len(bad)} need attention.")
    if not apply:
        out("\nDry run only." if not check else "\nCheck only.")
    return 1 if attention or refused or (check and todo_any) else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--step", choices=STEPS + ("all",), default="all")
    ap.add_argument("--instance", action="append", default=[], help="instance id to apply IMDSv2 to (repeatable)")
    ap.add_argument("--no-health-gate", action="store_true", help="change an instance even if its tenant health is not 200")
    ap.add_argument("--spec", default=str(SPEC))
    a = ap.parse_args(argv)
    spec = json.load(open(a.spec))
    import boto3
    r = spec["region"]
    clients = {n: boto3.client(n, region_name=r) for n in ("ec2", "ssm", "lambda", "ecs", "eks")}
    sts = boto3.client("sts", region_name=r)
    steps = STEPS if a.step == "all" else (a.step,)
    return run(clients, lambda: sts.get_caller_identity()["Account"], spec, a.apply, steps, a.check, a.instance, gate=not a.no_health_gate)


if __name__ == "__main__":
    sys.exit(main())
