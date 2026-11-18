# Twicetold NPC

The Unity client for twicetold-npc: NPCs with a long memory, served by a
self-hosted backend. This package carries the engine-agnostic core
(`NpcMemoryClient`, `NpcSession`, the wire models) and a thin MonoBehaviour
adapter (`NpcMemoryNpc`).

Start with the [keyless backend demo](https://github.com/jzane1/twicetold-npc/blob/main/docs/first-run.md),
then follow [your first NPC](https://github.com/jzane1/twicetold-npc/blob/main/docs/first-npc.md).
For an application that owns its dialogue model, use the
[Python integration](https://github.com/jzane1/twicetold-npc/blob/main/docs/python-integration.md).

## Install

- For a local checkout of `v0.2.0-rc.1`, choose **Install package from disk** in Package Manager and select `unity/Packages/com.jacksonzane.twicetold-npc/package.json`. Use the backend from the same checkout.
- Once the tag is available on GitHub, choose **Install package from git URL** and enter the versioned URL.

  ```
  https://github.com/jzane1/twicetold-npc.git?path=unity/Packages/com.jacksonzane.twicetold-npc#v0.2.0-rc.1
  ```

- Or copy this folder into your project's `Packages` directory (an embedded
  package). Inside this repository it is already embedded.

Newtonsoft.Json arrives automatically as the `com.unity.nuget.newtonsoft-json`
dependency. Never add your own Newtonsoft DLL beside it.

Set the adapter's `baseUrl` to the backend you started. The keyless demo uses
`http://127.0.0.1:8001`, the real-provider demo uses `http://127.0.0.1:8002`,
and the persistent backend uses the adapter default of `http://127.0.0.1:8000`.

## The four calls, in order

1. Create the agent and keep the UUID: it is the character.
2. Await `ReadyTask` on the adapter (or `InitializeAsync` on the core session), then call
   `ObserveAndForget` from gameplay; dialogue never blocks on a write.
3. `SayStreamAsync` to talk; the result carries the memory IDs and scores.
4. `DrainObservesAsync`, then `SceneBoundaryAsync`, at the scene edge.

[Your first NPC](https://github.com/jzane1/twicetold-npc/blob/main/docs/first-npc.md) is the full walk. The First NPC sample in
the Package Manager window mirrors it and ships the `link.xml` that IL2CPP
builds need.

## Requirements

- Declared minimum: Unity 2021.3 (the .NET Standard 2.1 profile). Developed and
  tested on Unity 6000.3 only.
- Desktop and mobile yes; WebGL no (no `System.Net` on the Web player).
- Every async call resumes on the Unity main thread. The client never blocks
  with `.Result` or `.Wait()`, and neither should you.

License: Apache-2.0 (the repository LICENSE).
