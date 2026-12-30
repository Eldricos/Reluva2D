# STAFU M514 — deterministic flat resource lookup

Baseline: M513 commit `110a05f947bd3ce13cf969f699ccd1b26a05b272`, branch `feature/stafu-engine`. [M513 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52839392067) passed all five suites (115/115 registrations across three jobs). M512 automated acceptance is complete, with manual launcher verification still unreported.

Scope: shared filesystem policy and existing resource-access plumbing, tested with newly authored generic files and synthetic ZIPs; no new asset-format or gameplay implementation.

## Resolution policy

The common library exposes `resolveFlatFile`, `inspectSelectedFile` and `readSelectedFile`. These do not replace the existing multi-component `findFile` used by other clients.

- Request names are flat, nonempty, unqualified; reject separators, colons, Windows alias/device names, reserved punctuation, trailing spaces/dots and control/NUL bytes on all platforms. ASCII A–Z alone is folded; non-ASCII names compare by exact UTF-8 bytes (no Unicode normalization or locale folding). This deliberately narrows the older loose policy to portable flat names.
- Enumerate the supplied directory with checked errors and count every matching entry before inspecting its type. An exact-case match never wins over another folded match. A link/directory with the same folded name also participates in ambiguity. Unrelated entries are not probed for file type.
- `Found` returns the exact absolute selected path; `Missing` means a complete successful scan found no match. `Ambiguous` means multiple matching entries; `Invalid` means an unsupported request or selected type; `Inaccessible` means a directory scan, selected-file inspection or path operation failed. Failure results have no path and carry a diagnostic. Lookup checks metadata, not content readability.
- A selected leaf must be regular and not a symlink, dangling symlink or Windows reparse point. A matching unsupported entry does not become a miss. Explicit source directories and their ancestors may be links (the caller chooses the root). This is a stable-directory, read-only model, not an adversarial filesystem sandbox: no protection against concurrent path replacement between checks and open, no file identity/handle pinning or detection of same-size in-place modifications. Path conversion errors fail closed.
- Reads use the exact selected path, recheck its type, enforce the supplied byte limit and stream/address bounds, and check for short reads or unexpected trailing bytes. A selected file disappearing is a failed read, not an invitation to scan again. Bytes are cleared on failure, errors cleared on success.

## Resource and marker integration

`ResourceManager::lookup` returns a typed outcome. The existing bool `locate` remains a wrapper, clearing its output on failure. `read` resolves once, and optionally returns the actual selected origin, exact entry name and full loose/archive path only on success. Developer resource-test and resource-inspect now obtain provenance from that read, rather than re-running lookup separately. The archived entry lookup continues to use the existing ASCII-folded index; duplicate folded ZIP entries are already rejected at index creation.

Precedence remains installed file, main archive, secondary archive. Only Missing permits fallback. A failed scan, case collision, unsupported selected leaf, selected read failure or a selected archive that disappeared is not silently bypassed. For archives, the index is a session snapshot; changing archive contents requires reopen. Archive discovery uses the same flat lookup, permitting genuinely absent archives but rejecting collisions and unsupported named entries before publishing the staged archive set. Failed open clears prior sources. Existing ZIP size/CRC/header checks remain unchanged.

Source recognition uses the same flat lookup for marker filenames; ambiguous/unsupported/inaccessible markers cannot produce a recognized candidate. Its existing size-only recognition rules remain (recognition is not integrity verification). No changes to managed-import rules, unrelated multi-component file resolution, or source-session initialization (M515).

## Verification

Expanded existing common, resource and source-detection tests (no CTest registrations added). Reused existing ZIP regression suite. Capability-dependent case-collision and symbolic-link tests explicitly report skips when the fixture filesystem cannot support creation; the local Linux run exercised case collisions, links and unreadable directory/file permission paths without skips. Windows uses a share-denying handle for selected loose file read failure.

Fixtures cover: absent resource vs failed directory scan; invalid names; exact and mixed-case lookup; file/file and file/directory collisions; unsupported directory, symlink and dangling symlink; selected-file removal and type replacement; exact/one-less limits and empty files; stale output clearing; exact provenance and three-source precedence; selected unreadable loose file, missing installed root and removed main archive with lower-priority copies present; ambiguous/invalid/link CD archive discovery and transactional failed reopen; ambiguous/invalid markers and clean retry. Existing M508 CRC, failure and limit tests remain. Missing/invalid error messages are now distinct rather than the old combined message.

Local Linux checks: GCC C++20 with -O2 -Wall -Wextra -Wpedantic -Werror, actual common/resource/source-detection sources plus zlib for ZIP tests. Common suite and existing ZIP suite passed (ZIP: 156 assertions); resource manager: 89 assertions, source detection: 25 assertions, all passed. CLI translation units passed strict syntax checking. CMake/CTest and MSVC unavailable locally; full Windows and isolated Windows/Linux CI remain the acceptance gate. Expected counts unchanged from M513: 109 full Windows + 1 isolated Windows common + 3 synthetic Linux + 1 managed-import Linux + 1 isolated Linux common = 115 executed CTest registrations.

Next: M515 — shared source-session preflight.
