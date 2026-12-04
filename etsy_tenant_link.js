// Etsy Step 5: shop-to-tenant link (RelayShield).
//
// When a shop connects via Etsy OAuth, the callback records which
// RelayShield tenant that shop belongs to, so the purchase-check hook
// knows whose policy and billing apply when a purchase comes in for
// that shop. The mapping is two new attributes on the existing token
// record in DynamoDB relayshield_etsy_tokens (Q2): tenant_id and
// tenant_linked_at. No new table.
//
// The tenant defaults to the tenant on file for the owner's email (Q1).
// The console owns the email-to-tenant mapping (client_admin usernames
// are Stripe customer emails, scoped to one tenant). The landing Worker
// cannot read the console KV store, so resolution calls the console
// tenant-by-email lookup endpoint. That endpoint does NOT exist yet;
// it is a required follow-up (see INTEGRATION.md). Until it lands,
// resolution falls back to the account hint: when the seller starts the
// OAuth flow from the console, the console passes the tenant id (or the
// account email) as the `account` query parameter, and the callback uses
// it. A missing tenant link never fails the callback; the hook fails
// open later (a purchase for an unlinked shop is screened but not
// attributed to a tenant, and the missing link is logged).
//
// Zero em dashes in this file.

export const DEFAULT_CONSOLE_TENANT_LOOKUP_URL =
  "https://mcpfw.relayshield.net/api/provisioning/tenants/by-email";

// Resolve the RelayShield tenant id for an owner email by calling the
// console tenant-by-email lookup endpoint.
//   - Returns the tenant id string, or null when no tenant is on file
//     for the email, the endpoint is unconfigured, or the call fails.
//   - Never throws. A failed lookup is a missing link, not an error.
//   - The endpoint contract (see INTEGRATION.md): GET
//     {consoleTenantLookupUrl}?email=<url-encoded email>, 200 with
//     {"tenantId": "..."} when found, 404 with {"tenantId": null}
//     when no tenant is on file. No password or secret is sent.
//   - Auth: when config.consoleTenantLookupKey is set (the shared
//     CONSOLE_SERVICE_KEY the landing Worker holds as a secret), it is
//     sent as the x-service-key header. Without it the console answers
//     403, and the lookup returns null (missing link, fail open).
export async function resolveTenantIdByEmail(params) {
  const email = (params.email || "").trim();
  if (!email) return null;
  const config = params.config || {};
  const lookupUrl = config.consoleTenantLookupUrl || DEFAULT_CONSOLE_TENANT_LOOKUP_URL;
  if (!lookupUrl) return null;
  const doFetch = params.fetchFn || globalThis.fetch;
  if (typeof doFetch !== "function") return null;
  const headers = { Accept: "application/json" };
  const serviceKey = typeof config.consoleTenantLookupKey === "string" ? config.consoleTenantLookupKey.trim() : "";
  if (serviceKey) headers["x-service-key"] = serviceKey;
  let res;
  try {
    res = await doFetch(
      lookupUrl + "?email=" + encodeURIComponent(email),
      { method: "GET", headers: headers }
    );
  } catch (e) {
    return null;
  }
  if (!res) return null;
  if (res.status === 404) return null;
  if (!res.ok) return null;
  let json;
  try {
    json = await res.json();
  } catch (e) {
    return null;
  }
  const tenantId = json && typeof json.tenantId === "string" ? json.tenantId.trim() : "";
  return tenantId || null;
}

// Resolve the tenant for an OAuth callback. Prefers the account hint
// when it is a tenant id (the console passes it when the seller starts
// the flow from the console). Otherwise resolves the owner email via
// the console lookup. Returns the tenant id string or null. Never
// throws.
export async function resolveTenantForCallback(params) {
  const hint = (params.accountHint || "").trim();
  if (hint.startsWith("tnt_")) return hint;
  const resolver = params.resolver || resolveTenantIdByEmail;
  let email = null;
  if (hint.indexOf("@") >= 0) email = hint;
  else if (params.etsyEmail) email = params.etsyEmail;
  if (!email) return null;
  try {
    return await resolver({
      email: email,
      config: params.config,
      fetchFn: params.fetchFn,
    });
  } catch (e) {
    return null;
  }
}

// Write the shop-to-tenant mapping onto the token record as two new
// attributes (Q2): tenant_id and tenant_linked_at. Uses the store's
// update (same DynamoDB table, same partition key). Returns true.
// Throws only when the store update itself throws; the caller decides
// whether a failed write fails the callback (it must not).
export async function linkShopToTenant(params) {
  const now = typeof params.nowSeconds === "number" ? params.nowSeconds : Math.floor(Date.now() / 1000);
  await params.store.update(params.shopId, {
    tenant_id: params.tenantId,
    tenant_linked_at: now,
    updated_at: now,
  });
  return true;
}

// Read the tenant id for a shop from its token record. Returns the
// tenant id string or null when there is no record or no link. Never
// throws. The purchase-check hook uses this to get the tenant id for a
// shop id before screening.
export async function getTenantIdForShop(params) {
  let record = null;
  try {
    record = await params.store.get(params.shopId);
  } catch (e) {
    return null;
  }
  if (!record) return null;
  const tenantId = typeof record.tenant_id === "string" ? record.tenant_id.trim() : "";
  return tenantId || null;
}

// Fields to add to buildTokenRecord so a token record can carry the
// tenant link from creation. Returns {tenant_id, tenant_linked_at}.
export function buildTenantLinkFields(params) {
  const now = typeof params.nowSeconds === "number" ? params.nowSeconds : Math.floor(Date.now() / 1000);
  return {
    tenant_id: params.tenantId || null,
    tenant_linked_at: params.tenantId ? (typeof params.tenantLinkedAt === "number" ? params.tenantLinkedAt : now) : null,
  };
}
