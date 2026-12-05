// Tests for the RelayShield Etsy OAuth flow (etsy_oauth.js).
// Run: node --test test_etsy_oauth.mjs
// Uses only Node built-ins (node:test, node:assert). No network calls and
// no AWS calls: fetch and the token store are mocked. The Etsy app is not
// registered and no Etsy API is called by these tests.

import test from "node:test";
import assert from "node:assert/strict";
import {
  ETSY_AUTH_URL,
  ETSY_TOKEN_URL,
  REDIRECT_URI,
  ETSY_SCOPES,
  ACCESS_TOKEN_TTL_SECONDS,
  REFRESH_TOKEN_TTL_SECONDS,
  generateCodeVerifier,
  generateCodeChallenge,
  generateState,
  buildAuthorizationUrl,
  extractUserIdFromToken,
  parseTokenResponse,
  exchangeCodeForTokens,
  refreshAccessToken,
  resolveShopId,
  buildTokenRecord,
  isAccessTokenExpired,
  isRefreshTokenExpired,
  ReauthRequiredError,
  getValidAccessToken,
  savePendingAuth,
  consumePendingAuth,
  signDynamoRequest,
  createDynamoStore,
  handleEtsyStart,
  handleEtsyCallback,
  readEtsyConfig,
} from "./etsy_oauth.js";

// ---------------------------------------------------------------------------
// Test doubles
// ---------------------------------------------------------------------------

function fixedRandomBytes(bytes) {
  return function (length) {
    const out = new Uint8Array(length);
    for (let i = 0; i < length; i++) out[i] = bytes[i % bytes.length];
    return out;
  };
}

class MemoryStore {
  constructor() {
    this.map = new Map();
  }
  async put(pk, obj) {
    this.map.set(pk, Object.assign({}, obj, { pk: pk }));
  }
  async get(pk) {
    const item = this.map.get(pk);
    return item ? Object.assign({}, item) : null;
  }
  async delete(pk) {
    this.map.delete(pk);
  }
  async update(pk, fields) {
    const item = this.map.get(pk) || { pk: pk };
    Object.assign(item, fields);
    this.map.set(pk, item);
  }
}

function mockFetch(routes) {
  const calls = [];
  const fn = async function (url, options) {
    calls.push({ url: String(url), options: options || {} });
    for (const route of routes) {
      if (typeof route.match === "function" && route.match(String(url), options || {})) {
        const body = typeof route.body === "string" ? route.body : JSON.stringify(route.body);
        return {
          ok: route.status >= 200 && route.status < 300,
          status: route.status,
          text: async function () { return body; },
          json: async function () { return JSON.parse(body); },
        };
      }
    }
    throw new Error("unexpected fetch: " + String(url));
  };
  fn.calls = calls;
  return fn;
}

const TEST_CONFIG = {
  clientId: "test-keystring-123",
  clientSecret: "test-shared-secret-456",
  tableName: "relayshield_etsy_tokens",
  awsRegion: "us-east-1",
  awsAccessKeyId: "AKIDTEST",
  awsSecretAccessKey: "test-secret-key",
};

const NOW = 1795000000;

function tokenJson(overrides) {
  return Object.assign({
    access_token: "12345678.abcdef-access-token",
    refresh_token: "12345678.abcdef-refresh-token",
    token_type: "Bearer",
    expires_in: 3600,
    scope: "shops_r listings_r transactions_r email_r",
  }, overrides || {});
}

// ---------------------------------------------------------------------------
// PKCE
// ---------------------------------------------------------------------------

test("PKCE: verifier is 43 chars from the allowed set", function () {
  const verifier = generateCodeVerifier(fixedRandomBytes([1, 2, 3, 4, 5, 6, 7, 8]));
  assert.equal(verifier.length, 43);
  assert.match(verifier, /^[A-Za-z0-9._~-]+$/);
});

test("PKCE: verifier differs when the random bytes differ", function () {
  const a = generateCodeVerifier(fixedRandomBytes([1]));
  const b = generateCodeVerifier(fixedRandomBytes([2]));
  assert.notEqual(a, b);
});

test("PKCE: challenge matches the RFC 7636 Appendix B test vector", async function () {
  const verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
  const challenge = await generateCodeChallenge(verifier);
  assert.equal(challenge, "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM");
});

