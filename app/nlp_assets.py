"""Resolve and verify the exact coreference snapshot used by build and runtime."""

from __future__ import annotations

from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

MANIFEST = Path(__file__).with_name("nlp-model.json")


def verify_snapshot(directory: Path, files: dict[str, str]) -> None:
    for name, expected in files.items():
        path = directory / name
        if Path(name).name != name or not path.is_file():
            raise RuntimeError(f"Required coreference asset missing: {name}")
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise RuntimeError(f"Coreference asset checksum mismatch: {name}")


@lru_cache(maxsize=1)
def coref_snapshot() -> str:
    from huggingface_hub import snapshot_download
    from huggingface_hub.constants import HF_HUB_OFFLINE

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not re.fullmatch(r"[a-f0-9]{40}", manifest["revision"]):
        raise RuntimeError("Coreference revision must be an immutable commit SHA")
    directory = snapshot_download(
        repo_id=manifest["repository"],
        revision=manifest["revision"],
        allow_patterns=list(manifest["files"]),
        local_files_only=HF_HUB_OFFLINE,
        token=False,
    )
    verify_snapshot(Path(directory), manifest["files"])
    return directory


if __name__ == "__main__":
    print(coref_snapshot())
