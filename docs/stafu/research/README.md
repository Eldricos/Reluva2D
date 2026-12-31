# STAFU reverse-engineering research archive

This is the durable research index for the clean-room STAFU engine. It records observations of original *Star Trek: The Next Generation – A Final Unity* resources without copying original game binaries or executable code into the repository.

## How to use this archive
- Read [experiment-index.md](experiment-index.md) to locate a diagnostic by milestone.
- Read the subsystem pages for interpreted findings and unresolved questions.
- Use the linked `scripts/stafu-mNNN-*.py` diagnostics to reproduce an experiment **only if necessary**.
- Keep original game files under ignored local `games/` directories. Do not commit them.
- Static byte matches, candidate control-flow reconstruction, and runtime execution are different evidence levels.

## Evidence status
- **Confirmed static:** directly observed in an input file or verified disassembly; not necessarily observed at runtime.
- **Inferred:** plausible interpretation supported by multiple observations, awaiting validation.
- **Unresolved:** competing hypotheses, ambiguous layout, or missing proof.
- **Rejected/not established:** evidence does not justify the claimed interpretation.

## Source preservation policy
1. Every experiment gets an index entry: milestone, script, input identity, findings, confidence, and output filename.
2. Preserve the **complete text diagnostic output** under `docs/stafu/research/results/` when available and suitable for redistribution; otherwise record its location and a concise evidence excerpt. **Do not copy proprietary game data or long raw executable dumps into results.**
3. Preserve original user-run output files locally until a safe sanitized version has been committed. Conversation uploads alone are not a permanent Git repository archive.
4. Never treat an uncommitted output as archived. Mark missing outputs explicitly.
5. When new evidence changes a conclusion, append a correction and link both experiments; do not silently overwrite history.

## Pages
- [Resource archives](resource-archives.md)
- [SPR record structure](spr-record-structure.md)
- [Palette and rendering](palette-and-rendering.md)
- [Executable layout](executable-layout.md)
- [Resource management](resource-management.md)
- [Stream and file I/O](stream-and-file-io.md)
- [Animation and object state](animation-and-object-state.md)
- [Experiment index](experiment-index.md)
- [Curated earlier output inventory](results/EARLY-INDEX.md)
- [Curated M326–M447 output inventory](results/INDEX.md)
- [M506 readiness review and roadmap](../../stafu-m506-readiness-review.md)
- [M510 milestone-by-milestone coverage (M243–M509)](results/MILESTONE-COVERAGE.md)
- [M510 available-report copy hashes](results/m510-available-output-hashes.json)
- [M510 evidence audit and conclusions](../../stafu-m510-evidence-maintenance.md)

## Active research roadmap

[M523 — resource-format reassessment and roadmap reset](../../stafu-m523-research-reassessment.md)
consolidates the historical evidence, classifies exhausted approaches and
sets the M524 independent-evidence gate. Launcher work is in maintenance.
The older next-step proposals in the subsystem pages are historical, not
instructions to repeat those investigations.

## Current limits
The repository contains curated evidence for 207 earlier reports and 122 M326–M447 reports. M510 rechecked all 329 evidence paths, matched all 209 members of the available early curated ZIP to Git blobs, and recorded 24 available report-copy hashes. These are not full original TXT backups; unavailable outputs and unverified original-source hashes are marked explicitly in the coverage index. M500 and M505 close the graph-optimization and synthetic parser phases respectively. Refer to the [M510 evidence audit](../../stafu-m510-evidence-maintenance.md) and [M506 readiness review](../../stafu-m506-readiness-review.md) before proposing more research.