test("PKCE: challenge is the base64url SHA-256 of the verifier", async function () {
  const verifier = generateCodeVerifier(fixedRandomBytes([9, 8, 7, 6, 5, 4, 3, 2, 1]));
  const challenge = await generateCodeChallenge(verifier);
  assert.equal(challenge.length, 43);
  assert.match(challenge, /^[A-Za-z0-9._~-]+$/);
  assert.notEqual(challenge, verifier);
});

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------

test("state: is 43 chars, unguessable, and differs per random input", function () {
  const a = generateState(fixedRandomBytes([10]));
  const b = generateState(fixedRandomBytes([20]));
  assert.equal(a.length, 43);
  assert.match(a, /^[A-Za-z0-9._~-]+$/);
  assert.notEqual(a, b);
});

// ---------------------------------------------------------------------------
// Authorization URL
// ---------------------------------------------------------------------------

test("authorization URL: carries the required params and the four read-only scopes", function () {
  const url = buildAuthorizationUrl({
    clientId: "test-keystring-123",
    state: "test-state-abc",
    codeChallenge: "test-challenge-xyz",
  });
  const parsed = new URL(url);
  assert.equal(parsed.origin + parsed.pathname, ETSY_AUTH_URL);
  assert.equal(parsed.searchParams.get("response_type"), "code");
  assert.equal(parsed.searchParams.get("client_id"), "test-keystring-123");
  assert.equal(parsed.searchParams.get("redirect_uri"), REDIRECT_URI);
  assert.equal(parsed.searchParams.get("scope"), ETSY_SCOPES.join(" "));
  assert.equal(parsed.searchParams.get("state"), "test-state-abc");
  assert.equal(parsed.searchParams.get("code_challenge"), "test-challenge-xyz");
  assert.equal(parsed.searchParams.get("code_challenge_method"), "S256");
});

test("authorization URL: never requests write scopes or buyer_email", function () {
  const url = buildAuthorizationUrl({
    clientId: "test-keystring-123",
    state: "s",
    codeChallenge: "c",
  });
  assert.ok(!url.includes("listings_w"));
  assert.ok(!url.includes("listings_d"));
  assert.ok(!url.includes("shops_w"));
  assert.ok(!url.includes("transactions_w"));
  assert.ok(!url.includes("buyer_email"));
  assert.deepEqual(ETSY_SCOPES, ["shops_r", "listings_r", "transactions_r", "email_r"]);
});

// ---------------------------------------------------------------------------
// Config
// ---------------------------------------------------------------------------

test("config: missing vars throw naming the missing variable", function () {
  assert.throws(function () { readEtsyConfig({}); }, /ETSY_CLIENT_ID/);
  assert.throws(function () { readEtsyConfig({ ETSY_CLIENT_ID: "x" }); }, /ETSY_CLIENT_SECRET/);
  const cfg = readEtsyConfig({
    ETSY_CLIENT_ID: "kid",
    ETSY_CLIENT_SECRET: "sec",
    AWS_ACCESS_KEY_ID: "ak",
    AWS_SECRET_ACCESS_KEY: "sk",
  });
  assert.equal(cfg.clientId, "kid");
  assert.equal(cfg.tableName, "relayshield_etsy_tokens");
  assert.equal(cfg.awsRegion, "us-east-1");
});

// ---------------------------------------------------------------------------
// Token response parsing
// ---------------------------------------------------------------------------

test("token response: parses fields and computes expiries", function () {
  const parsed = parseTokenResponse(tokenJson(), NOW);
  assert.equal(parsed.accessToken, "12345678.abcdef-access-token");
  assert.equal(parsed.refreshToken, "12345678.abcdef-refresh-token");
  assert.equal(parsed.expiresIn, 3600);
  assert.equal(parsed.accessExpiresAt, NOW + 3600);
  assert.equal(parsed.refreshExpiresAt, NOW + REFRESH_TOKEN_TTL_SECONDS);
  assert.equal(parsed.etsyUserId, "12345678");
  assert.deepEqual(parsed.scopeList, ["shops_r", "listings_r", "transactions_r", "email_r"]);
});

