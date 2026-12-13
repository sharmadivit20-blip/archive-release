# Design research

[Attention Dynamics](https://github.com/sharmadivit20-blip/attention-dynamics/tree/1bfc89e) demonstrates recommendation modeling, simulation, and a MovieLens backtest. [Watch Time Audit](https://github.com/sharmadivit20-blip/watch-time-audit/tree/373d8e2) demonstrates event ingestion, SQL analytics, experimental design, and an interactive report. For a third project, I chose a transactional review application to add model integration, operational state, and recovery evidence. The recording and metadata handoff is the concrete domain.

| Concept | Decision |
|---|---|
| Archive release desk | Each case has a concrete disposition, inspectable sources, reversible review stages, and a final approval boundary. |
| General-purpose document assistant | Retrieval and question answering would give weaker evidence of durable workflow behavior. |
| Recruiting or outreach automation | Candidate data and external actions would increase privacy and evaluation burdens while making a portfolio demo harder to reproduce. |

| Role reviewed | Portfolio connection |
|---|---|
| [OCBridge.ai Applied AI & Data Infrastructure](https://career.ucf.edu/jobs/ocbridge-ai-applied-ai-data-infra-intern/) | Typed ingestion and validation, infrastructure for model-driven workflows, and reviewable records. |
| [Arrivolution AI & Automation](https://careerservices.nsu.edu/jobs/arrivolution-go-to-market-engineer-intern-ai-automation/) | Turning a domain handoff into a repeatable workflow with explicit exception routing. |
| [FlexGen AI/ML Software Engineering](https://career.calvin.edu/jobs/flexgen-software-engineering-intern-ai-ml-summer-2027/) | Applied ML software, integration testing, and diagnosing failures in operational flows. |
| [Prompt Driven AI Engineering](https://careers.sdstate.edu/jobs/prompt-driven-ai-engineering-intern/) | Model integration, workflow implementation and reliability tests. |
| [GEICO TDP Software and AI](https://geico.wd1.myworkdayjobs.com/en-US/External/job/TDP-Software-and-AI-Internship_R0067024) | API design, state transitions, business constraints, and verification. |
| [OpenSesame Software Engineering](https://job-boards.greenhouse.io/opensesame/jobs/8418272) | An end-to-end product with a verified browser workflow and an applied AI feature. |
| Thrive.exe | A public role description could not be verified. No role-specific requirement was inferred. |

### Prior work and alternatives

- [Anthropic, Building Effective Agents](https://www.anthropic.com/research/building-effective-agents). The evaluator pattern motivated separating the extraction and review roles. This system executes one bounded review instead of an iterative rewrite loop.
- [LangGraph, Thinking in LangGraph](https://docs.langchain.com/oss/javascript/langgraph/thinking-in-langgraph). Persistence and interrupts motivate the checkpoint and operator-decision boundaries. A small fixed state machine keeps the transaction invariants visible in SQL.
- [n8n, Human review for AI tool calls](https://docs.n8n.io/advanced-ai/human-in-the-loop-tools/). Approval routing is an existing workflow capability. The project focuses on a domain-specific evidence contract and paired evaluation, with the approval gate in the transaction layer.
- [Yao et al., τ-bench](https://arxiv.org/abs/2406.12045). The benchmark motivates evaluating resulting state and policy adherence. This project uses short labeled release packets and measures readiness and failure separately. It does not reproduce τ-bench tasks or metrics.
