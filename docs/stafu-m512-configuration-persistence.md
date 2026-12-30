# STAFU M512 — configuration persistence and error contract

Baseline: M511 roadmap commit d5fc2a1d4b97ed0668a60f69727ec04f567b3536, branch `feature/stafu-engine`. Scope: shared Reluva settings infrastructure, not game asset processing.

## Contract

- A missing INI in an existing accessible directory is a successful empty configuration. An invalid path, non-regular file, inaccessible directory/file or failed stream read is an error. The previous successfully loaded path and settings are retained on error. An initial failed load leaves no save destination.
- Preserve the established permissive grammar: comments and unrecognized lines are ignored, surrounding whitespace trimmed, duplicate keys last-wins and the first equals sign delimits the key. Saving serializes in map order using LF (CRLF input remains supported). No schema changes; comments are not retained on a successful rewrite, as before. Serialization is validated by round-trip equality; values that cannot be represented without loss (including embedded line breaks/NUL or ambiguous keys/whitespace) fail before touching the destination.
- Save uses exclusive creation of a fixed sibling `<filename>.reluva-save.tmp`; no existing staging file, directory or link is opened for writing or removed. Write, flush and close are individually checked before publication. An existing regular destination is replaced using same-directory rename (Windows MoveFileExW with replacement); a missing destination is published without replacement (Windows MoveFileExW without replacement; Linux renameat2 with RENAME_NOREPLACE). Unsupported new-file publication fails closed. No delete-then-rename fallback.
- A failed publication or earlier stage leaves the live configuration unchanged within the stable-directory model. Only our owned stage is cleaned up, on a best-effort basis. If a stale stage remains, future saves report a collision and do not delete it. Inspect the stage manually after ensuring no active process owns it. Successful replacement may change file metadata/permissions. The INI path is made absolute on load.
- Supported assumptions: ordinary Windows/Linux filesystems, a stable caller-controlled directory and no adversarial renaming, replacing or redirecting paths mid-operation. No concurrent-edit conflict resolution, backup history, ACL/metadata preservation, fsync/power-loss durability or hostile-directory race guarantees. New-file publication is nevertheless no-clobber. Unsupported paths/devices/reparse destinations are rejected rather than written.
- Startup aborts with a logged and visible configuration error (including failure to obtain SDL's preferred directory); no silent fallback to a different settings file. Add Game, Set CD Folder, Remove and remembered last target distinguish in-memory changes from successfully persisted changes. A failed last-target save warns but does not cancel an otherwise valid launch.

## Regression verification

Extended the existing common CTest, retaining the test count. Fixtures are project-authored temporary INI files, no original game files. Tests cover both new and existing saves with deterministic phase denial at write/flush/close/publish; exact original-byte preservation; stage cleanup and collision; destination appearing before publish; invalid/directory/link paths; failed-load state preservation; unreadable file (Windows lock, POSIX permissions with explicit skip if effective permissions permit reading); lossy serialization; CRLF legacy parsing; successful retry and independent destination. Phase denial tests the error path without claiming to reproduce specific OS/device failures.

Local Linux check: compiled actual common sources and existing test harness with g++ C++20, -Wall -Wextra -Wpedantic -Werror, then executed successfully. Windows/MSVC/SDL launcher integration and prior full baseline remain CI gates. No CMake or CI workflow change; isolated common build is M513.

## Operator checklist (after CI)

Use a disposable configuration/profile or back up the real INI before manual testing.

1. Normal launch, add a valid generic target, restart, verify persistence; remove it, restart, verify removal.
2. Create an unrelated sibling staging file while no save is active. Add/Remove/Set CD Folder should report an unsaved in-memory change; verify the old INI and stage remain byte-identical. Starting a valid target should warn if remembering it fails, then still launch.
3. Remove only the disposable staging fixture and retry a settings change; restart and verify it persists.
4. With a disposable profile, make the INI unreadable (e.g. exclusive Windows lock); launch should show an error and exit instead of creating empty settings. Restore access; launch should work again.

Acceptance pending full Windows CI and operator confirmation of changed launcher behavior. Next planned milestone: M513, isolated common-library regression build.