test("token response: missing access_token or refresh_token throws", function () {
  assert.throws(function () { parseTokenResponse({ refresh_token: "x" }, NOW); }, /access_token/);
  assert.throws(function () { parseTokenResponse({ access_token: "x" }, NOW); }, /refresh_token/);
  assert.throws(function () { parseTokenResponse(null, NOW); }, /not an object/);
});

test("user id: extracted from the token prefix, null when absent", function () {
  assert.equal(extractUserIdFromToken("12345678.abcdef"), "12345678");
  assert.equal(extractUserIdFromToken("no-prefix-here"), null);
  assert.equal(extractUserIdFromToken(null), null);
  assert.equal(extractUserIdFromToken(42), null);
});

// ---------------------------------------------------------------------------
// Token exchange and refresh request shape
// ---------------------------------------------------------------------------

test("token exchange: posts the authorization_code grant with the verifier", async function () {
  const fetchFn = mockFetch([{
    match: function (url) { return url === ETSY_TOKEN_URL; },
    status: 200,
    body: tokenJson(),
  }]);
  const out = await exchangeCodeForTokens({
    code: "auth-code-abc",
    codeVerifier: "verifier-xyz",
    config: TEST_CONFIG,
    fetchFn: fetchFn,
  });
  assert.equal(out.access_token, "12345678.abcdef-access-token");
  assert.equal(fetchFn.calls.length, 1);
  const call = fetchFn.calls[0];
  assert.equal(call.options.method, "POST");
  assert.equal(call.options.headers["Content-Type"], "application/x-www-form-urlencoded");
  const body = new URLSearchParams(call.options.body);
  assert.equal(body.get("grant_type"), "authorization_code");
  assert.equal(body.get("client_id"), "test-keystring-123");
  assert.equal(body.get("redirect_uri"), REDIRECT_URI);
  assert.equal(body.get("code"), "auth-code-abc");
  assert.equal(body.get("code_verifier"), "verifier-xyz");
});

test("token exchange: a non-2xx response throws and does not return tokens", async function () {
  const fetchFn = mockFetch([{
    match: function (url) { return url === ETSY_TOKEN_URL; },
    status: 400,
    body: { error: "invalid_grant", error_description: "bad code" },
  }]);
  await assert.rejects(function () {
    return exchangeCodeForTokens({
      code: "bad-code",
      codeVerifier: "verifier-xyz",
      config: TEST_CONFIG,
      fetchFn: fetchFn,
    });
  }, /invalid_grant/);
});

test("refresh: posts the refresh_token grant and returns the new tokens", async function () {
  const fetchFn = mockFetch([{
    match: function (url) { return url === ETSY_TOKEN_URL; },
    status: 200,
    body: tokenJson({ access_token: "12345678.new-access", refresh_token: "12345678.new-refresh" }),
  }]);
  const out = await refreshAccessToken({
    refreshToken: "12345678.old-refresh",
    config: TEST_CONFIG,
    fetchFn: fetchFn,
  });
  assert.equal(out.access_token, "12345678.new-access");
  assert.equal(out.refresh_token, "12345678.new-refresh");
  const body = new URLSearchParams(fetchFn.calls[0].options.body);
  assert.equal(body.get("grant_type"), "refresh_token");
  assert.equal(body.get("client_id"), "test-keystring-123");
  assert.equal(body.get("refresh_token"), "12345678.old-refresh");
});

// ---------------------------------------------------------------------------
// Shop resolution
// ---------------------------------------------------------------------------

test("shop resolution: returns the first shop id", async function () {
  const fetchFn = mockFetch([{
    match: function (url) { return url.includes("/users/12345678/shops"); },
    status: 200,
    body: { count: 1, results: [{ shop_id: 98765, shop_name: "Test Shop" }] },
  }]);
  const shop = await resolveShopId({ accessToken: "12345678.token", config: TEST_CONFIG, fetchFn: fetchFn });
  assert.equal(shop.shopId, "98765");
  assert.equal(shop.shopName, "Test Shop");
  assert.deepEqual(shop.shopIds, ["98765"]);
  const call = fetchFn.calls[0];
  assert.equal(call.options.headers["x-api-key"], "test-keystring-123:test-shared-secret-456");
  assert.equal(call.options.headers.Authorization, "Bearer 12345678.token");
});

