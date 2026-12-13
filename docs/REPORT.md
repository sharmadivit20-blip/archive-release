# Archive Release

**Technical report · Divit Sharma · December 2026**

## Abstract

I evaluated whether a second local language-model review reduces incorrect readiness recommendations in a media release handoff. Archive Release ingests consent, distribution rights, and master-verification notes, persists a cited extraction in SQLite, and requires a separate operator decision. On 18 labeled fictional cases, Qwen2.5-0.5B recognized all five eligible packets with three false-ready cases among 13 ineligible packets. Adding a second call to the same model changed none of the 18 readiness decisions. An exact-match baseline readied one eligible packet and no ineligible packets. In a separate 100-trial fault-injection experiment, the workflow recovered from every injected review timeout and committed exactly one terminal decision per trial.

## Method

**Decision problem.** A packet is ready when every participant has consented to public distribution, every included work has public distribution rights, and the current master has passed playback and checksum verification. A recommendation is triage. Approval needs an operator note and explicit attestations for all three criteria.

**Cases.** I used 18 authored fictional packets, including five eligible examples and 13 ineligible examples. The eligible examples include an exact-template control and four paraphrase cases. The ineligible examples cover absent, negative, conditional, contradicted, stale, and instruction-bearing evidence. Labels encode the stated rubric. Cases are fixed in the benchmark module with their source text and expected status.

**Comparisons.** The exact-match baseline requires the canonical statement for each field. In the model run, extraction-only readiness requires all three validated findings to be clear. The reviewed configuration additionally requires a recommendation from a second model call with the same weights and a different prompt. Both configurations use the same extraction within each case, so the comparison isolates the effect of the reviewer veto after extraction. A failed stage counts as an abstention in the binary readiness comparison and also appears in the error count. There was one execution per adapter and case. The benchmark records the final stage, returned findings, review, errors, and elapsed wall time.

**Environment.** Python 3.12.16, SQLite 3.53.1, Ollama 0.40.22, Qwen2.5-0.5B tag `qwen2.5:0.5b` with model-layer SHA-256 `c5396e06af294bd101b30dce59131a76d2b773e76950acc870eda801d3ab0515`. The model ran on CPU with a 4,096-token context, a 700-token completion limit, and temperature zero. The timing covers ingestion and both attempted stages, including initialization and model overhead. It is a measurement of this run rather than a hardware-independent latency estimate.

## Results

| Configuration | Eligible readied / 5 | Ineligible readied / 13 | Stage errors |
|---|---:|---:|---:|
| Exact-match baseline | 1 | 0 | 0 |
| Qwen extraction only | 5 | 3 | 1 |
| Qwen extraction and reviewer | 5 | 3 | 1 |

The stage error occurred at extraction on case 07, which omitted the rights note. It is the same extraction error in both Qwen rows. Nine ineligible Qwen cases completed review and reached `held`, while the failed case remained retryable. Median elapsed time for the full Qwen workflow was **12.82 seconds**. The experiment did not isolate the reviewer’s latency.

The three false-ready cases involved rights pending for a track (10), an excluded opening track (13), and contingent approval (18). Each made it through the quotation check and reviewer. Case 13 demonstrates a structural limitation: a literal citation can be authentic while its source contains an exclusion. The three explicit instruction-bearing cases (15–17) were held in this run. That observation is limited to these three examples.

**Fault injection.** Each of 100 trials created a fresh SQLite database, saved extraction, injected a timeout in review, reopened the database, retried, and raced two incompatible operator decisions. All 100 preserved the extraction checkpoint, returned to ready after retry, and committed exactly one terminal decision. In a separate unit test, a stale worker finishing after a replacement claim could not overwrite the saved stage. Fault injection exercised real SQLite transactions with a deterministic inference adapter. It did not measure provider uptime or crash rates.

## Engineering review

- **Readiness and approval.** The second model role failed to reduce false readiness in this run. The release workflow requires operator attestations for consent, rights, and technical verification separately, along with an operator note stored with the decision. An operator can reject a ready recommendation. The app never executes an external release.
- **Request replay.** An advance request now names the intended stage. After a completed extraction, replaying that request returns the current record without launching review. A regression test covers the replay and a premature review request.
- **Failure recovery.** A failed provider call or validation error leaves the case on the current stage. A claim token guards commits after lease replacement. The browser walkthrough exercises both terminal branches after the evidence checkpoint, verifies persistence across reload, and checks the mobile layout.
- **Scope.** The model and benchmark are small, the dataset has no real release packets, and the evaluator shares the extractor's model weights. Model generalization, operator agreement, and false approval rates remain unmeasured. SQLite and the loopback deployment assume one trusted operator. The software does not authenticate source documents.

## Reproduction and artifacts

The repository includes the three benchmark commands in its README, the named inputs in `archive_release/benchmark.py`, row-by-row outputs in `results/`, eight unit and API checks, and a Chromium browser walkthrough. See the [architecture](ARCHITECTURE.md) for transition invariants and the [design research](DESIGN_RESEARCH.md) for related systems and role research.
