"""
Universal AI-video provider adapter for claude-mockingbird.

The adapter loads a JSON file from `providers/<name>.json` and exposes a small,
provider-agnostic surface that the template scripts can call:

    upload_file(filepath, file_type)       -> remote handle (str)
    generate_video(prompt, duration, ...)  -> (job_id, credits_or_None)
    poll(job_id, label)                    -> normalized response dict
    download(asset_data, dest)             -> bool
    next_version(folder, prefix)           -> int
    get_ffmpeg()                           -> path to ffmpeg binary
    capabilities()                         -> dict of provider capabilities
    require_capability(key, human_label)   -> raises if the active provider can't do it

The `arcads` provider is mapped 1:1 from the upstream `arcads_client.py`, so any
existing template script keeps working unchanged.

For new providers, only the JSON config needs to grow. Auth styles or upload
strategies that aren't covered by the generic dispatcher (e.g. Volcengine
SigV4) should add a small handler in this file rather than living in the JSON.
"""

import json
import os
import re
import subprocess
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

PROVIDERS_DIR = Path(__file__).resolve().parent.parent / "providers"


# ─── config loading ────────────────────────────────────────────────────────

def _active_provider_name():
    return os.getenv("PROVIDER", "arcads").strip().lower()


def load_provider(name=None):
    name = name or _active_provider_name()
    path = PROVIDERS_DIR / f"{name}.json"
    if not path.exists():
        available = sorted(p.stem for p in PROVIDERS_DIR.glob("*.json"))
        raise FileNotFoundError(
            f"Unknown provider '{name}'. Available providers: {', '.join(available) or '(none)'}"
        )
    with open(path) as f:
        cfg = json.load(f)
    _check_required_env(cfg)
    return cfg


def _check_required_env(cfg):
    required = cfg.get("auth", {}).get("env_required", [])
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise EnvironmentError(
            f"Provider '{cfg['name']}' requires these env vars in .env: {', '.join(missing)}"
        )


# ─── tiny template language ────────────────────────────────────────────────
# Supports two shapes:
#   ${var}            – substitute from the runtime args dict
#   ${env:VAR_NAME}   – substitute from os.environ

_TEMPLATE_RE = re.compile(r"\$\{(env:)?([A-Za-z_][A-Za-z0-9_]*)\}")


def _render(value, args):
    if isinstance(value, str):
        def sub(m):
            is_env, key = m.group(1), m.group(2)
            if is_env:
                return os.getenv(key, "")
            v = args.get(key, "")
            return v if isinstance(v, str) else json.dumps(v)
        # If the whole value is one ${...} placeholder and the arg is non-string,
        # return the raw object (so lists/numbers survive instead of becoming JSON strings).
        m = _TEMPLATE_RE.fullmatch(value)
        if m and not m.group(1):
            return args.get(m.group(2), "")
        return _TEMPLATE_RE.sub(sub, value)
    if isinstance(value, dict):
        return {k: _render(v, args) for k, v in value.items()}
    if isinstance(value, list):
        return [_render(v, args) for v in value]
    return value


def _build_request_body(cfg, args):
    template = dict(cfg.get("request_template", {}))
    conditional = template.pop("__conditional", {})
    body = _render(template, args)
    for field, rule in conditional.items():
        flag = rule.get("when")
        if args.get(flag):
            body[field] = _render(rule["value"], args)
    return body


def _get_path(obj, dotted):
    """Walk dotted/bracketed paths like 'data.creditsCharged' or 'output[0]'."""
    if dotted is None:
        return None
    cur = obj
    for token in re.findall(r"[^.\[\]]+|\[\d+\]", dotted):
        if cur is None:
            return None
        if token.startswith("["):
            cur = cur[int(token[1:-1])]
        else:
            cur = cur.get(token) if isinstance(cur, dict) else None
    return cur


# ─── auth + URL helpers ────────────────────────────────────────────────────

def _build_headers(cfg):
    headers = dict(cfg.get("default_headers", {}))
    auth = cfg.get("auth", {})
    if auth.get("type") == "header":
        headers[auth["header_name"]] = _render(auth["value_template"], {})
    elif auth.get("type") == "signed_request":
        raise NotImplementedError(
            f"Provider '{cfg['name']}' uses signed_request auth which the adapter "
            "does not yet implement. Extend provider_adapter.py before using it."
        )
    return headers


def _full_url(cfg, endpoint, args=None):
    base = cfg["endpoints"]["base"].rstrip("/")
    path = endpoint["path"]
    if args:
        path = _render(path, args)
    return base + path


# ─── public API used by template scripts ───────────────────────────────────

_CONFIG = None


def cfg():
    global _CONFIG
    if _CONFIG is None:
        _CONFIG = load_provider()
    return _CONFIG


def capabilities():
    return cfg().get("capabilities", {})


