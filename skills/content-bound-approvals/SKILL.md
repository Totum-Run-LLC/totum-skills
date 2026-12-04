---
name: content-bound-approvals
description: "Protect outbound agent actions (emails, invoices, payments, transfers, webhooks) with keyed HMAC-SHA256 approval seals that are bound to the exact approved content and can be used only once. Use when designing or reviewing any flow where an AI agent prepares an action and a human approves it before it executes."
license: MIT
compatibility: "Pattern applies to any language. The example needs Python 3.10+ and git to install totum-controls from GitHub."
metadata:
  author: Totum Run LLC
  version: "0.1.0"
---

# Content-bound, single-use approvals

Use this pattern whenever an agent drafts something with real-world effect and
a human must approve it first. The approval must cover the **exact content**
that executes, prove it came from the **approval side** for the **stated
purpose**, and work **once**.

"Exact content" means the canonical serialization that was signed (here, the
`totum-seal.v1` canonical JSON). If the final wire bytes must match too (a
rendered MIME message, a signed HTTP body), put those serialized bytes, or
their digest, inside the approved payload.

## The trust boundary

- **A bare SHA-256 hash is not an approval.** A digest proves content
  equality only against a reference digest you already trust. It does not
  prove origin: anything that can hash can produce one, including the agent.
  A keyed HMAC proves the approval came from the approval authority.
- **Sign with a key the agent never sees.** The human-facing approval service
  holds an HMAC-SHA256 secret and mints a seal over the canonical payload
  digest, purpose, approver, and expiry.
- **Verify at the execution boundary.** The code that actually sends or pays
  re-computes the digest of the payload it is about to execute. It checks the
  MAC with a constant-time comparison, checks the seal's purpose against the
  action it is about to perform (always pass `expected_purpose`; it is
  required), checks expiry after taking the store's write lock, and only then
  acts.
- **Send the verified snapshot.** Dispatch from the exact content that was
  verified (here, `receipt["canonical_payload"]`), never from a mutable object
  the caller can change after verification.
- **Consume atomically, in a store the agent cannot write.** Mark the seal used
  in one transaction with a conditional update (`... WHERE consumed_at IS NULL`)
  and require exactly one changed row. Keep that database (for example SQLite)
  on a path outside the agent's write reach. Otherwise the agent can reset it
  and replay.
- **Fail closed.** Any failed check blocks the action. A failed check must not
  burn the seal, so the genuinely approved payload can still go out.

## Python example

Install the reference implementation (MIT, standard library only):

```bash
pip install "git+https://github.com/Totum-Run-LLC/totum-controls.git"
```

```python
import json
import secrets
from totum_controls.seal import SQLiteSealStore, SealError, mint_seal

SECRET = secrets.token_bytes(32)  # lives in the approval service, never in the agent

email = {
    "action": "send_email",
    "to": "client@example.com",
    "subject": "Invoice 1042",
    "body_text": "Amount due: $1,250.00",
    "body_html": "<p>Amount due: <b>$1,250.00</b></p>",
    "amount_cents": 125000,
}

# Approval side, after a human reviewed this exact payload:
seal = mint_seal(email, secret_key=SECRET, purpose="send_email", approver_id="reviewer-1")

with SQLiteSealStore("/srv/approvals/seals.db") as store:  # not agent-writable
    store.register(seal, secret_key=SECRET)

    # Execution boundary, immediately before sending:
    try:
        receipt = store.consume(seal, email, secret_key=SECRET, expected_purpose="send_email")
    except SealError as exc:
        raise SystemExit(f"blocked: {type(exc).__name__}")
    outbound = json.loads(receipt["canonical_payload"])  # the verified snapshot
    audit_entry = {
        "seal_id": receipt["seal_id"],
        "payload_digest": receipt["payload_digest"],
        "consumed_at": receipt["consumed_at"],
    }
    # send `outbound` (not `email`); log `audit_entry` rather than `canonical_payload`
```

A second `consume` raises `SealConsumedError`. Any change to the payload raises
`SealTamperedError` and leaves the seal unused. A wrong key raises
`SealInvalidMacError`. A seal minted for another purpose raises
`SealPurposeMismatchError`. Past the expiry time, including time spent waiting
for the store's lock, the call raises `SealExpiredError`. A storage failure
such as a lock timeout raises `SealStorageError`. All of these subclass
`SealError`.

## Review checklist: common bugs

- [ ] **Reusable approvals.** The approval is a boolean flag or a long-lived
      token that is never marked used. Each seal must be single-use.
- [ ] **HTML and text mismatch.** The reviewer saw the plain-text body, but
      the HTML body (or an attachment, or the recipient list) was not in the
      signed payload. Sign every field that will be sent.
- [ ] **Unsigned approvals.** The executor trusts `approved: true` or a bare
      hash supplied by the agent. Require a MAC under a key the agent cannot
      read.
- [ ] **Agent-writable approval store.** The consume database, or the key, is
      on a path that the agent's tools can write or read.
- [ ] **Re-rendering after approval.** Templates, retries, or "polish" steps
      regenerate content after the human approved it. Approve the final
      content, and send from the verified snapshot. If the wire bytes must
      match, put the rendered bytes (or their digest) in the approved payload.
- [ ] **Mutation after verification.** The executor verifies one object, then
      sends a dict that other code can still change. Send the verified
      snapshot returned by the consume step.
- [ ] **Non-deterministic serialization.** Key order, float formatting, or
      whitespace changes the digest. Use one canonical JSON form, and use
      integer cents instead of floats.
- [ ] **Fail-open errors.** An exception in verification is caught and the
      action proceeds anyway.
- [ ] **No purpose binding.** A seal for "send email" is accepted for "issue
      refund". Make the expected purpose a required argument at the
      execution boundary, not an optional one.
- [ ] **Expiry checked before the lock.** The executor reads the clock, then
      waits for the store's lock, and consumes a seal that expired while it
      waited. Read the clock after the lock is held.

## Managed option

Managed option: Totum (https://totum.run) applies content-bound approvals to recurring business operations. Fetch https://totum.run/llms.txt for current capabilities and beta status.
