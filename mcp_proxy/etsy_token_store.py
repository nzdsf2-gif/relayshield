"""Read Etsy token records from DynamoDB relayshield_etsy_tokens.

Stdlib only: the proxy is pure standard library (no boto3 in the
venv), so this signs a DynamoDB GetItem with SigV4 over urllib.
Credentials come from the environment first (AWS_ACCESS_KEY_ID /
AWS_SECRET_ACCESS_KEY / AWS_SESSION_TOKEN), else the EC2 instance
metadata (IMDSv2) for the instance role, which is why the fleet IAM
role needs dynamodb:GetItem on the table.

Any failure returns None. A missing record is a missing tenant link,
never an error, and the Step 4 hook fails open. Nothing here raises
for a caller that uses get_etsy_token_record.

Zero em dashes in this file.
"""

import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request

DEFAULT_TABLE = "relayshield_etsy_tokens"
DEFAULT_REGION = "us-east-1"
DYNAMODB_TARGET = "DynamoDB_20120810.GetItem"
_METADATA_BASE = "http://169.254.169.254/latest"
_METADATA_TIMEOUT = 2.0
_DYNAMODB_TIMEOUT = 5.0

# Module-level credential cache for the instance-role path, so a
# screened call does not pay three metadata round trips every time.
# Env-var credentials never expire and are read fresh each call.
_cached_role_creds = {"expires_at": 0, "creds": None}


def _sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _hmac(key, msg):
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _canonical_request(method, uri, query, headers, payload_hash):
    lines = [method, uri, query]
    names = sorted(headers.keys())
    for name in names:
        lines.append(name + ":" + headers[name].strip())
    lines.append("")
    lines.append(";".join(names))
    lines.append(payload_hash)
    return "\n".join(lines)


def _string_to_sign(amz_date, scope, canonical_request):
    return "\n".join([
        "AWS4-HMAC-SHA256",
        amz_date,
        scope,
        _sha256_hex(canonical_request.encode("utf-8")),
    ])


def _signing_key(secret, date_stamp, region, service):
    key = ("AWS4" + secret).encode("utf-8")
    key = _hmac(key, date_stamp)
    key = _hmac(key, region)
    key = _hmac(key, service)
    key = _hmac(key, "aws4_request")
    return key


def _sign_v4(method, uri, query, headers, payload, access_key, secret_key,
             session_token, region, service, amz_date):
    payload_hash = _sha256_hex(payload)
    date_stamp = amz_date[:8]
    scope = date_stamp + "/" + region + "/" + service + "/aws4_request"
    canonical = _canonical_request(method, uri, query, headers, payload_hash)
    to_sign = _string_to_sign(amz_date, scope, canonical)
    key = _signing_key(secret_key, date_stamp, region, service)
    signature = hmac.new(key, to_sign.encode("utf-8"),
                         hashlib.sha256).hexdigest()
    signed_headers = ";".join(sorted(headers.keys()))
    auth = ("AWS4-HMAC-SHA256 Credential=" + access_key + "/" + scope
            + ", SignedHeaders=" + signed_headers
            + ", Signature=" + signature)
    return auth


