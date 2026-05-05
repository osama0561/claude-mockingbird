"""
Backward-compatibility shim for projects migrated from `claude-arcads`.

The original repo exposed a flat `arcads_client` module. claude-mockingbird now
routes everything through `lib.provider_adapter`, but we keep these names
importable so downstream scripts that still say:

    from arcads_client import upload_file, generate_video, poll, download, next_version

continue to work as long as `PROVIDER=arcads` (or unset) in `.env`.
"""

from lib.provider_adapter import (  # noqa: F401
    upload_file,
    generate_video,
    poll,
    download,
    next_version,
    get_ffmpeg,
)
