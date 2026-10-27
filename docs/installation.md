# Reproduce an installation

[All guides](README.md) | [First-run demo](first-run.md) | [Setup](SETUP.md) | [Verification](verification.md)

The Compose path builds from source using a fixed Python base image, fixed Postgres/pgvector
image, complete Python dependency pins and artifact hashes, and a fixed coreference-model
revision with file checksums. No prebuilt service image is distributed.

## Supported target

| Path | Target | Verification boundary |
| --- | --- | --- |
| Compose | Linux/amd64 CPU containers | Canonical backend target; full verification runs on Ubuntu CI and locally with Docker Desktop |
| Host development | CPython 3.14, Windows AMD64 or Linux x86_64 | Same dependency lock, CPU wheels and model snapshot; Windows CI installs from scratch and warms NLP offline |
| macOS / ARM hosts | The Compose files explicitly request Linux/amd64 | Requires Docker's amd64 emulation on ARM; native ARM/macOS Python dependencies are not covered by this lock |

There is no native ARM or macOS validation claim. A passing Linux container test does not
establish native Apple Silicon compatibility or performance. Python 3.13, free-threaded 3.14,
GPU wheels and other architectures are outside this lock. The Python application example still
needs only its separate `examples\requirements.txt`; it does not need the backend stack.

## What is fixed

- [requirements.txt](../requirements.txt) pins the complete backend dependency set and requires
  SHA-256 verification of downloaded artifacts, including both spaCy wheels and CPU-only PyTorch.
  An unlisted transitive dependency fails installation instead of resolving silently.
- [requirements-build.txt](../requirements-build.txt) pins pip, setuptools, wheel and packaging.
  Docker and the host installer install these first, then disable build isolation. Only fastcoref
  is built from source; other packages must have wheels. This prevents fastcoref's temporary build
  environment from choosing newer build tools independently.
- [Dockerfile](../Dockerfile) and both Compose entry points use immutable image digests. Their
  readable tags describe the versions; the digest controls which image is fetched.
- [The NLP manifest](../app/nlp-model.json) identifies an immutable `biu-nlp/f-coref` commit and
  the SHA-256 of every required config, tokenizer and weight file. Build and runtime use the same
  resolver and verify the files before loading the local snapshot. They never select `main` or
  fetch an automatic remote conversion. Runtime Docker NLP remains offline.

This fixes installation inputs; it does not promise byte-identical Docker layers or identical
generated model prose. Build timestamps, host kernels, hardware and remote model providers are
outside that claim. Registries must still retain the pinned artifacts. Hash verification follows
[pip's hash-checking mode](https://pip.pypa.io/en/stable/topics/secure-installs/); model resolution
uses [Hugging Face snapshots at a revision](https://huggingface.co/docs/huggingface_hub/guides/download).

## Host installation

From the repository root, with CPython 3.14 x64 and PowerShell 7:

```powershell
pwsh -File scripts\install-backend.ps1
```

Use `-Python "C:\path\to\python.exe"` to choose a specific interpreter. The script updates
that interpreter's packages, checks their dependency constraints, prepares the pinned model
assets and audits the installed versions against the lock. It makes no paid model calls and
does not read `.env` or contact Postgres. Avoid installing unrelated packages into the same
environment: existing packages can conflict with the pinned versions.

The short `python -m pip install -r requirements.txt` command still enforces runtime versions
and download hashes, but does not pin the isolated source-build environment. Use the installer
above or Compose when reproducing the full build. Continue with [setup](SETUP.md#2-environment-file)
after installation. Inspect a prepared environment without running the NLP pipeline:

```powershell
python -m pip check
python -m app.installation
```

The audit fails on missing or mismatched dependencies and on missing or altered model files.
With `HF_HUB_OFFLINE=1`, an absent snapshot fails rather than reaching the network. Checksum
failures need a fresh copy of the pinned asset; do not change the expected hash to silence them.

## Verify without build-cache reuse

```powershell
pwsh -File scripts\verify-backend.ps1 -ColdBuild
```

This passes `--no-cache --pull` to the Docker build. Package installation disables pip's download
cache, and the model cache is created inside the fresh image layer. Neither your host Python nor
your host model cache is mounted. CI uses this mode. It downloads large packages and models;
allow several GB of temporary and installed storage. The default invocation keeps Docker layer
reuse for faster local checks.

Alongside the full suite, demos and recovery checks, the verifier records:

- lock/model/Compose/Dockerfile input hashes and whether the build was cold;
- installed-version and model-file verification;
- build and readiness elapsed times in `run.json`;
- image size and architecture in `image-size.log`, Docker CPU/RAM allocation in `engine-resources.log`;
- one API/database resource sample after both demos in `resource-sample.log`.

That sample is observed usage, not peak memory or a minimum RAM guarantee. Image size is logical
uncompressed size, not incremental disk use or download size. Build time depends on the network;
the startup timer includes database creation, migrations and readiness. See the accompanying
verification record for measurements, rather than treating one machine's result as a capacity claim.

## Recorded cold run: October 26, 2026

The [installation verification record](evidence/installation-2026-10-26.json) captures a local
Docker Desktop/WSL2 run with 12 CPUs and 7.61 GiB of Docker RAM. Dependency/model layers were
rebuilt and downloaded; the immutable base and database images were already present locally.

| Measurement | Observed value |
| --- | --- |
| Cold image build, including downloads and image export | 15 minutes 49 seconds |
| New database, migrations and API readiness after build | 61 seconds |
| Logical uncompressed image size | 4.23 GB (3.94 GiB) |
| API memory sample after both demos | 1.081 GiB |
| Database memory sample after both demos | 113.1 MiB |
| Structural suite | 411 passed, zero failures/errors/skips |

Both demos, six smoke checks, database outage/recovery and the 17-table restore comparison also
passed. Allow additional disk space for temporary downloads, unpacking and Docker build caches;
the image-size number is not a free-space requirement. These timings and samples describe this
run only. Windows artifact availability and 17 focused checks passed locally; the new complete
Windows install job must run in CI before claiming a clean Windows installation result.

## Update the pins deliberately

The authoring inputs are [requirements/direct.txt](../requirements/direct.txt), the reviewed
resolution in [requirements/versions.txt](../requirements/versions.txt), and direct wheel URLs/hashes
in [requirements/artifacts.json](../requirements/artifacts.json). The initial resolution preserves
the already-verified backend versions; Windows-only dependencies and build tools are explicit.

Resolve proposed dependency changes in a disposable environment, check them with `pip check`,
then update the reviewed versions and direct requirements together. Regenerate the hash locks:

```powershell
python scripts\lock_dependencies.py
pwsh -File scripts\verify-backend.ps1 -ColdBuild
```

The generator reads public PyPI metadata for those exact versions; it never selects upgrades.
It accepts upstream wheel hashes and fastcoref's source archive hash. Review the resulting diff.
Updating a model means recording a new immutable revision and reviewing every file checksum,
then repeating the NLP suite and offline startup. Image upgrades require replacing the digest
alongside its tag and repeating cold verification. Never refresh a lock automatically during an
integrator's installation.
