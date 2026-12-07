#!/bin/bash
# RelayShield MCP Proxy Firewall - Vultr Marketplace Vendor Data (imageless app)
#
# Paste this whole file into the Builds tab of the Marketplace app:
#   Marketplace > RelayShield MCP Proxy Firewall > Builds
#   > Build App Image From Vendor Data > select Ubuntu 24.04 LTS x64
#   > paste script > Build App Image
#
# Base OS: Ubuntu 24.04 LTS x64 (cloud-init preinstalled on Vultr images).
# Target plan: marketplace-2c-2gb (2 vCPU, 2 GB RAM, 8 GB storage).
#
# What it installs, on a clean instance, at first boot:
#   - RelayShield MCP Proxy Firewall (mcp_proxy package, Python stdlib only)
#     from the public relayshield repo, pinned to a commit SHA below.
#   - Caddy as the front door. Caddy enforces the tenant Bearer token;
#     the proxy itself never sees unauthenticated traffic. When the
#     `domain` variable is set, Caddy serves HTTPS automatically
#     (Let's Encrypt) and redirects HTTP to HTTPS. Without a domain the
#     install is HTTP-only and TEST-ONLY: the Bearer token travels in
#     cleartext, and the install says so loudly at the end.
#   - ufw: 22/80/443 open, 8090 (proxy port) blocked from the network.
#   - systemd service relayshield-mcp-proxy, state in /var/lib/relayshield.
#
# Auth model (v1): per-instance Bearer token. Vultr generates it as a
# Password variable (proxy_token) and shows it to the customer on the
# post-deploy instructions page. The customer puts it in the
# Authorization header of every MCP call. This is the same mechanism as
# the hosted fleet (Caddy-enforced Bearer token, token in an env file).
#
# OAUTH MIGRATION (future, not a config change): the proxy has no OAuth
# (RS256/JWT) token validation today. oauth.py only screens OAuth URLs
# against known identity providers; it does not validate access tokens.
# Swapping the Bearer token for OAuth tokens needs the Phase 4
# proxy-side validation work (verify RS256 signature against the OAuth
# issuer JWKS, check expiry/audience/scope, map token to tenant) and a
# Caddy change from exact-match Bearer comparison to pass-through.
# When that work lands, this script gains an RS_AUTH_MODE switch; the
# bearer path below stays as the fallback. Do not claim OAuth support
# for this app until that validation is built and tested.
#
# No RelayShield credentials are needed to run this script: the source
# repo is public and the screening endpoint used by default is keyless.
# An optional RELAYSHIELD_API_KEY (Vultr variable rs_api_key) enables
# deeper TI checks. Telemetry is the customer's explicit choice (the
# `telemetry` variable: counts or off); an unreadable value means off.
#
# CHANGES FROM THE 2026-11-30 DRAFT (repo review, 2026-12-07): metadata
# reads fail on HTTP errors; upstream_url and rs_api_key are validated;
# the telemetry variable is read (optional, blank means off); the source is
# a sparse hash-verified git fetch; Caddy is a pinned, checksum-verified
# release with its own unit; the audit file rotates by size.

set -euo pipefail

# ---------------------------------------------------------------------------
# Pinned source. Bump RS_GIT_SHA (and RS_VERSION) for each new release,
# then rebuild the app image and test-deploy before publishing the build.
# ---------------------------------------------------------------------------
RS_GIT_SHA="770735f099b6bf8a793443df6802d4f1d1e80834"
RS_VERSION="0.3.0"
RS_REPO="nzdsf2-gif/relayshield"

LOG_FILE="/var/log/relayshield-install.log"
META_BASE="http://169.254.169.254/v1/internal"

log() {
    echo "$(date -u '+%Y-%m-%dT%H:%M:%SZ') [relayshield] $*" | tee -a "${LOG_FILE}"
}

fail() {
    log "ERROR: $*"
    exit 1
}

# Retry a command up to N times, 5s apart (network may still be settling).
retry() {
    local tries="${1}"; shift
    local n=0
    until "$@"; do
        n=$((n + 1))
        if [ "${n}" -ge "${tries}" ]; then
            return 1
        fi
        sleep 5
    done
    return 0
}

