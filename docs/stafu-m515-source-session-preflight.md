# STAFU M515 — shared source-session preflight

Baseline: M514 commit `228454ca9b8a36a4489467cab7836f4cfa42acab` on `feature/stafu-engine`. M513 accepted at 115/115 CTest registrations. M512 automated acceptance is complete; manual launcher persistence verification remains unreported. M514 CI run [52848381118](https://github.com/Eldricos/Reluva2D/actions/runs/52848381118) was in progress at the start of M515 implementation.

## Contract and integration

A headless `preflightSourceSession` adapter now owns the common source initialization sequence. It takes caller-provided roots, recognition policy and a list of required nonempty resources, and publishes a `SourceSession` only after all stages pass:

1. **Source selection.** Validate explicit installed and CD directory paths. An explicitly supplied CD directory takes precedence over the literal optional managed child `<installed>/cd`. No guessing sibling or current working directory sources. A truly absent managed child is optional; an invalid or inaccessible existing managed child fails instead of silently falling back. An implicit managed symlink or Windows reparse point is rejected; explicit root links continue to follow M514's caller-selected root policy. Source paths are absolute. A browser caller can explicitly supply only a CD source; an entirely empty source request fails.
2. **Candidate recognition.** If requested, require recognized installed markers and recognized CD markers when present via the existing M514 marker recognizer. This is a distinct filename/size gate, not proof of archive integrity. The resource-access-only policy does not impose those marker requirements.
3. **Resource initialization.** Open the chosen sources using the existing M514 ResourceManager, preserving installed/main/secondary precedence and no-fallback-on-error rules. The archive indexes and ZIP validation are unchanged.
4. **Required reads.** The caller specifies names, whether to retain the bytes and a per-resource byte limit (default 64 MiB). Every required read must succeed and be nonempty; verified size and actual origin/name/path are retained, bytes only when requested. No format is parsed by preflight. The ordered results correspond to the caller's requirements.
5. **Publication.** The previous session is cleared at entry; any error leaves no roots, verified results or usable resource manager. Successful completion moves the whole candidate into the output, marks it ready and clears the error. Diagnostics identify source selection, recognition, resource initialization or required-resource stage and source roots; empty-resource errors include the selected path. No original files are modified.

Engine entry uses Required recognition with its existing astro.db and computer.db checks; only the second resource's bytes are retained. Launcher browser uses ResourceAccessOnly with its existing computer.db requirement, allowing partial sources. It now explicitly reports empty bytes instead of relying on parser rejection, and parses into temporary indexes before publishing them to the UI. Existing database parsers, renderer, target and managed-install creation logic remain unchanged. Both paths reuse the same adapter. A ready session certifies only the requested reads, not general playability or all resources. Subsequent reads still follow M514's stable-directory model; no snapshot of all source bytes or adversarial mutation guarantee.

## Verification

New CTest `stafu_source_session` uses project-authored temporary directories, plain placeholder bytes and synthetic single-entry ZIP archives; it needs no installed game, graphical backend or content parser.

Coverage: installed-only partial source, managed child, explicit precedence over working and invalid managed children, absent optional source, invalid explicit directory with no fallback, empty source request, explicit CD-only browser access, required installed recognition, invalid managed file and conditional managed symlink, corrupt first and second archive, recognized but corrupt archive, missing and empty resource, per-read exact/one-less limit, selected provenance, validation-only byte retention, multi-read rollback, previous-session clearing, input-root alias retry and clean retry. Existing M514 tests remain registered. New suite reports 191 assertions, zero failures on the local Linux run.

Local Linux: GCC C++20 with strict warnings, native synthetic integration executable and undefined-behavior sanitizer. Engine entry translation unit passes strict syntax checking. SDL3/ImGui, CMake/CTest and MSVC are unavailable locally, so full launcher compilation and Windows execution are CI/manual gates. The new test is registered once in the default full suite; it is intentionally not added to the isolated common library lane because it uses the engine resource-access layer and zlib. Expected counts: 110 full Windows + 1 isolated Windows common + 3 synthetic Linux + 1 managed-import Linux + 1 isolated Linux common = 116 executed CTest registrations. No extra CI runner or dependency is introduced.

## Manual check (after CI)

With an authorized local fixture/source already configured, verify the launcher browser opens a valid partial source and returns normally; engine entry maintains its previous stricter source requirements. Explicit CD selection should override an existing managed child. With a disposable source/profile, specify a missing CD path or an invalid managed child without explicit override and verify a source-selection error rather than a silent fallback. Restore the source and retry. Do not alter originals.

Next M516: host dispatch/lifecycle contract, bounded unknown-engine direct-launch failure and fake-host tests.
