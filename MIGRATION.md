# MIGRATION.md — for existing claude-arcads users

claude-mockingbird is a **drop-in superset** of claude-arcads. If you were
already happy with the original repo, the migration is three lines.

---

## TL;DR — three lines

```bash
git clone https://github.com/osama0561/claude-mockingbird
cd claude-mockingbird
cp .env.example .env   # then paste your existing ARCADS_KEY / ARCADS_PRODUCT_ID
```

That's it. `PROVIDER` defaults to `arcads`. Every script in `0X_*/generate.py`
behaves exactly as it did in the original repo.

---

## What's the same

- The five templates: `01_talking_head`, `02_product_unboxing`,
  `03_faceless_lifestyle`, `04_app_promo`, `05_extend_and_stitch`.
- Drop-files-in-`assets/`, edit-prompt, run-`generate.py` workflow.
- Auto-versioning (`v1`, `v2`, …) and the same output layout.
- The Arcads HTTP calls — endpoint paths, headers, body fields, polling
  cadence, upload via presigned PUT — are mapped 1:1 in `providers/arcads.json`
  from the original `arcads_client.py`. No on-wire change.
- The legacy `arcads_client` import path (`from arcads_client import …`)
  still works via a thin shim, in case you have local scripts that imported
  it directly.

## What's new

- A `PROVIDER=` line in `.env` chooses which video API to dispatch to.
- `providers/*.json` describes each provider's endpoints, auth, request
  shape, response shape, polling, and capabilities.
- `lib/provider_adapter.py` is the single dispatcher. It replaces
  `arcads_client.py` as the integration point, but preserves the same
  function names (`upload_file`, `generate_video`, `poll`, `download`,
  `next_version`, `get_ffmpeg`).
- Every template script now prints the active provider on startup and
  enforces a capability check before running, so you can't accidentally
  ask Dreamina for a video-to-video extend (it would have failed silently
  before).
- `PROVIDERS.md` lists supported providers, costs, and known
  limitations. `SKILL.md` tells Claude Code how to pick between them and
  how to refuse cleanly when a provider can't deliver what the user asked
  for.

## What's NOT new (don't expect it yet)

- Dreamina and Runway configs ship with `"verified": false` and explicit
  `__todo` markers. They are documentation of intent, not working
  integrations. Don't set `PROVIDER=dreamina` until you've filled in the
  TODOs and tested at least one real call.

---

## Migrating local edits

If you forked claude-arcads and modified `arcads_client.py`, port your
changes into `lib/provider_adapter.py` (for behavior changes) or
`providers/arcads.json` (for endpoint / field changes). Don't put them in the
shim file `arcads_client.py` — it's only there for backward-compatible
imports.

If you forked one of the `0X_*/generate.py` scripts, your version still
works as long as it imports from `arcads_client`. Optionally replace that
import with the explicit one used by the new templates:

```python
from lib.provider_adapter import (
    upload_file, generate_video, poll, download, next_version,
    cfg, capabilities, require_capability,
)
```

That gives you `cfg()` / `capabilities()` / `require_capability()` for
provider-aware logic.

---

## Rolling back

There is nothing destructive about migrating. The original
`claude-arcads` repo is untouched at
<https://github.com/jasonlee-breadcrumb/claude-arcads>. Delete this folder
and `git clone` the original if you want the old behavior — your `.env` is
compatible in both directions.