test("shop resolution: multiple shops returns the first and records all", async function () {
  const fetchFn = mockFetch([{
    match: function (url) { return url.includes("/shops"); },
    status: 200,
    body: { count: 2, results: [{ shop_id: 111, shop_name: "A" }, { shop_id: 222, shop_name: "B" }] },
  }]);
  const shop = await resolveShopId({ accessToken: "12345678.token", config: TEST_CONFIG, fetchFn: fetchFn });
  assert.equal(shop.shopId, "111");
  assert.deepEqual(shop.shopIds, ["111", "222"]);
});

test("shop resolution: no shops returns null", async function () {
  const fetchFn = mockFetch([{
    match: function (url) { return url.includes("/shops"); },
    status: 200,
    body: { count: 0, results: [] },
  }]);
  const shop = await resolveShopId({ accessToken: "12345678.token", config: TEST_CONFIG, fetchFn: fetchFn });
  assert.equal(shop, null);
});

test("shop resolution: an HTTP error throws", async function () {
  const fetchFn = mockFetch([{
    match: function (url) { return url.includes("/shops"); },
    status: 403,
    body: { error: "forbidden" },
  }]);
  await assert.rejects(function () {
    return resolveShopId({ accessToken: "12345678.token", config: TEST_CONFIG, fetchFn: fetchFn });
  }, /HTTP 403/);
});

// Regression test for the Dec 4 shop-lookup bug: Etsy's
// getShopByOwnerUserId returns a single Shop object, not a
// {"count", "results"} list wrapper. A bare Shop object must resolve.
test("shop resolution: a bare Shop object response returns the shop", async function () {
  const fetchFn = mockFetch([{
    match: function (url) { return url.includes("/users/12345678/shops"); },
    status: 200,
    body: { shop_id: 98765, shop_name: "Test Shop", user_id: 12345678 },
  }]);
  const shop = await resolveShopId({ accessToken: "12345678.token", config: TEST_CONFIG, fetchFn: fetchFn });
  assert.equal(shop.shopId, "98765");
  assert.equal(shop.shopName, "Test Shop");
  assert.deepEqual(shop.shopIds, ["98765"]);
});

// Etsy answers 404 when the user owns no shop. That is a "no shop"
// outcome, not an error: resolveShopId returns null so the callback
// shows the proper "No shop was found" message instead of a 502.
test("shop resolution: a 404 response returns null", async function () {
  const fetchFn = mockFetch([{
    match: function (url) { return url.includes("/shops"); },
    status: 404,
    body: { error: "A resource could not be found." },
  }]);
  const shop = await resolveShopId({ accessToken: "12345678.token", config: TEST_CONFIG, fetchFn: fetchFn });
  assert.equal(shop, null);
});

// ---------------------------------------------------------------------------
// Expiry and refresh handling
// ---------------------------------------------------------------------------

function tokenRecord(overrides) {
  return Object.assign({
    pk: "98765",
    shop_id: "98765",
    etsy_user_id: "12345678",
    access_token: "12345678.access",
    refresh_token: "12345678.refresh",
    token_type: "Bearer",
    access_expires_at: NOW + 3600,
    refresh_expires_at: NOW + REFRESH_TOKEN_TTL_SECONDS,
    scopes: "shops_r listings_r transactions_r email_r",
    reauth_required: false,
    connected_at: NOW,
    updated_at: NOW,
  }, overrides || {});
}

test("expiry: access token expires within the skew margin, refresh only at its own expiry", function () {
  const record = tokenRecord({ access_expires_at: NOW + 30 });
  assert.equal(isAccessTokenExpired(record, NOW), true);
  assert.equal(isAccessTokenExpired(record, NOW - 3600), false);
  assert.equal(isRefreshTokenExpired(record, NOW), false);
  assert.equal(isRefreshTokenExpired(record, NOW + REFRESH_TOKEN_TTL_SECONDS), true);
});