# Fetch a Vultr application variable from the instance Metadata API.
# Prints the value on stdout; returns non-zero when unavailable.
metadata_var() {
    local name="${1}"
    # --fail: an HTTP error (for example a variable that was never set)
    # must return non-zero, not an error page that would be mistaken for
    # the variable's value.
    curl -sS --fail -H "METADATA-TOKEN: vultr" --max-time 10 \
        "${META_BASE}/app-${name}"
}

# ---------------------------------------------------------------------------
# 1. Collect deploy-time values from the Vultr Metadata API.
#    proxy_token: Password variable, auto-generated per deployment.
#    upstream_url: User Supplied variable, required (the MCP server to protect).
#    rs_api_key: User Supplied variable, optional (deeper TI checks).
#    domain: User Supplied variable. When set, Caddy serves HTTPS
#      automatically (Let's Encrypt) for that domain. When unset, the
#      install is HTTP-only and TEST-ONLY. The marketplace listing
#      marks domain Required so a normal deploy cannot run without it;
#      the unset branch below exists only as a safety net.
# ---------------------------------------------------------------------------
log "RelayShield MCP Proxy Firewall install starting (proxy ${RS_VERSION}, source ${RS_GIT_SHA})"

PROXY_TOKEN=""
for _ in $(seq 1 12); do
    if PROXY_TOKEN="$(metadata_var proxy_token 2>/dev/null)" && [ -n "${PROXY_TOKEN}" ]; then
        break
    fi
    PROXY_TOKEN=""
    sleep 5
done

TOKEN_SOURCE="vultr-variable"
if [ -z "${PROXY_TOKEN}" ]; then
    log "WARNING: proxy_token variable not readable from Metadata API; generating a local token"
    PROXY_TOKEN="$(openssl rand -hex 32)"
    TOKEN_SOURCE="local-generated"
elif ! [[ "${PROXY_TOKEN}" =~ ^[A-Za-z0-9._~+/@=-]+$ ]]; then
    log "WARNING: proxy_token from Metadata API contains characters unsafe for the Caddyfile; generating a local token"
    PROXY_TOKEN="$(openssl rand -hex 32)"
    TOKEN_SOURCE="local-generated"
fi
if [ "${TOKEN_SOURCE}" = "local-generated" ]; then
    log "WARNING: the token shown on the instructions page is NOT the active token; the active token is in /root/relayshield-proxy-token.txt"
fi

UPSTREAM_URL=""
for _ in $(seq 1 12); do
    if UPSTREAM_URL="$(metadata_var upstream_url 2>/dev/null)" && [ -n "${UPSTREAM_URL}" ]; then
        break
    fi
    UPSTREAM_URL=""
    sleep 5
done
[ -n "${UPSTREAM_URL}" ] || fail "upstream_url variable is empty; set the upstream MCP server URL at deploy time (e.g. https://example.com/mcp)"
# The value is written into an env file, so it must be one http(s) URL with
# no whitespace or control characters (a newline would add a second setting).
if ! [[ "${UPSTREAM_URL}" =~ ^https?://[^[:space:][:cntrl:]]+$ ]]; then
    fail "upstream_url is not a single http(s) URL without spaces or line breaks"
fi

RS_API_KEY="$(metadata_var rs_api_key 2>/dev/null || true)"
RS_API_KEY="$(printf '%s' "${RS_API_KEY}" | tr -d '[:space:]')"
if [ -n "${RS_API_KEY}" ] && ! [[ "${RS_API_KEY}" =~ ^[A-Za-z0-9._-]{16,128}$ ]]; then
    log "WARNING: rs_api_key does not look like a RelayShield API key; ignoring it (keyless screening)"
    RS_API_KEY=""
fi

# telemetry: the customer's explicit choice, counts or off. Anything else,
# or an unreadable variable, means off, so nothing is ever sent without the
# customer having chosen it. counts sends verdict counts and taxonomy ids
# only (see mcp_proxy/telemetry.py): never arguments, tool names or payloads.
TELEMETRY="$(metadata_var telemetry 2>/dev/null || true)"
TELEMETRY="$(printf '%s' "${TELEMETRY}" | tr -d '[:space:]' | tr '[:upper:]' '[:lower:]')"
case "${TELEMETRY}" in
    counts|off) ;;
    "") TELEMETRY="off" ;;
    *)  log "WARNING: telemetry variable '${TELEMETRY}' is not counts or off; using off"
        TELEMETRY="off" ;;
