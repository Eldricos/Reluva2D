# STAFU M537 — Revised SPR/SPT documentation inquiry

**Baseline:** `11f9271c05910188a5bc2f64320d7eee374ccc99` (M535). **Status:** revised draft ready for operator review; not posted.
**M536 disposition:** NOT RUN — no qualifying new metadata contract. See [M535](stafu-m535-spr-spt-evidence-matrix.md).

## 1. Contact recommendation

Recommend a single inquiry to the maintainer of [discully/afinalunity](https://github.com/discully/afinalunity) first, with credit to [fuzzie/unity](https://github.com/fuzzie/unity). Public repository metadata confirms issues are enabled and neither repository is archived or disabled. At review, afinalunity's latest reported push was 2026-12-30; fuzzie/unity's was 2017-07-30. The issue listings returned four and zero non-PR issues respectively, with no existing issue title matching SPR, SPT, sprite, format or documentation. This is a title-level check, not a guarantee of novelty or maintainer availability. Both report Discussions disabled. No direct contact details are needed; no presumption of willingness to respond.

- Primary route: [afinalunity issues](https://github.com/discully/afinalunity/issues), subject to operator approval of the final issue.
- Secondary route: [fuzzie/unity issues](https://github.com/fuzzie/unity/issues), only if needed and separately approved, or if referred by the primary maintainer. Avoid duplicate outreach.
- Source dependence: [M534](stafu-m534-external-source-provenance.md) documents the acknowledgment of fuzzie and the FVF wiki; do not count them as mutually independent confirmations.

## 2. Proposed issue (replaces M533 draft)

**Title:** Request for shareable SPR/SPT container-format notes

Hello,

Thank you for sharing your A Final Unity research. I'm working on STAFU–Reluva, a project investigating legacy resource formats through independently developed, read-only research tools.

We've been studying the SPR and SPT containers and have verified some record and chunk boundaries on a small sample, but several field meanings remain unresolved. Your project and fuzzie's earlier work look like valuable references. I noticed your acknowledgment of fuzzie's research and the MultimediaWiki FVF documentation, and would like to make sure we attribute any information correctly.

Would you be willing to point us toward any publicly shareable SPR/SPT format notes, particularly concerning the following?

1. **Container variants:** Are there documented differences between SPR and SPT at the container level, including unusual or unsupported variants?
2. **Record structure:** Are the outer record/chunk categories, lengths and metadata relationships between direct entries and references documented?
3. **Header fields:** Is there a published explanation of the outer type or flag fields, especially where more than one type can appear in the same container?
4. **Embedded palettes:** Are there documented ways to identify the presence and scope of palette records in the container metadata?
5. **Embedded audio:** Are there documented ways to identify embedded audio records and their extents from the outer metadata alone?
6. **Scope and provenance:** Which findings were verified, which remain tentative, and are there attribution or usage conditions for referencing your notes?

An existing document or a brief pointer would be more than sufficient. We are looking for shareable structural information, not implementation code, original game files, artwork or audio. We would also be happy to cite earlier sources where appropriate.

Thank you for your time and for making your research available.

Eldricos
STAFU–Reluva

## 3. Response evaluation

Map any supplied notes to Q1–Q6 and E01–E10 in [M535](stafu-m535-spr-spt-evidence-matrix.md). For each answer record source, revision/date, whether it is public or permission-limited, evidence scope, attribution requirements, confirmed/tentative status, and any counterexample. Link and paraphrase relevant metadata-only findings rather than copying implementation code or assets. Lack of a response, inability to share, or a claim without distinct documented evidence does not count as verification.

A new test only follows a documented, independently supportable, non-reconstructive outer metadata contract with explicit positive/negative cases. It must use independently authored synthetic fixtures; the old SPR correlation experiments and FVF endpoint tests remain closed. Do not use the original assets, code or gameplay for recreation. No new diagnostic is proposed while blocked.

## 4. Decision gate and close

M537 completes drafting only. **Await operator approval of wording and primary contact route.** If approved and posted, record the actual public issue URL and posting status in the project before any new milestone. If the operator prefers to post personally, accept the URL as the posting record. Do not assume or invent a response. If there is no new useful evidence, retain the blocker and choose another independently specified reusable requirement instead of further duplicate research. No automatic posting or follow-up reminders; no code, tests or game resources changed.
