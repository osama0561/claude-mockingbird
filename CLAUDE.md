# CLAUDE.md — claude-mockingbird

Repo-level instructions for Claude Code. The full skill spec lives in
[`SKILL.md`](./SKILL.md); this file is the always-on guardrail.

## Read first

1. `.env` — find the `PROVIDER=` line. That's the active video API.
2. `providers/<active>.json` — read the `capabilities` block before
   promising the user any feature.
3. `SKILL.md` — the workflow and refusal policy.

## Hard rules

- Never run a generation without explicit user approval ("go", "run", "yes").
- Never promise a feature the active provider's capabilities say is `false`.
  Refuse and suggest a different provider in `PROVIDERS.md` instead.
- Never use `referenceImages` and `referenceVideos` together when the
  provider declares them mutually exclusive.
- Never hardcode API keys; always read from `.env`.
- Never hardcode paths; use relative paths from each template folder.
- Never commit or push to GitHub unless the user explicitly asks.

## When a generation fails

- 0 KB output ≈ content moderation. Check `capabilities.moderation_notes`.
- Adjust clothing / wording, retry. Don't switch providers silently.
- If repeated failures: switch from v2v to i2v if both are supported.

## Output discipline

- Auto-version outputs (`v1`, `v2`, …) — never overwrite.
- Always show the user: provider used, filename, file size, credits / cost.
