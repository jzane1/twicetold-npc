"""Audit the installed environment against the checked-in pip lock, without NLP."""

from __future__ import annotations

import importlib.metadata
import json
from pathlib import Path
import platform
from urllib.parse import unquote, urlsplit

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name, parse_wheel_filename


def check_versions(text: str, installed: dict[str, str], environment=None) -> int:
    installed = {canonicalize_name(k): v for k, v in installed.items()}
    count = 0
    for line in text.replace("\\\n", " ").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "--")):
            continue
        requirement = Requirement(line.split(" --hash=", 1)[0].strip())
        if requirement.marker and not requirement.marker.evaluate(environment):
            continue
        if requirement.url:
            filename = unquote(urlsplit(requirement.url).path.rsplit("/", 1)[-1])
            _, version, _, _ = parse_wheel_filename(filename)
            expected = str(version)
        else:
            pins = list(requirement.specifier)
            if len(pins) != 1 or pins[0].operator != "==" or "*" in pins[0].version:
                raise RuntimeError(f"Unpinned dependency: {requirement.name}")
            expected = pins[0].version
        actual = installed.get(canonicalize_name(requirement.name))
        if actual != expected:
            raise RuntimeError(
                f"Dependency mismatch: {requirement.name}: expected {expected}, installed {actual}"
            )
        count += 1
    if not count:
        raise RuntimeError("Dependency lock is empty")
    return count


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    count = check_versions(
        (root / "requirements.txt").read_text(encoding="utf-8"),
        {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()},
    )
    from app.nlp_assets import coref_snapshot

    coref_snapshot()
    manifest = json.loads((root / "app/nlp-model.json").read_text())
    print(
        json.dumps(
            {
                "verified_packages": count,
                "python": platform.python_version(),
                "platform": platform.platform(),
                "machine": platform.machine(),
                "coreference_revision": manifest["revision"],
                "verified_model_files": len(manifest["files"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
