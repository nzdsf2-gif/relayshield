#!/usr/bin/env python3
"""Print a SAFE view of a relayshield-hosted-provision `diagnose` result.

    OUT=$(mktemp)
    AWS_PROFILE=relayshield aws lambda invoke --function-name relayshield-hosted-provision \\
        --cli-binary-format raw-in-base64-out --cli-read-timeout 150 \\
        --payload '{"action":"diagnose","tenant_id":"tnt_test_e2e_001"}' "$OUT" --no-cli-pager
    python3 tools/hosted_diagnose_view.py "$OUT"

The raw result carries the whole registry record, and nobody has confirmed it can never hold a token or a license key.
So this prints an ALLOW-LIST of registry fields and the instance, Systems Manager and console-tail sections, and drops
everything else. A new field in the record is invisible here until someone adds it on purpose.
"""
import json
import sys

REGISTRY_ALLOW = ("tenant_id", "status", "subdomain", "instance_id", "state", "created_at", "updated_at", "error", "last_error")
TAIL = 1500


def view(d):
    if isinstance(d, dict) and "errorMessage" in d:
        return {"lambda_error": d.get("errorMessage"), "type": d.get("errorType")}
    reg = d.get("registry") or {}
    return {
        "registry": {k: reg[k] for k in REGISTRY_ALLOW if k in reg},
        "instance": d.get("instance"),
        "instance_error": d.get("instance_error"),
        "error": d.get("error"),
        "ssm": d.get("ssm"),
        "console_output_tail": (d.get("console_output_tail") or "")[-TAIL:],
    }


def main(argv):
    if len(argv) != 2:
        print("usage: hosted_diagnose_view.py <file with the invoke response>")
        return 2
    print(json.dumps(view(json.load(open(argv[1]))), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