esac

DOMAIN="$(metadata_var domain 2>/dev/null || true)"
DOMAIN="$(printf '%s' "${DOMAIN}" | tr -d '[:space:]' | tr '[:upper:]' '[:lower:]')"
if [ -n "${DOMAIN}" ]; then
    if [ "${#DOMAIN}" -gt 253 ] || ! [[ "${DOMAIN}" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$ ]]; then
        log "WARNING: domain variable '${DOMAIN}' is not a valid public hostname; ignoring it (HTTP-only, test-only install)"
        DOMAIN=""
    fi
fi

SIGNING_KEY="$(openssl rand -hex 32)"
FINGERPRINT_SALT="$(openssl rand -hex 16)"
DENYLIST_TOKEN="$(openssl rand -hex 32)"

log "Upstream: ${UPSTREAM_URL}"
log "Token source: ${TOKEN_SOURCE}"
log "Telemetry: ${TELEMETRY}"
if [ -n "${DOMAIN}" ]; then
    log "TLS: automatic HTTPS enabled for ${DOMAIN}"
else
    log "TLS: no domain set; HTTP-only install (TEST-ONLY, Bearer token unencrypted)"
fi

# ---------------------------------------------------------------------------
# 2. OS packages. Python 3 only: the proxy is pure stdlib (http.server,
#    urllib). python3-yaml is pre-installed so an optional policy file
#    (MCP_PROXY_POLICY_FILE) works; policy.py imports yaml lazily.
# ---------------------------------------------------------------------------
export DEBIAN_FRONTEND=noninteractive
retry 6 apt-get update -qq || fail "apt-get update failed"
retry 3 apt-get install -y -qq python3 python3-yaml curl ca-certificates tar openssl ufw git logrotate \
    || fail "apt package install failed"

# Caddy: a pinned release, checked against its published SHA-512 (the same
# version and checksum the hosted fleet uses in relayshield_hosted_provision.py).
# Repeatable on every deploy, unlike whatever an apt mirror serves that day.
CADDY_VERSION="2.11.9"
CADDY_SHA512="0e85544340290a16ce4bfb76fe7d65e9de1bf3a6e67f5ccfff30b30d27ea4c73e078077b7bf3e58ae60b6b12e44327705287059c775bca5782e8ee85ea7edd75"
CADDY_URL="https://github.com/caddyserver/caddy/releases/download/v${CADDY_VERSION}/caddy_${CADDY_VERSION}_linux_amd64.tar.gz"
getent group caddy >/dev/null || groupadd --system caddy
id -u caddy >/dev/null 2>&1 || useradd --system --gid caddy --home-dir /var/lib/caddy \
    --shell /usr/sbin/nologin caddy
mkdir -p /etc/caddy /var/lib/caddy
chown caddy:caddy /var/lib/caddy
CADDY_TMP="$(mktemp -d /tmp/relayshield-caddy.XXXXXX)"
retry 6 curl -fsSL --max-time 120 -o "${CADDY_TMP}/caddy.tar.gz" "${CADDY_URL}" \
    || fail "failed to download Caddy ${CADDY_VERSION}"
printf '%s  %s\n' "${CADDY_SHA512}" "${CADDY_TMP}/caddy.tar.gz" | sha512sum -c - >/dev/null \
    || fail "Caddy ${CADDY_VERSION} checksum mismatch; refusing to install"
tar -xzf "${CADDY_TMP}/caddy.tar.gz" -C "${CADDY_TMP}" caddy || fail "Caddy extract failed"
install -m 0755 "${CADDY_TMP}/caddy" /usr/local/bin/caddy
rm -rf "${CADDY_TMP}"
/usr/local/bin/caddy version >/dev/null || fail "caddy binary not runnable after install"

# ---------------------------------------------------------------------------
# 3. Proxy code: pinned commit, mcp_proxy subtree only, then prune
#    dev-only files (backups, tests, fixtures, one-off patch scripts).
# ---------------------------------------------------------------------------
id -u relayshield >/dev/null 2>&1 || useradd --system --no-create-home \
    --home-dir /nonexistent --shell /usr/sbin/nologin relayshield
mkdir -p /opt/relayshield /etc/relayshield /var/lib/relayshield

