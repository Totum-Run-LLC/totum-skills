# Offline demo receipts (demo-only key)

These static fixtures let any agent or developer test `totum-verify` offline in
five seconds with zero network calls.

- `demo-pubkey.json`: a standalone demo-only Ed25519 public key
  (`kid: "demo-only-not-production"`). Its private key was discarded after
  signing these sample files. **This is not a Totum production key.**
- `valid-receipt.json`: an intact sample receipt signed with the demo key.
- `tampered-receipt.json`: the exact same receipt with one edit in the payload
  (`15%` changed to `35%`).

## Run offline

```bash
# One-time prerequisite (requires network):
pip install totum-verify==0.2.2

# Offline checks (no network required):
# Passes (exit 0, ok: true, signature_state: "verified")
totum-verify --receipt valid-receipt.json --keys demo-pubkey.json --json

# Fails (exit 1, ok: false, payload_hash_ok: false, signature_state: "invalid")
totum-verify --receipt tampered-receipt.json --keys demo-pubkey.json --json
```
