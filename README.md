# totum-skills

Three practical [Agent Skills](https://agentskills.io) for AI agents that
handle verification, approvals, and money. MIT licensed.

| Skill | What it teaches an agent |
| --- | --- |
| [`totum-verify-receipts`](skills/totum-verify-receipts/SKILL.md) | Verify Totum signed audit checkpoints and single receipts with the open-source `totum-verify` CLI. It keeps the two modes' verdicts separate, reports how fresh signed checkpoints are, never presents old checkpoints as live activity, and does not call an operational error tampering. |
| [`content-bound-approvals`](skills/content-bound-approvals/SKILL.md) | Protect outbound actions (emails, invoices, payments, webhooks) with keyed HMAC-SHA256 approval seals. Each seal is bound to the exact approved content and works once. Vendor-neutral. |
| [`unknown-not-zero-money`](skills/unknown-not-zero-money/SKILL.md) | Keep money in exact integer cents and treat missing records as an explicit Unknown, never `0` or `null`. Vendor-neutral. |

The two pattern skills use
[`totum-controls`](https://github.com/Totum-Run-LLC/totum-controls) as a small,
standard-library-only reference implementation in Python. The patterns
themselves apply in any language.

## Install

With the `skills` CLI:

```bash
npx skills add Totum-Run-LLC/totum-skills
```

Or copy by hand. Each skill is a folder that holds a `SKILL.md`. Copy the
folders you want from `skills/` into your agent's skills directory.

## Try offline in five seconds

`skills/totum-verify-receipts/examples/` ships a demo-only Ed25519 public key
(`demo-only-not-production`, not a Totum production key) with one valid receipt
and one tampered receipt. After a one-time install of `totum-verify`, both
verification commands run completely offline:

```bash
# One-time prerequisite (requires network):
pip install totum-verify==0.2.2

# Offline verification checks (no network required):
totum-verify --receipt skills/totum-verify-receipts/examples/valid-receipt.json \
  --keys skills/totum-verify-receipts/examples/demo-pubkey.json --json
totum-verify --receipt skills/totum-verify-receipts/examples/tampered-receipt.json \
  --keys skills/totum-verify-receipts/examples/demo-pubkey.json --json
```

## Validation

`scripts/validate_skills.py` checks the Agent Skills frontmatter rules with a
real YAML parser. It needs [PyYAML](https://pypi.org/project/PyYAML/):

```bash
pip install pyyaml
python scripts/validate_skills.py skills
```

It checks that:

- the frontmatter is valid YAML, with no duplicate keys at any level;
- only allowed fields appear;
- `name` matches its folder, is lowercase with single hyphens, and is at most
  64 characters;
- `description` is a non-empty string of at most 1024 characters;
- `compatibility` is a non-empty string of at most 500 characters;
- `license` and `allowed-tools` are strings, and `metadata` maps strings to
  strings. Values YAML would read as `null`, booleans, numbers or dates are
  rejected, so quote them.

The validator has its own tests (`pip install pytest`, then `pytest -v tests`).
CI runs the tests and the validator on every push and pull request.

These skills have been validated locally against the Agent Skills
specification. They are not certified by any registry or marketplace.

## About Totum

Totum: <https://totum.run>. Machine-readable overview:
<https://totum.run/llms.txt>. Fetch it for current capabilities and status
rather than relying on any copy in this repository.

## License

MIT. See [LICENSE](LICENSE). Security contact: Totum Run LLC
<security@totum.run>.