# Sparse, hash-verified fetch of the mcp_proxy directory only (under 1 MB
# instead of the whole repository). git names every object by its hash, so a
# fetched commit that equals RS_GIT_SHA is the exact tree that was pinned.
export HOME="${HOME:-/root}"
SRC_DIR="/opt/relayshield/src"
fetch_source() {
    rm -rf "${SRC_DIR}" || return 1
    mkdir -p "${SRC_DIR}" || return 1
    cd "${SRC_DIR}" || return 1
    git init -q . || return 1
    git remote add origin "https://github.com/${RS_REPO}.git" || return 1
    git config core.sparseCheckout true || return 1
    printf 'mcp_proxy/\n' > .git/info/sparse-checkout || return 1
    retry 6 git -c transfer.fsckObjects=true fetch -q --depth 1 --filter=blob:none \
        origin "${RS_GIT_SHA}" || return 1
    git checkout -q FETCH_HEAD || return 1
    [ "$(git rev-parse HEAD)" = "${RS_GIT_SHA}" ] || return 1
    [ -f mcp_proxy/proxy.py ] || return 1
}
if ! (fetch_source); then
    fail "could not fetch ${RS_REPO} at ${RS_GIT_SHA} with mcp_proxy/proxy.py (bad SHA, repo moved, or network)"
fi
rm -rf /opt/relayshield/mcp_proxy
mv "${SRC_DIR}/mcp_proxy" /opt/relayshield/mcp_proxy || fail "could not move mcp_proxy into place"
rm -rf "${SRC_DIR}"
find /opt/relayshield/mcp_proxy -name '*.bak-*' -delete
rm -f /opt/relayshield/mcp_proxy/test_*.py
rm -f /opt/relayshield/mcp_proxy/fuzzer.py /opt/relayshield/mcp_proxy/demo.py \
    /opt/relayshield/mcp_proxy/mock_upstream_for_v8.py \
    /opt/relayshield/mcp_proxy/intent_binding_settle_hook_patch_v8*.py
rm -rf /opt/relayshield/mcp_proxy/fixtures
python3 -m compileall -q /opt/relayshield/mcp_proxy \
    || fail "proxy source does not compile"
chown -R relayshield:relayshield /opt/relayshield
chmod 0750 /var/lib/relayshield
chown relayshield:relayshield /var/lib/relayshield

# ---------------------------------------------------------------------------
# 4. Proxy environment. Secrets live here (0600 root:relayshield); the
#    service reads them via EnvironmentFile. Nothing secret is printed.
# ---------------------------------------------------------------------------
cat > /etc/relayshield/relayshield.env <<EOF
MCP_PROXY_UPSTREAM=${UPSTREAM_URL}
MCP_PROXY_PORT=8090
MCP_PROXY_SCREENING=true
RELAYSHIELD_API_URL=https://api.relayshield.net
RELAYSHIELD_API_KEY=${RS_API_KEY}
MCP_PROXY_SCREEN_TIMEOUT=5.0
MCP_PROXY_BLOCK_LEVELS=high,medium
MCP_PROXY_SIGNING_KEY=${SIGNING_KEY}
MCP_PROXY_FINGERPRINT_SALT=${FINGERPRINT_SALT}
MCP_PROXY_FINGERPRINT_DENYLIST_TOKEN=${DENYLIST_TOKEN}
MCP_PROXY_FINGERPRINT_FILE=/var/lib/relayshield/fingerprints.json
MCP_PROXY_FINGERPRINT_DENYLIST_FILE=/var/lib/relayshield/fingerprint-denylist.json
MCP_PROXY_AUDIT_FILE=/var/lib/relayshield/audit.jsonl
MCP_PROXY_TELEMETRY=${TELEMETRY}
MCP_PROXY_TELEMETRY_ID_FILE=/var/lib/relayshield/proxy_install_id
EOF
chmod 0640 /etc/relayshield/relayshield.env
chown root:relayshield /etc/relayshield/relayshield.env

# Active token, root-only, for SSH recovery if the instructions page
# value is ever lost. (When TOKEN_SOURCE is local-generated this is the
# ONLY place the working token exists.)
printf '%s\n' "${PROXY_TOKEN}" > /root/relayshield-proxy-token.txt
chmod 0600 /root/relayshield-proxy-token.txt

