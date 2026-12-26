// Stripe DV v1 core. Same Stripe rail: same PaymentIntent, cards, payout.
// RelayShield never touches money. Receipt is issued BEFORE confirmation,
// receipt id rides in PaymentIntent metadata, fulfillment is gated on the
// webhook comparing fulfilled quantity to buyer-accepted quantity.
// No secret in this file. Webhook signature verification is injected by the
// caller (Stripe SDK constructEvent with raw body); absent verifier = fail closed.
'use strict';

function fail(msg) { const e = new Error(msg); e.code = 'STRIPE_DV_INVALID'; throw e; }

function validateProposal(p) {
  if (!p || typeof p !== 'object') fail('proposal object required');
  if (!Number.isInteger(p.amount_minor) || p.amount_minor <= 0) fail('amount_minor positive integer required');
  if (!/^[a-z]{3}$/.test(String(p.currency || ''))) fail('currency lowercase ISO required');
  if (!String(p.counterparty || '').trim()) fail('counterparty required');
  if (!(typeof p.accepted_quantity === 'number' && p.accepted_quantity > 0)) fail('accepted_quantity positive number required');
  if (!String(p.unit || '').trim()) fail('unit required, for example seats, kg, licenses');
  if (!String(p.agent_id || '').trim()) fail('agent_id required');
  if (!String(p.tool_name || '').trim() || !String(p.tool_version || '').trim()) fail('tool_name and tool_version required');
  if (!/^[a-f0-9]{64}$/.test(String(p.manifest_hash || ''))) fail('manifest_hash sha256 hex required');
  return true;
}

// Body for the existing production endpoint POST /v1/delegation/receipt
// ($109 bundle, $0.10 standalone). Response field tolerated: receipt_id or id.
function buildReceiptRequest(p) {
  validateProposal(p);
  return {
    agent_id: p.agent_id, tool_name: p.tool_name, tool_version: p.tool_version,
    manifest_hash: p.manifest_hash, amount_minor: p.amount_minor, currency: p.currency,
    counterparty: p.counterparty, accepted_quantity: p.accepted_quantity, unit: p.unit,
    approval_evidence: p.approval_evidence || null,
    expires_at: p.expires_at || null,
  };
}

function receiptIdFrom(response) {
  const id = response && (response.receipt_id || response.id);
  if (!id) fail('receipt response carried no receipt_id, do not confirm payment');
  return String(id);
}

// Stripe metadata: max 50 keys, values max 500 chars. Keep 6 short keys.
function paymentIntentMetadata(receiptId, p) {
  validateProposal(p);
  if (!receiptId) fail('receiptId required before PaymentIntent creation');
  return {
    rs_receipt_id: String(receiptId).slice(0, 500),
    rs_accepted_qty: String(p.accepted_quantity),
    rs_unit: String(p.unit).slice(0, 100),
    rs_amount_minor: String(p.amount_minor),
    rs_currency: p.currency,
    rs_counterparty: String(p.counterparty).slice(0, 200),
  };
}

// Fulfillment gate. Seller "fulfilled" status is not proof of buyer
// acceptance: compare against the accepted quantity bound in the receipt.
function verifyFulfillment(input) {
  const m = (input && input.metadata) || {};
  if (!m.rs_receipt_id) return { decision: 'BLOCK', reason: 'no delegation receipt in metadata' };
  const accepted = Number(m.rs_accepted_qty);
  const fulfilled = Number(input.fulfilled_quantity);
  if (!(accepted > 0) || !(fulfilled >= 0)) return { decision: 'BLOCK', reason: 'quantity missing or invalid' };
  if (fulfilled > accepted) return { decision: 'BLOCK', reason: 'fulfilled quantity exceeds buyer-accepted quantity', accepted_quantity: accepted, fulfilled_quantity: fulfilled };
  if (fulfilled < accepted) return { decision: 'REVIEW', reason: 'partial fulfillment, step up before completing', accepted_quantity: accepted, fulfilled_quantity: fulfilled };
  if (input.amount_received_minor != null && Number(input.amount_received_minor) !== Number(m.rs_amount_minor)) {
    return { decision: 'BLOCK', reason: 'amount received differs from receipt amount' };
  }
  if (input.currency && input.currency !== m.rs_currency) return { decision: 'BLOCK', reason: 'currency differs from receipt' };
  return { decision: 'ALLOW', receipt_id: m.rs_receipt_id, accepted_quantity: accepted, fulfilled_quantity: fulfilled };
}

// Webhook gate skeleton. verifySignature(rawBody, signatureHeader) must be
// Stripe SDK constructEvent bound with the endpoint secret, supplied by the
// merchant backend. Without it, or on any throw, fail closed.
function handleWebhook(rawBody, signatureHeader, verifySignature, fulfilledQuantity) {
  if (typeof verifySignature !== 'function') return { decision: 'BLOCK', reason: 'webhook verifier not configured, fail closed' };
  let event;
  try { event = verifySignature(rawBody, signatureHeader); }
  catch (e) { return { decision: 'BLOCK', reason: 'webhook signature verification failed' }; }
  const obj = event && event.data && event.data.object;
  if (!obj || (event.type !== 'payment_intent.succeeded' && event.type !== 'checkout.session.completed')) {
    return { decision: 'REVIEW', reason: 'event type not a fulfillment trigger: ' + String(event && event.type) };
  }
  return verifyFulfillment({
    metadata: obj.metadata || {},
    fulfilled_quantity: fulfilledQuantity,
    amount_received_minor: obj.amount_received != null ? obj.amount_received : obj.amount_total,
    currency: obj.currency,
  });
}

function disputeExport(receipt, proposal, verdicts, fulfillment) {
  validateProposal(proposal);
  return {
    exported_at: new Date().toISOString(),
    receipt: receipt || null,
    buyer_approved: buildReceiptRequest(proposal),
    screening_verdicts: verdicts || [],
    fulfillment: fulfillment || null,
    note: 'Seller fulfilled status is not proof of buyer acceptance. Accepted quantity, amount, counterparty, agent, tool version and manifest hash were bound before confirmation.',
  };
}

module.exports = { validateProposal, buildReceiptRequest, receiptIdFrom, paymentIntentMetadata, verifyFulfillment, handleWebhook, disputeExport };
