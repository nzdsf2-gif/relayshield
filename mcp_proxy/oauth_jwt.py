"""OAuth JWT validation for MCP Proxy Firewall. Stdlib only RS256."""
import base64, hashlib, json, time, urllib.request

ISSUER = "https://api.relayshield.net"
JWKS_URL = "https://api.relayshield.net/oauth/jwks.json"
SCOPE = "relayshield:firewall"
_cache = {"at": 0, "jwks": None}

def _b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def fetch_jwks(url=JWKS_URL, ttl=300):
    now = time.time()
    if _cache["jwks"] and now - _cache["at"] < ttl:
        return _cache["jwks"]
    req = urllib.request.Request(url, headers={"User-Agent": "RelayShield-OAuth/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        jwks = json.loads(r.read().decode())
    _cache.update(at=now, jwks=jwks)
    return jwks

def _verify_rs256(signing_input, signature, jwk):
    n = int.from_bytes(_b64d(jwk["n"]), "big")
    e = int.from_bytes(_b64d(jwk["e"]), "big")
    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False
    m = pow(int.from_bytes(signature, "big"), e, n).to_bytes(k, "big")
    digest = hashlib.sha256(signing_input).digest()
    prefix = bytes.fromhex("3031300d060960864801650304020105000420")
    expected = b"\x00\x01" + b"\xff" * (k - len(prefix) - len(digest) - 3) + b"\x00" + prefix + digest
    return m == expected

def validate_jwt(token, jwks, audience, tenant_id, issuer=ISSUER, scope=SCOPE, now=None):
    """Return claims dict or raise ValueError. Fail closed."""
    now = int(time.time()) if now is None else now
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("not_jwt")
    header = json.loads(_b64d(parts[0]))
    claims = json.loads(_b64d(parts[1]))
    if header.get("alg") != "RS256":
        raise ValueError("bad_alg")
    kid = header.get("kid")
    keys = [k for k in jwks.get("keys", []) if not kid or k.get("kid") == kid]
    if not keys:
        raise ValueError("unknown_kid")
    signing_input = (parts[0] + "." + parts[1]).encode()
    sig = _b64d(parts[2])
    if not any(_verify_rs256(signing_input, sig, k) for k in keys):
        raise ValueError("bad_signature")
    if claims.get("iss") != issuer:
        raise ValueError("bad_issuer")
    aud = claims.get("aud")
    auds = aud if isinstance(aud, list) else [aud]
    if audience and audience not in auds:
        raise ValueError("bad_audience")
    if int(claims.get("exp", 0)) <= now:
        raise ValueError("expired")
    scopes = str(claims.get("scope", "")).split()
    if scope not in scopes:
        raise ValueError("missing_scope")
    tok_tenant = claims.get("tenant_id") or claims.get("tenant")
    if tenant_id and tok_tenant != tenant_id:
        raise ValueError("wrong_tenant")
    return claims

def protected_resource_metadata(resource):
    return {"resource": resource, "authorization_servers": [ISSUER],
            "scopes_supported": [SCOPE], "bearer_methods_supported": ["header"]}

def is_jwt(token):
    return token.count(".") == 2