# ---------------------------------------------------------------------------
# 5. systemd service for the proxy.
# ---------------------------------------------------------------------------
cat > /etc/systemd/system/relayshield-mcp-proxy.service <<'EOF'
[Unit]
Description=RelayShield MCP Proxy Firewall
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=relayshield
Group=relayshield
WorkingDirectory=/opt/relayshield
EnvironmentFile=/etc/relayshield/relayshield.env
ExecStart=/usr/bin/python3 -m mcp_proxy
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
StateDirectory=relayshield
LogsDirectory=relayshield

[Install]
WantedBy=multi-user.target
EOF

# ---------------------------------------------------------------------------
# 6. Caddy front door. Exact-match Bearer gate; anything without the
#    token gets 401. Token arrives via /etc/caddy/caddy.env (same
#    pattern as the hosted fleet) so it never sits in the Caddyfile.
#    TLS: when DOMAIN is set, the site address is the domain and Caddy
#    serves HTTPS automatically (Let's Encrypt) and redirects HTTP to
#    HTTPS. The ACME HTTP-01 challenge is intercepted by Caddy's TLS
#    automation before the site handlers run, so the Bearer gate does
#    NOT block certificate issuance; do not add a challenge bypass.
#    When DOMAIN is unset the site is :80, HTTP-only, and the install
#    is test-only (loud warning at the end, section 9).
# ---------------------------------------------------------------------------
mkdir -p /etc/caddy
printf 'PROXY_TOKEN=%s\n' "${PROXY_TOKEN}" > /etc/caddy/caddy.env
chmod 0600 /etc/caddy/caddy.env
chown root:caddy /etc/caddy/caddy.env

# Site address is the domain when one is set, otherwise :80. The
# address line is written with printf so the shell expands only
# ${DOMAIN}; the body stays in a quoted heredoc so {$PROXY_TOKEN} is
# expanded by Caddy at runtime from /etc/caddy/caddy.env, never by
# the shell, and the token never lands in the Caddyfile.
if [ -n "${DOMAIN}" ]; then
    printf '%s {\n' "${DOMAIN}" > /etc/caddy/Caddyfile
else
    printf ':80 {\n' > /etc/caddy/Caddyfile
fi
cat >> /etc/caddy/Caddyfile <<'EOF'
    # RelayShield MCP Proxy Firewall front door.
    @authed header Authorization "Bearer {$PROXY_TOKEN}"
    handle @authed {
        reverse_proxy 127.0.0.1:8090
    }
    handle {
        respond "Unauthorized" 401
    }
}
EOF
chmod 0644 /etc/caddy/Caddyfile

# Caddy unit. Deliberately without `--environ`: that flag prints the whole
# environment, secrets included, into the journal at start-up.
cat > /etc/systemd/system/caddy.service <<'EOF'
[Unit]
Description=Caddy
Documentation=https://caddyserver.com/docs/
After=network.target network-online.target
Requires=network-online.target

[Service]
Type=notify
User=caddy
Group=caddy
ExecStart=/usr/local/bin/caddy run --config /etc/caddy/Caddyfile
ExecReload=/usr/local/bin/caddy reload --config /etc/caddy/Caddyfile --force
TimeoutStopSec=5s
LimitNOFILE=1048576
LimitNPROC=512
PrivateTmp=true
ProtectSystem=full
AmbientCapabilities=CAP_NET_BIND_SERVICE
EnvironmentFile=/etc/caddy/caddy.env

[Install]
WantedBy=multi-user.target
EOF

# Audit-file retention. The proxy appends to the file by path on every entry,
# so a plain rename-rotation is safe (no copytruncate). Eight compressed
# 50 MB generations are kept; a running instance keeps its in-memory window.
cat > /etc/logrotate.d/relayshield-audit <<'EOF'
/var/lib/relayshield/audit.jsonl {
    su relayshield relayshield
    size 50M
    rotate 8
    compress
    delaycompress
    missingok
    notifempty
    create 0640 relayshield relayshield
}
EOF