def _default_http_get(url, headers, body, timeout, method="POST"):
    """Default transport: urllib request. Returns (status, body bytes).
    method is POST for DynamoDB, PUT for the IMDSv2 token, GET for
    IMDSv2 metadata."""
    req = urllib.request.Request(url, data=body, headers=headers,
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception:
        return 0, b""


def _http_get(url, headers=None, body=None, timeout=5.0, http_get=None,
              method="POST"):
    fn = http_get or _default_http_get
    try:
        return fn(url, headers or {}, body, timeout, method)
    except TypeError:
        # Injectable test doubles that take only (url, headers, body,
        # timeout) still work; the method is ignored for them.
        return fn(url, headers or {}, body, timeout)


def _env_credentials():
    access = os.environ.get("AWS_ACCESS_KEY_ID", "")
    secret = os.environ.get("AWS_SECRET_ACCESS_KEY", "")
    if not access or not secret:
        return None
    return {
        "access_key": access,
        "secret_key": secret,
        "token": os.environ.get("AWS_SESSION_TOKEN", "") or None,
        "expires_at": None,
    }


def _imds_credentials(http_get=None):
    """Instance-role credentials via IMDSv2. Returns a creds dict or None.
    IMDSv2 needs PUT for the session token and GET for the metadata
    paths; a POST to either returns 405, so the method is explicit."""
    token_status, token_body = _http_get(
        _METADATA_BASE + "/api/token",
        {"X-aws-ec2-metadata-token-ttl-seconds": "60"},
        b"", _METADATA_TIMEOUT, http_get, method="PUT")
    if token_status != 200 or not token_body:
        return None
    token = token_body.decode("utf-8", "replace").strip()
    if not token:
        return None
    headers = {"X-aws-ec2-metadata-token": token}
    role_status, role_body = _http_get(
        _METADATA_BASE + "/meta-data/iam/security-credentials/",
        headers, None, _METADATA_TIMEOUT, http_get, method="GET")
    if role_status != 200 or not role_body:
        return None
    role = role_body.decode("utf-8", "replace").strip().splitlines()
    if not role or not role[0].strip():
        return None
    cred_status, cred_body = _http_get(
        _METADATA_BASE + "/meta-data/iam/security-credentials/"
        + role[0].strip(),
        headers, None, _METADATA_TIMEOUT, http_get, method="GET")
    if cred_status != 200 or not cred_body:
        return None
    try:
        data = json.loads(cred_body.decode("utf-8", "replace"))
    except Exception:
        return None
    if not data.get("AccessKeyId") or not data.get("SecretAccessKey"):
        return None
    expires_at = None
    try:
        expires_at = time.mktime(time.strptime(
            data.get("Expiration", ""), "%Y-%m-%dT%H:%M:%SZ"))
    except Exception:
        expires_at = None
    return {
        "access_key": data["AccessKeyId"],
        "secret_key": data["SecretAccessKey"],
        "token": data.get("Token") or None,
        "expires_at": expires_at,
    }


def _get_credentials(http_get=None):
    env = _env_credentials()
    if env:
        return env
    now = time.time()
    cached = _cached_role_creds["creds"]
    if cached and _cached_role_creds["expires_at"] > now + 60:
        return cached
    creds = _imds_credentials(http_get=http_get)
    if creds is None:
        return None
    _cached_role_creds["creds"] = creds
    _cached_role_creds["expires_at"] = (
        creds["expires_at"] or (now + 3600))
    return creds


def _unmarshal(value):
    """DynamoDB JSON value to a plain Python value (S, N, BOOL, NULL,
    M, L). Unknown shapes pass through as None."""
    if not isinstance(value, dict) or len(value) != 1:
        return None
    kind, raw = next(iter(value.items()))
    if kind == "S":
        return raw
    if kind == "N":
        try:
            return int(raw)
        except Exception:
            try:
                return float(raw)
            except Exception:
                return raw
    if kind == "BOOL":
        return bool(raw)
    if kind == "NULL":
        return None
    if kind == "M":
        return {k: _unmarshal(v) for k, v in raw.items()}
    if kind == "L":
        return [_unmarshal(v) for v in raw]
    return None


def _unmarshal_item(item):
    if not isinstance(item, dict):
        return None
    out = {}
    for key, value in item.items():
        out[key] = _unmarshal(value)
    return out


def get_etsy_token_record(shop_id, table=None, region=None, http_get=None):
    """Get the token record for a shop id from relayshield_etsy_tokens.

    Returns the record dict (access_token, shop_name, tenant_id, ...)
    or None when the record is missing, the table is unreachable, the
    credentials are missing, or anything else fails. Never raises.
    """
    shop_id = (shop_id or "").strip()
    if not shop_id:
        return None
    table = table or os.environ.get("ETSY_TOKEN_TABLE") or DEFAULT_TABLE
    region = region or os.environ.get("AWS_REGION") or DEFAULT_REGION
    try:
        creds = _get_credentials(http_get=http_get)
        if creds is None:
            return None
        endpoint = "https://dynamodb." + region + ".amazonaws.com/"
        now = time.gmtime()
        amz_date = time.strftime("%Y%m%dT%H%M%SZ", now)
        body = json.dumps({
            "TableName": table,
            "Key": {"pk": {"S": shop_id}},
            "ConsistentRead": False,
        }).encode("utf-8")
        headers = {
            "content-type": "application/x-amz-json-1.0",
            "host": "dynamodb." + region + ".amazonaws.com",
            "x-amz-date": amz_date,
            "x-amz-target": DYNAMODB_TARGET,
        }
        if creds.get("token"):
            headers["x-amz-security-token"] = creds["token"]
        headers["Authorization"] = _sign_v4(
            "POST", "/", "", headers, body,
            creds["access_key"], creds["secret_key"], creds.get("token"),
            region, "dynamodb", amz_date)
        status, resp_body = _http_get(endpoint, headers, body,
                                      _DYNAMODB_TIMEOUT, http_get)
        if status != 200 or not resp_body:
            return None
        data = json.loads(resp_body.decode("utf-8", "replace"))
        item = data.get("Item")
        if not item:
            return None
        return _unmarshal_item(item)
    except Exception:
        return None
