# claude-mockingbird

Clone winning UGC ads with your own assets, using **any** AI video provider —
Arcads, Dreamina, Runway, Kling, or whatever ships next month.

A mockingbird mimics the song of any bird it hears. This skill mimics the
beat structure of any ad you give it, then renders it through whichever
video API you have configured. Swap providers with one line in `.env`.

> Built on top of [@JasonLeeFinance](https://youtube.com/@JasonLeeFinance)'s
> excellent [claude-arcads](https://github.com/jasonlee-breadcrumb/claude-arcads).
> The reference-analysis logic — the actual hard part — is preserved
> verbatim. claude-mockingbird only generalizes the API layer.

---

## How it works

**You don't write prompts. Claude Code does.**

1. Pick a provider in `.env` (`PROVIDER=arcads` is the default and the only
   one verified end-to-end out of the box — see `PROVIDERS.md`).
2. Find a winning ad (TikTok Ad Library, Meta Ad Library, competitor
   research).
3. Drop the reference video/image + your product assets into a template
   folder.
4. Tell Claude Code: *"Clone this ad with my product."*
5. Claude Code analyzes the reference, checks the active provider's
   capabilities, writes an adapted prompt, and shows it to you.
6. You approve it. Claude Code runs the generation.
7. Video lands in `outputs/` in ~5–10 minutes.

If the provider you've configured can't do something the user asked for
(e.g. real face cloning on Dreamina), the skill **refuses cleanly** and
recommends a different provider instead of silently producing a worse
result. See `SKILL.md` for the contract.

---

## Prerequisites

- [Claude Code](https://claude.ai/code)
- Python 3.8+
- An API key for at least one supported provider — see `PROVIDERS.md`

---

## Setup

```bash
git clone https://github.com/osama0561/claude-mockingbird
cd claude-mockingbird
pip install -r requirements.txt
cp .env.example .env
# Edit .env: set PROVIDER=arcads (or another) and the keys for that provider.
```

Open Claude Code in this folder and you're ready.

---

## The 5 clone templates

| Folder | What it makes | Reference assets you supply |
|---|---|---|
| `01_talking_head/` | Influencer speaks to camera about a product | optional style image |
| `02_product_unboxing/` | Creator opens packaging and reacts | box image + product image |
| `03_faceless_lifestyle/` | Aesthetic shots, no face — hands, feet, lifestyle | wide ref + detail ref + product |
| `04_app_promo/` | Influencer + hard cuts to app screen recording | style image + screen recording |
| `05_extend_and_stitch/` | Extend a 15s clip into 30s with continuous audio | existing `part1.mp4` |

Each template folder has an `assets/` directory you drop files into and a
`generate.py` script Claude Code runs after you approve the prompt.

---

## Switching providers

```bash
# .env
PROVIDER=arcads          # default, verified
ARCADS_KEY=Basic ...
ARCADS_PRODUCT_ID=...

# Or switch (after you fill in the TODOs in the JSON):
# PROVIDER=dreamina
# DREAMINA_ACCESS_KEY=...
# DREAMINA_SECRET_KEY=...

# PROVIDER=runway
# RUNWAY_API_KEY=...
```

The active provider's full spec is in `providers/<name>.json`. The
adapter loads it at runtime — no code changes needed to swap.

See [`PROVIDERS.md`](./PROVIDERS.md) for capabilities, costs, and the list
of which providers are verified vs. still TODO.

---

## Adding a new provider

1. Copy `providers/arcads.json` to `providers/<your-provider>.json`.
2. Fill in `endpoints`, `auth`, `request_template`, `response`, `polling`,
   `upload`, and `capabilities`.
3. Run at least one real generation end-to-end.
4. Flip `"verified": true` and update the table in `PROVIDERS.md`.

If the provider needs request signing or a non-PUT upload, extend
`lib/provider_adapter.py` rather than papering over it in JSON.

---

## Migrating from claude-arcads

See [`MIGRATION.md`](./MIGRATION.md). Short version: clone, copy `.env`,
done.

---

## Important

- Clone this repo into its own standalone folder — not inside another
  project.
- Never commit your `.env` file — it's already in `.gitignore`.
- Outputs are automatically versioned (`v1`, `v2`, …) and never
  overwritten.
- Claude Code writes every prompt — you only approve or adjust.