# ---------------------------------------------------------------------------
# 7. Firewall: the proxy binds 0.0.0.0:8090 and has no bind-host option,
#    so :8090 must be unreachable from the network. Caddy is the only
#    public entry point: :80 (HTTP, redirected to HTTPS when a domain
#    is set) and :443 (HTTPS, used when a domain is set).
# ---------------------------------------------------------------------------
ufw allow 22/tcp >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw deny 8090/tcp >/dev/null
if ! ufw --force enable; then
    log "WARNING: ufw failed; falling back to a direct iptables DROP for :8090"
    apt-get install -y -qq iptables-persistent || fail "ufw failed and iptables-persistent unavailable; refusing to leave :8090 exposed"
    iptables -A INPUT -p tcp --dport 8090 ! -s 127.0.0.1 -j DROP
    netfilter-persistent save || fail "could not persist iptables rule for :8090"
fi

# ---------------------------------------------------------------------------
# 8. Start everything and verify.
# ---------------------------------------------------------------------------
systemctl daemon-reload
systemctl enable --now relayshield-mcp-proxy.service \
    || fail "failed to start relayshield-mcp-proxy"
systemctl enable --now caddy || fail "failed to start caddy"
systemctl restart caddy || fail "failed to restart caddy with the new Caddyfile"

HEALTH_OK=0
for _ in $(seq 1 12); do
    if curl -sS --max-time 5 -o /dev/null -w '%{http_code}' \
            http://127.0.0.1:8090/_rs/health | grep -q '^200$'; then
        HEALTH_OK=1
        break
    fi
    sleep 5
done
[ "${HEALTH_OK}" = "1" ] || fail "proxy health check failed: http://127.0.0.1:8090/_rs/health never returned 200"

# Token-gate checks. Without a domain the site is :80, so plain
# loopback curls hit it directly. With a domain, Caddy routes by Host
# and redirects HTTP to HTTPS, so the gate is checked over TLS:
# --resolve forces the connection to loopback without needing DNS,
# and -k tolerates the certificate not being issued yet at install
# time (Caddy retries issuance in the background once DNS resolves).
# -k is loopback-only here; the certificate itself is verified by the
# operator afterwards (see the app instructions).
if [ -n "${DOMAIN}" ]; then
    NOAUTH_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 \
        --resolve "${DOMAIN}:443:127.0.0.1" -k "https://${DOMAIN}/mcp" || true)"
    case "${NOAUTH_CODE}" in
        401)
            AUTH_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 \
                --resolve "${DOMAIN}:443:127.0.0.1" -k "https://${DOMAIN}/mcp" \
                -H "Authorization: Bearer ${PROXY_TOKEN}" || true)"
            case "${AUTH_CODE}" in
                401) fail "Caddy token gate failed: authenticated /mcp returned 401" ;;
                *)   log "Authenticated /mcp over HTTPS returned ${AUTH_CODE} (any non-401 proves the token gate passed; the code itself depends on the upstream)" ;;
            esac
            NOAUTH_STATUS="${NOAUTH_CODE} (expected 401, over HTTPS)"
            AUTH_STATUS="${AUTH_CODE} (expected non-401, over HTTPS)"
            ;;
        000)
            # TLS not serving yet, which means the certificate has not
            # been issued (DNS usually has not propagated). Prove the
            # HTTP-to-HTTPS redirect instead and do NOT fail the
            # install on certificate timing; Caddy retries issuance
            # automatically. Any served non-401 above fails instead,
            # so a broken gate cannot hide behind this fallback.
            REDIRECT_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 \
                -H "Host: ${DOMAIN}" http://127.0.0.1:80/mcp || true)"
            case "${REDIRECT_CODE}" in
                301|308) ;;
                *) fail "Caddy HTTPS check failed: https://${DOMAIN}/mcp is not serving TLS yet and the HTTP redirect returned ${REDIRECT_CODE}, expected 301 or 308" ;;
            esac
            log "HTTPS certificate not issued yet (DNS may still be propagating); HTTP redirects to HTTPS with ${REDIRECT_CODE}. Caddy retries certificate issuance automatically. Verify later with: curl -s -o /dev/null -w '%{http_code}' https://${DOMAIN}/mcp (expect 401)"
            NOAUTH_STATUS="pending (certificate not yet issued; HTTP redirects to HTTPS with ${REDIRECT_CODE})"
            AUTH_STATUS="pending (verify after DNS propagates: curl https://${DOMAIN}/mcp, expect 401 without a token)"
            ;;
        *)
            fail "Caddy token gate failed: unauthenticated https://${DOMAIN}/mcp returned ${NOAUTH_CODE}, expected 401"
            ;;
    esac
