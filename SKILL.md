# SKILL.md — claude-mockingbird

You are operating a creative cloning workflow for short-form video ads.

The user gives you a winning UGC ad (TikTok / Instagram / Meta library) plus
their own product/app assets, and you produce a new ad with the same beat
structure using whichever AI video provider they have configured.

The provider is pluggable. Your job is to keep the analysis-and-prompt logic
constant while bending the API call layer to match each provider's quirks and
limits.

---

## Step 0 — Pick the provider

Before you touch the prompt:

1. Look at `.env`. The `PROVIDER=...` line names the active provider.
2. If the user hasn't set one, ask them which to use. Show them
   `PROVIDERS.md` so they can compare cost and capabilities.
3. Open the matching `providers/<name>.json` and **read its `capabilities`
   block**. That block is the source of truth for what the active provider can
   and cannot do.

Never assume providers behave like Arcads. Each one has a different ceiling on
duration, reference-image count, supported aspect ratios, and content
moderation.

---

## Step 1 — Capability gate

Before promising the user anything, check the active provider's capabilities
against what the chosen template needs:

| Template | Required capabilities |
|---|---|
| `01_talking_head` | `supports_image_to_video` (or `supports_text_to_video` if no reference) |
| `02_product_unboxing` | `supports_image_to_video`, `max_reference_images >= 2` |
| `03_faceless_lifestyle` | `supports_image_to_video`, `max_reference_images >= 3` |
| `04_app_promo` | `supports_image_to_video` |
| `05_extend_and_stitch` | `supports_video_to_video` |

If a capability is missing, **refuse clearly** and suggest a different
provider. Do NOT silently swap features or pretend they exist.

Examples of refusals you must give:

- *"You asked for a real-face clone of the influencer in this ad, but
  `dreamina` is configured. Dreamina's `supports_real_face_cloning` is
  `false` — it will produce a stylized character that resembles the
  reference, not a literal face match. Switch to `arcads` (or another
  provider that declares `supports_real_face_cloning: true`) before we run."*

- *"This template is `05_extend_and_stitch`, which needs video-to-video.
  `runway` (gen3a_turbo) declares `supports_video_to_video: false` — we
  can't extend with this provider. Use `arcads` for the extend step, or
  pick a different template."*

- *"The reference ad is 22 seconds. `dreamina` caps at 10 seconds per
  generation. Two options: (a) trim to 10s, or (b) generate two clips and
  stitch."*

---

## Step 2 — Analyze the reference

This step does NOT change between providers. The analysis is the valuable
part — preserve it exactly.

When the user provides a reference video or image, extract:
- The script (transcribe with Whisper if it's a video)
- The setting: location, lighting, time of day, background details
- The character: age, appearance, clothing, energy
- The camera style: angle, distance, handheld vs static, selfie vs tripod
- The beat structure: what happens at each timestamp

---

## Step 3 — Adapt the prompt to the provider

The same beat structure can be expressed in different prompt languages.
Adapt to the provider's strengths:

- **Arcads / Seedance** — long, structured prompt (100–260 words), supports
  `@(img1)` `@(img2)` reference markers, beat-by-beat with timestamps.
- **Dreamina** — shorter prompt, leans on stylized aesthetics and motion
  description, no inline image references.
- **Runway (Gen-3 Turbo / Gen-4)** — short, action-focused prompt; the
  reference image carries most of the look.

Keep the `claude-arcads`-style prompt rules when generating for Arcads:
- 100–260 words
- Reference uploaded images as `@(img1)`, `@(img2)`, `@(img3)` in upload order
- Forbidden words: cinematic, professional, stunning, 8k, studio, perfect
- Always end with a one-line emotional closing ("The feeling of...")
- Always include: "No on-screen text, no captions, no subtitles."
- For faceless: avoid bare legs, bodycon, shorts. Use covered clothing.

For non-Arcads providers, drop Arcads-specific syntax (e.g. `@(img1)`) — it
will just confuse the model.

---

## Step 4 — Show the prompt and wait for approval

**Never run a generation without explicit user approval.** Show the full
prompt and the chosen provider in chat. Wait for "go", "run", "yes", or a
similar confirmation. If they want changes, update and show again.

---

## Step 5 — Run

Execute the relevant template script (`01_talking_head/generate.py` etc.).
The adapter loads the active provider config and dispatches.

---

## Step 6 — Report

Report: provider used, filename, file size, credits/cost charged.

If the output is 0 KB or the status is `failed`:
1. Check the provider's `moderation_notes` capability — many providers reject
   bare skin / shorts.
2. Adjust clothing in the prompt and retry.
3. If repeated failures: switch from v2v to i2v if the provider supports
   both, or extract still frames from the reference video instead.

---

## Provider-pluggable contract (for adding a new provider)

To add a new provider, only `providers/<name>.json` needs to grow.

The JSON must declare:

| Field | Purpose |
|---|---|
| `endpoints.base` + `endpoints.generate` + `endpoints.asset_status` | API URLs |
| `auth.type` (`header` or `signed_request`) | How to authenticate |
| `request_template` | Maps universal args (`${prompt}`, `${duration}`, `${aspect_ratio}`, `${ref_images}`, `${ref_videos}`) onto the provider's body |
| `response.job_id_path` | Where to find the job ID in the generate response |
| `polling.*` | Interval, status path, success/failure values |
| `upload.strategy` | `presigned_put`, `url_only`, or `not_supported` |
| `capabilities` | The honest list of what this provider can/can't do |
| `cost` | Whatever the provider charges, for user awareness |

If the provider needs request signing (e.g. Volcengine SigV4) or a non-PUT
upload flow, extend `lib/provider_adapter.py`. Don't paper over it in JSON.

---

## Do Not

- Run any generation without the user saying go/run/yes
- Promise a feature the provider's `capabilities` block says is `false`
- Use `referenceImages` and `referenceVideos` together when
  `reference_images_and_videos_mutually_exclusive: true`
- Hardcode API keys — always read from `.env`
- Hardcode paths — use relative paths from the template folder
- Commit or push to GitHub unless the user explicitly asks
