# STAFU M519 — launcher asynchronous operation ownership

**Baseline:** `feature/stafu-engine`, `077a42183b2b3d130466c6d85cca41d78b2877f9` (M518).
[CI run 52857926533](https://github.com/Eldricos/Reluva2D/actions/runs/52857926533)
passed all 118 CTest executions. Interactive M518 acceptance remains separate.

## Problem and API boundary

The old launcher handed its own address to SDL's folder picker. Its result
fields and pending-action flags were independent, and destroying the launcher
could leave the callback with an expired pointer. This was a static lifetime
risk, not a reproduced native crash.

The SDL3 API documentation for
[SDL_ShowOpenFolderDialog](https://wiki.libsdl.org/SDL3/SDL_ShowOpenFolderDialog)
and [SDL_DialogFileCallback](https://wiki.libsdl.org/SDL3/SDL_DialogFileCallback)
specifies asynchronous delivery, possible completion on another thread, and
callback-limited file-list storage. It distinguishes an error (null list),
cancellation (empty list) and successful selection. The API does not expose a
native dismissal or shutdown-drain handle. No assumption is made that destroying
the parent window synchronously finishes the callback.

## Implemented contract

- New dependency-free host module `FolderDialog` owns one outstanding request.
  Its immutable purpose and captured CD target travel with the result. Busy
  stays true until the main thread consumes or discards that request, not merely
  until the native callback finishes. Result data is copied before callback return.
- The SDL callback receives an opaque, monotonically allocated token instead of
  a launcher address. The synchronized registry uses non-reused integral IDs
  round-tripped through userdata on the supported Windows/Linux flat-address
  targets; no token is dereferenced. Unsupported mappings or exhausted IDs fail
  closed. The registry shell is process-lifetime intentionally so a callback
  cannot access a destroyed static mutex; consumed and abandoned entries are
  erased, and there are no retained per-request tombstones.
- First completion wins (selected, cancelled, failed). Duplicate completions,
  unknown tokens and callbacks after abandon or destruction are ignored.
  Allocation failure while copying callback data becomes a failed result.
  The UI owns and processes the consumed result on its main thread only.
- Add Game, Set CD Folder and Install from Source all share the operation.
  Cancellation reports a neutral status. Failure reports the copied diagnostic;
  the existing selection validation and checked configuration save are unchanged.
  A CD selection retains the request's original target even if UI selection
  moved. Removing targets, starting engines/Testbed or opening the browser is
  disabled while the folder picker or managed install is outstanding.
  A frame-exit gate additionally prevents a simultaneous launch activation.
- On launcher exit or destruction, outstanding folder requests are abandoned.
  No wait for native dialog completion or access to destroyed launcher state.
  This does not forcibly close the OS dialog or certify native SDL shutdown
  behavior; a platform that never reports completion leaves the launcher busy
  until exit. Quit remains available where the native dialog permits it.
- The existing managed-install worker remains joined before launcher teardown.
  Launching a session is blocked while it is active; an unexpected worker
  exception now maps to the existing failure result rather than terminating
  the process. No installation cancellation, rollback or forced thread
  termination is introduced; quitting while installation is active can still
  wait for that worker. Installer output and source-safety policy are unchanged.

## Regression tests

Extended the existing headless host test, using the same request module as the
SDL adapter with injected callback data and actual C++ worker threads. Cases:
idle/busy/invalid requests; purpose/target capture; copied path and error buffer;
same-thread and cross-thread completion; cancel/error/empty path; duplicate
completion before take; stale delivery after consumption; delayed delivery
after owner destruction; independent simultaneous owners; abandoning an
already-completed response; idempotent abandonment; 64 completion-versus-abandon
races followed by a distinct request and stale error injection.

Local Linux GCC C++20 with strict warnings and pthreads: M516 260/260,
M518 134/134, M519 343/343 checks. AddressSanitizer/UBSan also passed with
leak detection disabled (LeakSanitizer cannot run under the local tracing
environment). This is not a leak-sanitizer or thread-sanitizer result.
The program uses no source game resources for these tests. The full graphical
SDL adapter, native dialogs and MSVC build are pending CI/manual acceptance.

The headless host now links the platform thread library via CMake
`Threads::Threads`. Existing full Windows and isolated Linux host test
registrations run the new checks, without adding any runner or CTest.
Expected CI remains 118 executed registrations (not 118 unique tests).

## Windows operator checks (after CI)

Use an explicit disposable profile from [M518](stafu-m518-disposable-configuration-profiles.md);
do not change the default configuration or install any data for this check.

1. Open Add Game, cancel it, verify the cancellation status and controls become
   usable. Repeat, select an empty temporary directory, verify the existing
   no-supported-source diagnostic; restart and confirm no unexpected target.
2. Repeat with Install from Source, cancel and select an empty temporary
   directory. No installation must be started. Verify a following Add Game
   operation has the correct purpose.
3. With a previously configured disposable target from authorized local data
   if available, open Set CD Folder and cancel; verify its setting is unchanged.
   Repeat with an invalid temporary directory and check the existing diagnostic.
   A valid source selection, if tested, must apply to the captured target,
   not a different selection. Skip this check if the prerequisite is absent.
4. While a native picker is active, verify conflicting operations are blocked
   if the OS permits interaction with the launcher. Close the launcher with
   a dialog pending if the OS permits it; then dismiss the picker if needed.
   There must be no crash, stale mutation or unexpected launch. Record
   platform-modal restrictions as NOT RUN, not as PASS.
5. Restart using the same disposable profile, run Testbed, return, and quit.
   Check the default profile remains unchanged. Record actual native dialog
   behavior separately from the headless tests.

**Next proposed:** M520 — bounded SDL/Testbed integration. This milestone
does not certify native graphics/audio lifecycle or original-game support.