else
    NOAUTH_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 http://127.0.0.1:80/mcp || true)"
    [ "${NOAUTH_CODE}" = "401" ] || fail "Caddy token gate failed: unauthenticated /mcp returned ${NOAUTH_CODE}, expected 401"
    AUTH_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 \
        -H "Authorization: Bearer ${PROXY_TOKEN}" http://127.0.0.1:80/mcp || true)"
    case "${AUTH_CODE}" in
        401) fail "Caddy token gate failed: authenticated /mcp returned 401" ;;
        *)   log "Authenticated /mcp returned ${AUTH_CODE} (any non-401 proves the token gate passed; the code itself depends on the upstream)" ;;
    esac
    NOAUTH_STATUS="${NOAUTH_CODE} (expected 401)"
    AUTH_STATUS="${AUTH_CODE} (expected non-401)"
fi

# ---------------------------------------------------------------------------
# 9. Status summary for the operator.
# ---------------------------------------------------------------------------
if [ -n "${DOMAIN}" ]; then
    PUBLIC_ENDPOINT="https://${DOMAIN}/mcp"
    TLS_STATUS="automatic HTTPS for ${DOMAIN} (Let's Encrypt)"
else
    PUBLIC_ENDPOINT="http://$(curl -sS --fail --max-time 10 -H "METADATA-TOKEN: vultr" "${META_BASE}/hostname" 2>/dev/null || echo "<instance-ip>")/mcp"
    TLS_STATUS="NONE - HTTP-only, TEST-ONLY (Bearer token unencrypted)"
fi

cat > /root/relayshield-status.txt <<EOF
RelayShield MCP Proxy Firewall ${RS_VERSION}
Installed: $(date -u '+%Y-%m-%dT%H:%M:%SZ')
Source: ${RS_REPO} @ ${RS_GIT_SHA}
Upstream MCP server: ${UPSTREAM_URL}
MCP endpoint: ${PUBLIC_ENDPOINT}
TLS: ${TLS_STATUS}
Token source: ${TOKEN_SOURCE}
Telemetry: ${TELEMETRY}
Health: http://127.0.0.1:8090/_rs/health returned 200
Unauthenticated /mcp: ${NOAUTH_STATUS}
Authenticated /mcp: ${AUTH_STATUS}
Proxy log: journalctl -u relayshield-mcp-proxy
Install log: ${LOG_FILE}
Active token (root only): /root/relayshield-proxy-token.txt
EOF
chmod 0600 /root/relayshield-status.txt

log "RelayShield MCP Proxy Firewall install complete (proxy ${RS_VERSION})"
log "Endpoint: ${PUBLIC_ENDPOINT} with header: Authorization: Bearer <proxy_token from the instructions page>"

# Loud, unmissable warning when no domain was set. This is the last
# thing the install prints: an HTTP-only instance must never be used
# for real traffic, because the Bearer token is unencrypted.
if [ -z "${DOMAIN}" ]; then
    {
        echo "================================================================"
        echo "WARNING: HTTP-ONLY INSTALL - TEST ONLY - DO NOT USE FOR REAL TRAFFIC"
        echo "================================================================"
        echo "No domain was set at deploy time, so this instance serves HTTP,"
        echo "not HTTPS. The Bearer token travels UNENCRYPTED on the network"
        echo "path between the MCP client and this instance, and anyone on"
        echo "that path can steal it and use the proxy."
        echo ""
        echo "Set a domain at deploy time (the domain variable) so Caddy"
        echo "serves HTTPS automatically. Until then, this instance is a"
        echo "local test only."
        echo "================================================================"
    } | tee -a "${LOG_FILE}"
    cat >> /root/relayshield-status.txt <<'EOF'

================================================================
WARNING: HTTP-ONLY INSTALL - TEST ONLY - DO NOT USE FOR REAL TRAFFIC
================================================================
No domain was set at deploy time, so this instance serves HTTP,
not HTTPS. The Bearer token travels UNENCRYPTED on the network
path between the MCP client and this instance, and anyone on that
path can steal it and use the proxy.
Set a domain at deploy time (the domain variable) so Caddy serves
HTTPS automatically. Until then, this instance is a local test only.
================================================================
EOF
fi
