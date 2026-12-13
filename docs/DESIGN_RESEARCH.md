# Design decisions

At Virginia Tech's Institute for Creativity, Arts, and Technology, I organize recordings, track their metadata, and investigate missing archive files. That work prompted a question for this project: when a recording is handed off, can the reviewer see which release requirements are supported and which still need a person to check? The workbench uses fictional notes for three distinct checks: participant consent, distribution rights, and technical verification.

## Why this workflow

| Decision | Tradeoff |
|---|---|
| Keep the source notes alongside each finding | A quote is fast to inspect. Its full source is necessary when a short excerpt leaves out a condition or correction. |
| Make the review a second, bounded call | A single veto is easy to evaluate against the original extraction. Both calls share model weights and can miss the same evidence. |
| Persist each stage in SQLite | A retry can pick up from the last committed stage. The database fits a local workbench operated by one person. |
| Require an operator to attest to each criterion | The reviewer sees the model's recommendation, and only the operator can record the final approval. |

## Related approaches

- [Anthropic, Building Effective Agents](https://www.anthropic.com/research/building-effective-agents). The evaluator pattern motivated separating the extraction and review roles. This system executes one bounded review instead of an iterative rewrite loop.
- [LangGraph, Thinking in LangGraph](https://docs.langchain.com/oss/javascript/langgraph/thinking-in-langgraph). Persistence and interrupts motivate the checkpoint and operator-decision boundaries. A small fixed state machine keeps the transaction invariants visible in SQL.
- [n8n, Human review for AI tool calls](https://docs.n8n.io/advanced-ai/human-in-the-loop-tools/). Approval routing is an existing workflow capability. The project focuses on a domain-specific evidence contract and paired evaluation, with the approval gate in the transaction layer.
- [Yao et al., τ-bench](https://arxiv.org/abs/2406.12045). The benchmark motivates evaluating resulting state and policy adherence. This project uses short labeled release packets and measures readiness and failure separately. It does not reproduce τ-bench tasks or metrics.