test("getValidAccessToken: returns the stored token when it is still valid, no network call", async function () {
  const store = new MemoryStore();
  await store.put("98765", tokenRecord());
  const fetchFn = mockFetch([]);
  const out = await getValidAccessToken({ shopId: "98765", config: TEST_CONFIG, store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(out.accessToken, "12345678.access");
  assert.equal(fetchFn.calls.length, 0);
});

test("getValidAccessToken: refreshes when the access token is expired and stores the rotated tokens", async function () {
  const store = new MemoryStore();
  await store.put("98765", tokenRecord({ access_expires_at: NOW - 10 }));
  const fetchFn = mockFetch([{
    match: function (url) { return url === ETSY_TOKEN_URL; },
    status: 200,
    body: tokenJson({ access_token: "12345678.fresh-access", refresh_token: "12345678.fresh-refresh" }),
  }]);
  const out = await getValidAccessToken({ shopId: "98765", config: TEST_CONFIG, store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(out.accessToken, "12345678.fresh-access");
  const updated = await store.get("98765");
  assert.equal(updated.access_token, "12345678.fresh-access");
  assert.equal(updated.refresh_token, "12345678.fresh-refresh");
  assert.equal(updated.access_expires_at, NOW + 3600);
  assert.equal(updated.refresh_expires_at, NOW + REFRESH_TOKEN_TTL_SECONDS);
  assert.equal(updated.reauth_required, false);
});

test("getValidAccessToken: expired refresh token marks reauth_required and throws ReauthRequiredError", async function () {
  const store = new MemoryStore();
  await store.put("98765", tokenRecord({
    access_expires_at: NOW - 10,
    refresh_expires_at: NOW - 5,
  }));
  const fetchFn = mockFetch([]);
  await assert.rejects(function () {
    return getValidAccessToken({ shopId: "98765", config: TEST_CONFIG, store: store, fetchFn: fetchFn, nowSeconds: NOW });
  }, function (err) {
    assert.ok(err instanceof ReauthRequiredError);
    assert.equal(err.code, "reauth_required");
    return true;
  });
  assert.equal(fetchFn.calls.length, 0);
  const updated = await store.get("98765");
  assert.equal(updated.reauth_required, true);
});

test("getValidAccessToken: a revoked refresh token (invalid_grant) marks reauth_required", async function () {
  const store = new MemoryStore();
  await store.put("98765", tokenRecord({ access_expires_at: NOW - 10 }));
  const fetchFn = mockFetch([{
    match: function (url) { return url === ETSY_TOKEN_URL; },
    status: 400,
    body: { error: "invalid_grant" },
  }]);
  await assert.rejects(function () {
    return getValidAccessToken({ shopId: "98765", config: TEST_CONFIG, store: store, fetchFn: fetchFn, nowSeconds: NOW });
  }, function (err) {
    assert.ok(err instanceof ReauthRequiredError);
    return true;
  });
  const updated = await store.get("98765");
  assert.equal(updated.reauth_required, true);
});

test("getValidAccessToken: a transient refresh failure does NOT mark reauth_required", async function () {
  const store = new MemoryStore();
  await store.put("98765", tokenRecord({ access_expires_at: NOW - 10 }));
  const fetchFn = mockFetch([{
    match: function (url) { return url === ETSY_TOKEN_URL; },
    status: 503,
    body: { error: "temporarily_unavailable" },
  }]);
  await assert.rejects(function () {
    return getValidAccessToken({ shopId: "98765", config: TEST_CONFIG, store: store, fetchFn: fetchFn, nowSeconds: NOW });
  }, /temporarily_unavailable/);
  const updated = await store.get("98765");
  assert.equal(updated.reauth_required, false);
});

test("getValidAccessToken: no record throws a connect prompt error", async function () {
  const store = new MemoryStore();
  const fetchFn = mockFetch([]);
  await assert.rejects(function () {
    return getValidAccessToken({ shopId: "missing-shop", config: TEST_CONFIG, store: store, fetchFn: fetchFn, nowSeconds: NOW });
  }, /must connect the shop/);
});

test("getValidAccessToken: a record already marked reauth_required throws without a network call", async function () {
  const store = new MemoryStore();
  await store.put("98765", tokenRecord({ reauth_required: true }));
  const fetchFn = mockFetch([]);
  await assert.rejects(function () {
    return getValidAccessToken({ shopId: "98765", config: TEST_CONFIG, store: store, fetchFn: fetchFn, nowSeconds: NOW });
  }, function (err) {
    assert.ok(err instanceof ReauthRequiredError);
    return true;
  });
  assert.equal(fetchFn.calls.length, 0);
});

// ---------------------------------------------------------------------------
// Pending authorizations
// ---------------------------------------------------------------------------

test("pending auth: consume returns the verifier once, then null", async function () {
  const store = new MemoryStore();
  await savePendingAuth({ store: store, state: "state-1", codeVerifier: "verifier-1", nowSeconds: NOW });
  const first = await consumePendingAuth({ store: store, state: "state-1", nowSeconds: NOW });
  assert.equal(first.codeVerifier, "verifier-1");
  const second = await consumePendingAuth({ store: store, state: "state-1", nowSeconds: NOW });
  assert.equal(second, null);
});

test("pending auth: an expired state returns null and is deleted", async function () {
  const store = new MemoryStore();
  await savePendingAuth({ store: store, state: "state-2", codeVerifier: "verifier-2", nowSeconds: NOW });
  const out = await consumePendingAuth({ store: store, state: "state-2", nowSeconds: NOW + 601 });
  assert.equal(out, null);
  assert.equal(await store.get("pending:state-2"), null);
});

test("pending auth: an unknown state returns null", async function () {
  const store = new MemoryStore();
  const out = await consumePendingAuth({ store: store, state: "nope", nowSeconds: NOW });
  assert.equal(out, null);
});

// ---------------------------------------------------------------------------
// Token record
// ---------------------------------------------------------------------------

test("token record: carries the required fields and is keyed by shop_id", function () {
  const tokens = parseTokenResponse(tokenJson(), NOW);
  const record = buildTokenRecord({
    shopId: "98765",
    tokens: tokens,
    etsyEmail: "seller@example.com",
    shopName: "Test Shop",
    shopIds: ["98765"],
    nowSeconds: NOW,
  });
  assert.equal(record.pk, "98765");
  assert.equal(record.shop_id, "98765");
  assert.equal(record.etsy_user_id, "12345678");
  assert.equal(record.etsy_email, "seller@example.com");
  assert.equal(record.access_token, "12345678.abcdef-access-token");
  assert.equal(record.refresh_token, "12345678.abcdef-refresh-token");
  assert.equal(record.access_expires_at, NOW + 3600);
  assert.equal(record.refresh_expires_at, NOW + REFRESH_TOKEN_TTL_SECONDS);
  assert.equal(record.scopes, "shops_r listings_r transactions_r email_r");
  assert.equal(record.reauth_required, false);
});

// ---------------------------------------------------------------------------
// SigV4 DynamoDB signing
// ---------------------------------------------------------------------------

test("SigV4: produces a well-formed Authorization header and is deterministic", async function () {
  const amzDate = "20261122T120000Z";
  const body = JSON.stringify({ TableName: "relayshield_etsy_tokens", Key: { pk: { S: "98765" } } });
  const header = await signDynamoRequest({ config: TEST_CONFIG, action: "GetItem", body: body, amzDate: amzDate });
  assert.match(header, /^AWS4-HMAC-SHA256 Credential=AKIDTEST\/20261122\/us-east-1\/dynamodb\/aws4_request, SignedHeaders=content-type;host;x-amz-date;x-amz-target, Signature=[0-9a-f]{64}$/);
  const again = await signDynamoRequest({ config: TEST_CONFIG, action: "GetItem", body: body, amzDate: amzDate });
  assert.equal(again, header);
});

test("DynamoDB store: PutItem and GetItem round-trip through a mock fetch with DynamoDB JSON", async function () {
  const db = new Map();
  const fetchFn = mockFetch([
    {
      match: function (url, options) {
        return url.includes("dynamodb.") && options.headers["X-Amz-Target"] === "DynamoDB_20120810.PutItem";
      },
      status: 200,
      body: {},
    },
    {
      match: function (url, options) {
        return url.includes("dynamodb.") && options.headers["X-Amz-Target"] === "DynamoDB_20120810.GetItem";
      },
      status: 200,
      body: { Item: { pk: { S: "98765" }, shop_id: { S: "98765" }, access_token: { S: "tok" }, access_expires_at: { N: "1795003600" }, reauth_required: { BOOL: false } } },
    },
  ]);
  const store = createDynamoStore(TEST_CONFIG, fetchFn);
  await store.put("98765", { shop_id: "98765", access_token: "tok" });
  const putCall = fetchFn.calls[0];
  const putBody = JSON.parse(putCall.options.body);
  assert.equal(putBody.TableName, "relayshield_etsy_tokens");
  assert.equal(putBody.Item.pk.S, "98765");
  assert.equal(putBody.Item.access_token.S, "tok");
  assert.match(putCall.options.headers.Authorization, /AWS4-HMAC-SHA256/);
  const got = await store.get("98765");
  assert.equal(got.shop_id, "98765");
  assert.equal(got.access_expires_at, 1795003600);
  assert.equal(got.reauth_required, false);
});

// ---------------------------------------------------------------------------
// Route handlers
// ---------------------------------------------------------------------------

const ENV = {
  ETSY_CLIENT_ID: "test-keystring-123",
  ETSY_CLIENT_SECRET: "test-shared-secret-456",
  AWS_ACCESS_KEY_ID: "AKIDTEST",
  AWS_SECRET_ACCESS_KEY: "test-secret-key",
};

function startDeps(store) {
  return {
    store: store,
    randomBytesFn: fixedRandomBytes([7, 7, 7, 7]),
    nowSeconds: NOW,
  };
}

test("start handler: redirects to Etsy with state and a PKCE challenge, and stores the pending auth", async function () {
  const store = new MemoryStore();
  const req = new Request("https://relayshield.net/etsy/oauth/start");
  const res = await handleEtsyStart(req, ENV, startDeps(store));
  assert.equal(res.status, 302);
  const location = res.headers.get("Location");
  const parsed = new URL(location);
  assert.equal(parsed.origin + parsed.pathname, ETSY_AUTH_URL);
  assert.equal(parsed.searchParams.get("response_type"), "code");
  assert.equal(parsed.searchParams.get("client_id"), "test-keystring-123");
  assert.equal(parsed.searchParams.get("redirect_uri"), REDIRECT_URI);
  assert.equal(parsed.searchParams.get("code_challenge_method"), "S256");
  const state = parsed.searchParams.get("state");
  const challenge = parsed.searchParams.get("code_challenge");
  assert.ok(state && state.length === 43);
  assert.ok(challenge && challenge.length === 43);
  const pending = await store.get("pending:" + state);
  assert.ok(pending);
  assert.equal(pending.code_verifier.length, 43);
  const expectedChallenge = await generateCodeChallenge(pending.code_verifier);
  assert.equal(challenge, expectedChallenge);
});

test("callback handler: valid flow stores tokens keyed by shop_id and returns a success page", async function () {
  const store = new MemoryStore();
  const state = "state-valid-1";
  const verifier = generateCodeVerifier(fixedRandomBytes([3]));
  await savePendingAuth({ store: store, state: state, codeVerifier: verifier, nowSeconds: NOW });
  const fetchFn = mockFetch([
    {
      match: function (url) { return url === ETSY_TOKEN_URL; },
      status: 200,
      body: tokenJson(),
    },
    {
      match: function (url) { return url.includes("/users/12345678/shops"); },
      status: 200,
      body: { count: 1, results: [{ shop_id: 98765, shop_name: "Test Shop" }] },
    },
    {
      match: function (url) { return url.includes("/users/12345678") && !url.includes("/shops"); },
      status: 200,
      body: { user_id: 12345678, primary_email: "seller@example.com" },
    },
  ]);
  const url = REDIRECT_URI + "?code=auth-code-1&state=" + state;
  const res = await handleEtsyCallback(new Request(url), ENV, { store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(res.status, 200);
  const text = await res.text();
  assert.ok(text.includes("connected"));
  assert.ok(!text.includes("abcdef-access-token"));
  const record = await store.get("98765");
  assert.ok(record);
  assert.equal(record.shop_id, "98765");
  assert.equal(record.etsy_user_id, "12345678");
  assert.equal(record.etsy_email, "seller@example.com");
  assert.equal(record.access_token, "12345678.abcdef-access-token");
  assert.equal(record.reauth_required, false);
  assert.equal(await store.get("pending:" + state), null);
});

test("callback handler: a state mismatch returns an error and stores nothing", async function () {
  const store = new MemoryStore();
  const fetchFn = mockFetch([]);
  const url = REDIRECT_URI + "?code=auth-code-1&state=wrong-state";
  const res = await handleEtsyCallback(new Request(url), ENV, { store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(res.status, 400);
  assert.equal(fetchFn.calls.length, 0);
  assert.equal(store.map.size, 0);
});

test("callback handler: an Etsy error param returns an error page", async function () {
  const store = new MemoryStore();
  const fetchFn = mockFetch([]);
  const url = REDIRECT_URI + "?error=access_denied&error_description=The+user+denied+access&state=x";
  const res = await handleEtsyCallback(new Request(url), ENV, { store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(res.status, 400);
  const text = await res.text();
  assert.ok(text.includes("did not grant access"));
  assert.equal(fetchFn.calls.length, 0);
});

test("callback handler: a missing code or state returns an error", async function () {
  const store = new MemoryStore();
  const fetchFn = mockFetch([]);
  const noCode = await handleEtsyCallback(new Request(REDIRECT_URI + "?state=x"), ENV, { store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(noCode.status, 400);
  const noState = await handleEtsyCallback(new Request(REDIRECT_URI + "?code=y"), ENV, { store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(noState.status, 400);
});

test("callback handler: a token exchange failure returns an error and stores nothing", async function () {
  const store = new MemoryStore();
  const state = "state-fail-1";
  await savePendingAuth({ store: store, state: state, codeVerifier: "verifier-fail", nowSeconds: NOW });
  const fetchFn = mockFetch([{
    match: function (url) { return url === ETSY_TOKEN_URL; },
    status: 400,
    body: { error: "invalid_grant" },
  }]);
  const url = REDIRECT_URI + "?code=bad-code&state=" + state;
  const res = await handleEtsyCallback(new Request(url), ENV, { store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(res.status, 502);
  assert.equal(await store.get("98765"), null);
});

test("callback handler: no shop on the account returns an error and stores nothing", async function () {
  const store = new MemoryStore();
  const state = "state-noshop-1";
  await savePendingAuth({ store: store, state: state, codeVerifier: "verifier-noshop", nowSeconds: NOW });
  const fetchFn = mockFetch([
    {
      match: function (url) { return url === ETSY_TOKEN_URL; },
      status: 200,
      body: tokenJson(),
    },
    {
      match: function (url) { return url.includes("/shops"); },
      status: 200,
      body: { count: 0, results: [] },
    },
  ]);
  const url = REDIRECT_URI + "?code=auth-code-1&state=" + state;
  const res = await handleEtsyCallback(new Request(url), ENV, { store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(res.status, 400);
  const text = await res.text();
  assert.ok(text.includes("No shop was found"));
  assert.equal(store.map.size, 0);
});

test("callback handler: a reused state is rejected on the second callback", async function () {
  const store = new MemoryStore();
  const state = "state-reuse-1";
  await savePendingAuth({ store: store, state: state, codeVerifier: "verifier-reuse", nowSeconds: NOW });
  const fetchFn = mockFetch([
    {
      match: function (url) { return url === ETSY_TOKEN_URL; },
      status: 200,
      body: tokenJson(),
    },
    {
      match: function (url) { return url.includes("/shops"); },
      status: 200,
      body: { count: 1, results: [{ shop_id: 555, shop_name: "Shop" }] },
    },
    {
      match: function (url) { return url.includes("/users/12345678") && !url.includes("/shops"); },
      status: 200,
      body: { user_id: 12345678, primary_email: "seller@example.com" },
    },
  ]);
  const url = REDIRECT_URI + "?code=auth-code-1&state=" + state;
  const first = await handleEtsyCallback(new Request(url), ENV, { store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(first.status, 200);
  const callsAfterFirst = fetchFn.calls.length;
  const second = await handleEtsyCallback(new Request(url), ENV, { store: store, fetchFn: fetchFn, nowSeconds: NOW });
  assert.equal(second.status, 400);
  assert.equal(fetchFn.calls.length, callsAfterFirst);
});