def require_capability(key, human_label=None):
    """Raise SystemExit with a clear message if the active provider can't do this.

    The skill's contract is: refuse early and loudly when the user asks for
    something the active provider can't deliver, never silently swap or fake it.
    """
    caps = capabilities()
    if not caps.get(key):
        provider = cfg()["display_name"]
        label = human_label or key
        msg = (
            f"\n[mockingbird] Provider '{provider}' does not support {label}.\n"
            f"  Capability key: {key}\n"
            f"  Pick a different provider in .env (PROVIDER=...) and re-run.\n"
        )
        raise SystemExit(msg)


def upload_file(filepath, file_type):
    c = cfg()
    upload = c.get("upload", {})
    strategy = upload.get("strategy")

    if strategy == "presigned_put":
        ep = c["endpoints"]["presigned_upload"]
        body = _render(ep.get("json_body", {}), {"file_type": file_type})
        r = requests.post(_full_url(c, ep), headers=_build_headers(c), json=body)
        data = r.json()
        presigned = _get_path(data, upload["presigned_url_path"])
        with open(filepath, "rb") as f:
            put_headers = _render(upload.get("put_headers", {}), {"file_type": file_type})
            requests.put(presigned, data=f, headers=put_headers)
        return _get_path(data, upload["uploaded_path_path"])

    if strategy == "url_only":
        raise NotImplementedError(
            f"Provider '{c['name']}' expects reference media as a public URL. "
            "Pass an https:// URL through the `ref_images` arg directly, or extend "
            "the adapter to host the file first."
        )

    if strategy == "not_supported":
        raise NotImplementedError(
            f"Provider '{c['name']}' does not accept file uploads via this adapter. "
            "Read providers/" + c["name"] + ".json for the TODOs and add support."
        )

    raise ValueError(f"Unknown upload strategy: {strategy!r}")


def generate_video(prompt, duration, ref_images=None, ref_videos=None,
                   aspect_ratio="9:16", resolution="720p"):
    c = cfg()
    caps = c.get("capabilities", {})

    if (ref_images and ref_videos
            and caps.get("reference_images_and_videos_mutually_exclusive")):
        raise ValueError(
            f"{c['display_name']}: reference images and videos are mutually exclusive. "
            "Pass one or the other, not both."
        )
    if ref_videos and not caps.get("supports_reference_videos"):
        raise ValueError(f"{c['display_name']} does not support reference videos.")
    if ref_images and not caps.get("supports_reference_images"):
        raise ValueError(f"{c['display_name']} does not support reference images.")

    args = {
        "prompt": prompt,
        "duration": duration,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "ref_images": ref_images or [],
        "ref_videos": ref_videos or [],
        # Convenience for providers that take a single URL
        "ref_image_url": (ref_images[0] if ref_images else ""),
    }

    payload = _build_request_body(c, args)
    ep = c["endpoints"]["generate"]
    r = requests.post(_full_url(c, ep), headers=_build_headers(c), json=payload)
    data = r.json()

    job_id = _get_path(data, c["response"]["job_id_path"])
    credits = _get_path(data, c["response"].get("credits_path"))
    print(f"  Job ID: {job_id} | Credits: {credits if credits is not None else '?'}",
          flush=True)
    return job_id, (credits if credits is not None else "?")


def poll(job_id, label="Generating"):
    c = cfg()
    poll_cfg = c.get("polling", {})
    if not poll_cfg.get("enabled"):
        raise NotImplementedError(f"{c['display_name']} polling not configured.")

    interval = poll_cfg.get("interval_seconds", 30)
    success = poll_cfg["success_status"]
    failures = set(poll_cfg.get("failure_statuses", ["failed"]))
    status_path = poll_cfg["status_path"]
    url_path = poll_cfg.get("video_url_path", "url")

    ep = c["endpoints"]["asset_status"]
    while True:
        time.sleep(interval)
        r = requests.get(_full_url(c, ep, {"job_id": job_id}), headers=_build_headers(c))
        data = r.json()
        status = _get_path(data, status_path) or "?"
        print(f"  {time.strftime('%H:%M:%S')} {label}: {status}", flush=True)
        if status == success or status in failures:
            return {
                "status": status,
                "url": _get_path(data, url_path) or "",
                "raw": data,
            }


def download(asset_data, dest):
    url = (asset_data or {}).get("url", "")
    if not url:
        print("  No URL in response.")
        return False
    r = requests.get(url, stream=True)
    with open(dest, "wb") as f:
        for chunk in r.iter_content(chunk_size=8192):
            f.write(chunk)
    print(f"  Saved: {dest} ({os.path.getsize(dest) // 1024}KB)", flush=True)
    return True


def next_version(folder, prefix):
    existing = [f for f in os.listdir(folder)
                if f.startswith(prefix) and f.endswith(".mp4")]
    return len(existing) + 1


def get_ffmpeg():
    return subprocess.run(
        ["python3", "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
        capture_output=True, text=True,
    ).stdout.strip()
