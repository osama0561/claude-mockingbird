# PROVIDERS.md

Every provider in `providers/*.json` is summarized here. The `capabilities`
block in each JSON file is the source of truth — this page is the human-
readable cheat sheet.

A provider is **verified** only if at least one real generation has succeeded
end-to-end with this adapter. Unverified providers ship with TODO markers and
should be treated as drafts until someone with API access confirms the call
shape.

---

## Quick comparison

| Provider | Verified | T2V | I2V | V2V | Real face clone | Max duration | Multi-ref images | Cost (per second) |
|---|---|---|---|---|---|---|---|---|
| `arcads` | ✅ yes | ✅ | ✅ | ✅ | ✅ | 15s | up to 4 | 48 cr i2v / 80 cr v2v |
| `dreamina` | ❌ no — TODO | ✅ | ✅ | ❌ | ❌ | 10s | 1 | TODO |
| `runway` | ❌ no — TODO | ❌ | ✅ | ❌ | ❌ (best-effort resemblance) | 10s | 1 | TODO |

---

## arcads — Arcads (Seedance 2.0)

- **Status:** verified. Behavior is byte-equivalent to the upstream
  `claude-arcads` repo's `arcads_client.py`.
- **API:** `https://external-api.arcads.ai`
- **Auth:** `Authorization` header set to the literal value of `ARCADS_KEY`
  (Arcads issues keys that already include the `Basic ` prefix).
- **Env required:** `ARCADS_KEY`, `ARCADS_PRODUCT_ID`
- **Strengths:** real face cloning, long structured prompts, reference images
  AND reference videos (mutually exclusive per call), v2v for character
  continuity in extend-and-stitch.
- **Watch out for:** content moderation rejects bare legs, shorts, bodycon
  clothing. Use covered clothing in faceless prompts. 0 KB output usually
  means moderation, not infrastructure failure.
- **Cost:** 48 credits/sec for image-to-video, 80 credits/sec for
  video-to-video.

## dreamina — Dreamina (ByteDance / Jimeng AI)

- **Status:** **NOT verified.** Endpoint paths and parameter names in
  `providers/dreamina.json` are placeholders pulled from the public product
  page and must be checked against the official Volcengine docs before use.
- **Auth:** Volcengine SigV4-style request signing. The current adapter
  does NOT implement signed requests — see the TODO in the JSON.
- **Strengths:** stylized aesthetic motion, strong on dreamy / lifestyle
  looks.
- **Limitations:** no real-face cloning (resemblance only), no v2v, single
  reference image, ~10s clip ceiling.
- **Cost:** TODO — fill in once the official price list is confirmed.

## runway — Runway (Gen-3 Alpha Turbo / Gen-4)

- **Status:** **NOT verified.** Field shape in `providers/runway.json`
  matches the publicly documented Developer API but should be re-checked
  against the live docs before shipping.
- **API:** `https://api.dev.runwayml.com`
- **Auth:** `Authorization: Bearer ${RUNWAY_API_KEY}` plus an
  `X-Runway-Version` header.
- **Env required:** `RUNWAY_API_KEY`
- **Strengths:** clean, fluid motion; strong subject coherence from a single
  reference image.
- **Limitations:** no pure text-to-video on the Developer API (image is
  required), no v2v through this endpoint, single reference image, fixed
  aspect ratio strings (`1280:768` etc. — adapter must map our `9:16` /
  `16:9` to those before sending).
- **Cost:** TODO — Runway sells credits monthly; per-second cost varies by
  model.

---

## Adding a new provider

1. Copy `providers/arcads.json` to `providers/<your-provider>.json`.
2. Replace `endpoints`, `auth`, `request_template`, `response`, `polling`,
   `upload`.
3. Fill in the `capabilities` block honestly. If you don't know whether
   something is supported, mark it `false` and add a `_note` field.
4. Run at least one real generation end-to-end. Only then flip
   `"verified": true` and update this file's table.
5. If the provider needs request signing, a non-PUT upload flow, or any
   other behavior not in `lib/provider_adapter.py`, extend the adapter.
   Don't paper over it in JSON.

---

## Refusal policy

When the active provider's `capabilities` say a feature is `false` and the
user asks for it, the skill MUST refuse and recommend a different provider.
Silent fallbacks (e.g. swapping a face clone for a stylized lookalike without
telling the user) are forbidden.
