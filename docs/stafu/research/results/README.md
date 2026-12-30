# Diagnostic output archive

This directory is reserved for **sanitized, text-only** experiment results. It must not contain original game executables, sprite/image resources, bulk binary dumps, or large reconstructed instruction-byte sequences.

## Status
- The [early inventory](EARLY-INDEX.md) links 207 curated evidence files, including distinct numbered milestones M243–M325 and unnumbered reports.
- The [M326–M447 inventory](INDEX.md) links 122 curated evidence files. Both manifests and all 329 paths were checked by directory listing in [M506](../../../stafu-m506-readiness-review.md).
- These curated files are not full raw TXT backups. Source hashes are retained as provenance; M506 did not independently re-hash the original TXT files. Gaps in complete raw-output preservation and later report mapping remain tracked in [the experiment index](../experiment-index.md).
- The source-of-truth diagnostic scripts remain in `scripts/` on the development branch.

## Suggested metadata for future results
Milestone; script path and Git commit; original input filename/length/SHA256; output filename/SHA256; run date if known; verified observations; uncertainty; output archival status.

Do not label a summary as a full raw-output backup.
