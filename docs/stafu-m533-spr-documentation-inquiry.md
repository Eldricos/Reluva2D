# STAFU M533 — Independent SPR metadata documentation inquiry

**Status:** Historical draft, superseded by [M537 — revised SPR/SPT inquiry](stafu-m537-revised-spr-spt-inquiry.md). Awaiting operator approval of M537; no external communication has been sent.
**Baseline:** M532, `ae656146bafbfe56af9db23087cea5d1ed8723c5`.
**Potential contact:** Maintainer of [discully/afinalunity](https://github.com/discully/afinalunity).
**Proposed channel:** A GitHub issue or another maintainer-preferred public contact route, only after approval. Channel availability has not been verified.

**M534 follow-up:** [External source provenance audit](stafu-m534-external-source-provenance.md) identifies related prior research. Retain this draft unsent; revisit its questions after M535 and the conditional M536 gate.

## Evidence and purpose

[M524](stafu-m524-independent-format-evidence.md) recorded a public claim of SPR handling but did not establish an independently verified SPR format specification. [M532](stafu-m532-astromap-range-results-and-stop.md) closed the bounded database-range investigation and returned this gap to the top of the research agenda.

Existing STAFU aggregate observations establish limited structural consistency for five bridge resources (M448–M449), including record/chunk partitioning and direct/reference counts. M448 rejected a uniform marker hypothesis in one resource; M449 rejected marker determination by dimensions and disjoint payload-size ranges. Neither diagnostic establishes field semantics. Later payload comparisons did not establish a decoder. Do not repeat them merely because the evidence gap remains.

M533 requests new, attributable **outer metadata** evidence, not a decoder or reproduction of particular game artwork or content. It does not change any runtime or asset handling.

## Draft for operator review

**Proposed title:** Request for shareable SPR container-format documentation

Hello,

I've been following the public file-format notes in your afinalunity project. I'm working on STAFU–Reluva, an independent research project focused on understanding legacy resource containers and improving general-purpose resource handling.

Your project mentions SPR support, but I haven't found a separate description of the SPR container structure. Would you be willing to point me toward any publicly shareable format notes?

I'm particularly interested in:

- The outer container and record/chunk organization, including which fields describe lengths or boundaries.
- How records and references are identified and related at the metadata level.
- Which header fields have a confirmed meaning, and which are still uncertain.
- Known format variants or unsupported cases, and how those conclusions were validated.

A link to an existing document would be ideal. Even a short explanation of what is known and what remains unresolved would be helpful. I'm looking for independently attributable format documentation, not original game files, decoded artwork, or implementation code.

If you're comfortable with it, I'd also like to reference your notes in our research documentation with appropriate credit and any requested attribution or usage conditions.

Thank you for your time and for making your research available.

Eldricos
STAFU–Reluva

## Evidence intake and acceptance

| Question | Acceptable evidence | Insufficient on its own |
|---|---|---|
| Outer record structure | Attributable public documentation of container organization and scope | A claim of support |
| Field roles | Clearly distinguished verified metadata meanings and uncertain interpretations | Similar-looking values or a name inferred from a marker |
| References | Documented relationships, limits and unsupported cases | Assumptions based on matching counts |
| Variants | Documented scope, validation method and counterexamples | One successful sample |
| Provenance | Source URL, revision/date, author, usage conditions and permission if required | An untraceable snippet |

Record any response and its attribution/usage limits before adopting conclusions. Distinguish confirmed, tentative, contradicted and unavailable claims. Do not copy code, original assets or private material; do not reproduce specific game content or treat a new claim as proof. If new independently supported metadata is obtained, propose a narrowly scoped generic container validation using original synthetic fixtures, with explicit rejection cases. No decoder or gameplay compatibility is implied.

## Decision gate

- M533 is complete as a **drafting** milestone, not as external evidence acquisition.
- Await operator approval of wording, recipient and posting route; no contact is assumed.
- After approval, record whether the inquiry was actually posted; no promise of a response.
- If no useful independent source emerges, mark SPR metadata semantics blocked and choose another independently specified reusable requirement. No repeated correlation sweeps, launcher expansion or speculative layout changes.
- No original files, code, game data, build configuration or test registrations are added in this milestone.
