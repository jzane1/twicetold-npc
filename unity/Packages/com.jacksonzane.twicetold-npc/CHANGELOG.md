# Changelog

Notable changes to this package. The format follows Keep a Changelog, and the
package follows Semantic Versioning.

## [0.2.0-rc.1] - 2026-11-17

- Observation retries can reuse an event ID and obtain the original receipt from a matching backend.
- The Unity adapter exposes initialization through `ReadyTask`, and the First NPC sample handles initialization failures and waits for pending observations at scene boundaries.

## [0.1.0] - 2026-09-12

### Added

- Initial package: the engine-agnostic `NpcMemory.Core` (client, session, wire
  models, serializer settings) and the `NpcMemory.Unity` MonoBehaviour adapter,
  previously shipped as a committed DLL plus loose project scripts.
- First NPC sample with the `link.xml` required for IL2CPP builds.
