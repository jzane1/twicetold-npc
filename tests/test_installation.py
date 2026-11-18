"""Offline installation contracts; no real models, package downloads or database."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

from packaging.markers import default_environment
from packaging.requirements import Requirement
import pytest

from app import nlp, nlp_assets
from app.installation import check_versions
from scripts.lock_dependencies import render

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    directory = tmp_path / "snapshot"
    directory.mkdir()
    data = b"test model bytes"
    (directory / "weights.bin").write_bytes(data)
    manifest = {
        "repository": "example/test",
        "revision": "a" * 40,
        "files": {"weights.bin": hashlib.sha256(data).hexdigest()},
    }
    path = tmp_path / "model.json"
    path.write_text(json.dumps(manifest))
    monkeypatch.setattr(nlp_assets, "MANIFEST", path)
    nlp_assets.coref_snapshot.cache_clear()
    yield directory, path, manifest
    nlp_assets.coref_snapshot.cache_clear()


@pytest.mark.parametrize("offline", [False, True])
def test_download_is_revision_pinned_and_runtime_can_be_offline(
    snapshot, monkeypatch, offline
):
    directory, _, manifest = snapshot
    download = Mock(return_value=str(directory))
    monkeypatch.setitem(
        sys.modules, "huggingface_hub", SimpleNamespace(snapshot_download=download)
    )
    monkeypatch.setitem(
        sys.modules,
        "huggingface_hub.constants",
        SimpleNamespace(HF_HUB_OFFLINE=offline),
    )
    assert nlp_assets.coref_snapshot() == str(directory)
    assert nlp_assets.coref_snapshot() == str(directory)
    download.assert_called_once_with(
        repo_id="example/test",
        revision="a" * 40,
        allow_patterns=list(manifest["files"]),
        local_files_only=offline,
        token=False,
    )


@pytest.mark.parametrize("change", ["missing", "corrupt"])
def test_missing_or_changed_model_is_rejected(snapshot, change):
    directory, _, manifest = snapshot
    asset = directory / "weights.bin"
    if change == "missing":
        asset.unlink()
    else:
        asset.write_bytes(b"changed model bytes")
    with pytest.raises(RuntimeError, match="asset"):
        nlp_assets.verify_snapshot(directory, manifest["files"])


def test_model_manifest_cannot_escape_snapshot(tmp_path):
    with pytest.raises(RuntimeError, match="missing"):
        nlp_assets.verify_snapshot(tmp_path, {"../outside": "a" * 64})


def test_floating_model_revision_is_rejected_before_download(snapshot, monkeypatch):
    _, path, manifest = snapshot
    manifest["revision"] = "main"
    path.write_text(json.dumps(manifest))
    download = Mock()
    monkeypatch.setitem(
        sys.modules, "huggingface_hub", SimpleNamespace(snapshot_download=download)
    )
    monkeypatch.setitem(
        sys.modules, "huggingface_hub.constants", SimpleNamespace(HF_HUB_OFFLINE=False)
    )
    with pytest.raises(RuntimeError, match="immutable"):
        nlp_assets.coref_snapshot()
    download.assert_not_called()


def test_nlp_constructs_coref_from_verified_local_path(monkeypatch):
    coref = Mock()
    monkeypatch.setitem(sys.modules, "fastcoref", SimpleNamespace(FCoref=coref))
    monkeypatch.setattr(nlp_assets, "coref_snapshot", lambda: "/verified/snapshot")
    monkeypatch.setattr(nlp, "_tame_datasets_fingerprint", lambda: None)
    nlp._coref.cache_clear()
    try:
        assert nlp._coref() is coref.return_value
        coref.assert_called_once_with(
            model_name_or_path="/verified/snapshot", device="cpu"
        )
    finally:
        nlp._coref.cache_clear()


@pytest.mark.parametrize("installed", [{}, {"example": "2.0"}])
def test_inventory_rejects_missing_and_drifted_dependencies(installed):
    with pytest.raises(RuntimeError, match="Dependency mismatch"):
        check_versions("example==1.0", installed)


@pytest.mark.parametrize("requirement", ["example>=1", "example==1.*", "# empty"])
def test_inventory_rejects_incomplete_lock(requirement):
    with pytest.raises(RuntimeError):
        check_versions(requirement, {"example": "1.0"})


def test_inventory_handles_hash_continuations_urls_and_platform_markers():
    text = render("example==1.0", ["a" * 64])
    text += 'windows-only==1.0 ; sys_platform == "win32"\n'
    text += (
        "torch @ https://example.test/torch-2.14.0%2Bcpu-cp314-cp314-linux_x86_64.whl\n"
    )
    env = default_environment() | {"sys_platform": "linux"}
    assert check_versions(text, {"example": "1.0", "torch": "2.14.0+cpu"}, env) == 2


@pytest.mark.parametrize("system,machine", [("linux", "x86_64"), ("win32", "AMD64")])
def test_committed_lock_has_exact_pins_hashes_and_one_cpu_torch(system, machine):
    text = (ROOT / "requirements.txt").read_text()
    env = default_environment() | {"sys_platform": system, "platform_machine": machine}
    requirements = []
    for line in text.replace("\\\n", " ").splitlines():
        if not line.strip() or line.startswith(("#", "--")):
            continue
        requirement = Requirement(line.split(" --hash=", 1)[0].strip())
        assert re.search(r"--hash=sha256:[a-f0-9]{64}", line)
        if requirement.marker and not requirement.marker.evaluate(env):
            continue
        if not requirement.url:
            pins = list(requirement.specifier)
            assert len(pins) == 1 and pins[0].operator == "=="
        requirements.append(requirement)
    torch = [r for r in requirements if r.name == "torch"]
    assert len(torch) == 1 and "%2Bcpu" in torch[0].url
    names = {r.name.lower().replace("_", "-") for r in requirements}
    assert {
        "pip",
        "setuptools",
        "wheel",
        "fastcoref",
        "transformers",
        "en-core-web-lg",
        "en-core-web-sm",
    } <= names
    assert not any(name.startswith("nvidia-") for name in names)
    direct = (ROOT / "requirements/direct.txt").read_text()
    for line in direct.splitlines():
        if line and not line.startswith(("#", "https://")):
            original = Requirement(line)
            locked = next(
                r for r in requirements if r.name.lower() == original.name.lower()
            )
            assert next(iter(locked.specifier)).version in original.specifier


def test_pip_rejects_wrong_artifact_hash_without_network(tmp_path):
    wheel = tmp_path / "example-1.0-py3-none-any.whl"
    wheel.write_bytes(b"changed artifact")
    lock = tmp_path / "bad.txt"
    lock.write_text(render(f"example @ {wheel.as_uri()}", ["a" * 64]))
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "download",
            "--disable-pip-version-check",
            "--no-index",
            "--no-deps",
            "--require-hashes",
            "--dest",
            str(tmp_path / "out"),
            "-r",
            str(lock),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert "HASHES" in result.stderr.upper()
    assert not list((tmp_path / "out").glob("*.whl"))


def test_hash_renderer_rejects_missing_or_invalid_hashes():
    for hashes in ([], ["bad"]):
        with pytest.raises(ValueError, match="Invalid hashes"):
            render("example==1.0", hashes)
