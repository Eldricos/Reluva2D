# Reluva

**R**eimplemented **E**ngines for **L**egacy, **U**nsupported & **V**intage **A**dventures.

A framework for running classic games natively on modern systems by
reimplementing their engines, in the spirit of ScummVM. Games are not
included: you point Reluva at your own installed copy.

## Layout

```
src/common/        platform-independent core: System interface, events,
                   surfaces, config, case-insensitive file lookup, detection
src/backends/sdl3/ the only code that touches SDL (window, rendering, input, audio)
src/launcher/      Dear ImGui game list: add / remove / start games
src/host/          platform-independent launch options, dispatch and lifecycle
src/engines/       one directory per engine, plus registry.cpp listing them
  testbed/         built-in test "game" that exercises the backend
  stafu/           source detection, resource access and diagnostic prototype
  newworlds/       Star Trek: New Worlds: archive, string table, texture and
                   model readers; currently runs as a model and texture viewer
src/tools/         reluva-tool, utilities for studying game data
tests/             common, host and engine regression/contract tests
```

Engines only use `common/` and `engines/engine.h`. They never include SDL.

## Building

Needs CMake 3.24+, Git and a C++20 compiler. SDL3 and Dear ImGui are
downloaded and built automatically.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
./build/reluva
```

See **[docs/BUILDING.md](docs/BUILDING.md)** for step-by-step instructions for
Linux (with each distro's packages) and Windows with Visual Studio 2022.

For dependency-free common or host development, see the isolated build modes
in [M513](docs/stafu-m513-isolated-common-build.md) and
[M516](docs/stafu-m516-host-dispatch-lifecycle.md). Use separate build directories.

For the opt-in, verified Windows x64 Release development ZIP, see
[M521 — Windows development packaging](docs/stafu-m521-windows-development-package.md).
The package contains binaries and notices, not game data.

## Usage

- `reluva` opens the launcher. *Add Game...* scans a folder for supported games.
- `reluva <target>` starts a configured game directly. `reluva testbed`
  runs the test pattern.
- `reluva --config <file> [target]` selects a separate settings INI instead
  of the default preferences file. Quote paths with spaces; the parent directory
  must exist. A new profile is empty until saved. See [M518](docs/stafu-m518-disposable-configuration-profiles.md)
  for usage and a disposable Windows verification checklist.
- `reluva --hash <files...>` prints detection signatures for an engine's table.
- `reluva-tool` has developer tools for studying game data: `hexdump`,
  `cat-probe`, `cat-list` and `cat-extract` (New Worlds archives).
- In launcher-started sessions: **Ctrl+F5** returns to the launcher;
  direct sessions exit on return. **Alt+Enter** toggles fullscreen.
- New Worlds currently opens as a data viewer. **Tab** switches between models,
  textures and maps, **Left/Right** step through them and **F** cycles filters. For
  models, drag with the mouse (or **W/A/S/D**) to rotate, use the wheel (or
  **+/-**) to zoom, **Space** to spin, **P** to show one part at a time, **L**
  for outlines, **U** for texture-coordinate checks, **T** to turn textures off, **G** to change how alpha layers are used, **H** for smooth or flat shading
  (glow, ignored, transparency), **C** to
  colour faces by texture number, **B** to show back faces
  and **R** to reset the view. Maps are built from their ground tiles: drag to
  rotate, use the wheel to zoom, **W/A/S/D** to move, **Q/E** to turn,
  **Left/Right** for the next map, **T** for textures, **G** to colour the ground by its terrain codes or show resource deposits, **O** for the placed trees and rocks, **H** for smooth or flat shading, **K** for
  the walls between levels and **L** for outlines.

The config is saved as `reluva.ini` in SDL's preferences folder
(`~/.local/share/reluva/reluva/` on Linux, `%APPDATA%\reluva\reluva\` on Windows).

## STAFU development status

The infrastructure and runtime-delivery phases M512–M521 have passed their
respective automated acceptance gates. See [M522 — phase acceptance review](docs/stafu-m522-phase-acceptance-review.md)
for CI and package evidence. The operator reports that the added launcher
features work correctly. [M523 — resource-format research reassessment](docs/stafu-m523-research-reassessment.md)
is the active roadmap: launcher maintenance only, new independently supported
format questions first. [M524 — independent format evidence](docs/stafu-m524-independent-format-evidence.md)
records the external documentation leads. [M525 — archive-family census](docs/stafu-m525-archive-family-census.md)
provides a read-only aggregate comparison tool. [M526 — actual census results](docs/stafu-m526-census-results-and-priorities.md)
records the operator's counts and the isolated FVF discrepancy. [M527 — FVF
scope and endpoint metadata](docs/stafu-m527-fvf-scope-and-metadata.md) provides
the bounded read-only loose-source scope/metadata comparison tool. [M528 —
FVF results](docs/stafu-m528-fvf-results-and-next-format.md) records 27 root FVF
files and 135/135 endpoint metadata outcomes. [M529 — astrogation database
metadata](docs/stafu-m529-astro-database-metadata.md) provides the next bounded
read-only structural check. [M530 — astrogation results](docs/stafu-m530-astro-results-and-counterexample.md)
records the actual results and isolates a rejected range hypothesis. [M531 —
range classification](docs/stafu-m531-astromap-range-classification.md) provides
the single bounded follow-up. [M532 — range results](docs/stafu-m532-astromap-range-results-and-stop.md) records all 29 lower-bound rejections and closes the database range question. [M533 — SPR documentation inquiry](docs/stafu-m533-spr-documentation-inquiry.md) is drafted for operator review; independent evidence remains pending. [M534 — external source provenance](docs/stafu-m534-external-source-provenance.md) records related research sources. [M535 — SPR/SPT evidence matrix](docs/stafu-m535-spr-spt-evidence-matrix.md) consolidates the findings; M536 has no qualifying new test; [M537 — revised SPR/SPT inquiry](docs/stafu-m537-revised-spr-spt-inquiry.md) is ready for operator review, unsent. See [M517](docs/stafu-m517-development-phase-closeout.md)
for the historical baseline. This is not a claim of complete original-game
support; SPR payload semantics and original runtime behavior remain unconfirmed.

## Adding an engine

1. Create `src/engines/<name>/` with an `Engine` and a `MetaEngine` (copy `testbed`).
2. Add a detection table built with `reluva --hash`.
3. Register its accessor in `src/engines/registry.cpp` and add the source to
   `CMakeLists.txt`.

Read [CONTRIBUTING.md](CONTRIBUTING.md) first: only clean-room work is accepted.

## License

Reluva is free software, licensed under the GNU General Public License,
version 3 or (at your option) any later version. See [LICENSE](LICENSE).

Reluva doesn't include any game data. Games and their assets remain the
property of their respective owners.
