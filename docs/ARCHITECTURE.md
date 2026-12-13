# Architecture

```mermaid
flowchart TD
    UI["Review desk"] --> API["FastAPI"]
    API --> DB["SQLite case and event log"]
    API --> Flow["Stage coordinator"]
    Flow --> Extract["Evidence extractor"]
    Extract --> Gate["Typed output and exact quote checks"]
    Gate --> DB
    DB --> Review["Release reviewer"]
    Review --> Flow
    Flow --> DB
    UI --> Decision["Explicit operator decision"]
    Decision --> API
```

```mermaid
stateDiagram-v2
    [*] --> Extract
    Extract --> Review: Valid evidence checkpoint
    Review --> Ready: Reviewer recommends and all criteria clear
    Review --> Held: Reviewer or criteria gate holds
    Extract --> Extract: Retry after failure or expired lease
    Review --> Review: Retry from saved findings
    Ready --> Approved: Operator approves
    Ready --> Rejected: Operator rejects
    Held --> Rejected: Operator returns packet
```

The two model roles share a provider but have distinct prompts and typed output. The reviewer sees the persisted extraction and original case sources. The model input has a fixed maximum of three notes and a single case. Cross-case context is excluded by the SQL lookup. The reviewer can veto an extraction, and every recommendation still needs an operator decision. Two roles using one model can make correlated mistakes.

The application stores normalized notes, findings, review, decision, and stage events. Each claim commits before model inference. The result and its corresponding event commit together. A 90-second lease allows an interrupted stage to be reclaimed. A unique claim token fences out stale writes even if an original inference finishes late. HTTP stage requests name the intended stage, so a replay cannot accidentally start the next stage. Inference may run twice after a lease expires. Database state transitions commit once per stage, and exact decision replays return the original outcome. Held packets can be rejected or submitted as a new case with updated notes.

| HTTP route | Behavior |
|---|---|
| GET /api/config | Display the active adapter |
| GET /api/cases | Return up to 50 recent case summaries |
| POST /api/cases | Ingest a title and one to three typed source notes |
| GET /api/cases/{id} | Read a consistent case and event snapshot |
| POST /api/cases/{id}/advance | Claim the stage named in the request |
| POST /api/cases/{id}/decision | Record an explicit approval or rejection with a note. Approval requires three operator attestations |

POST requests require the `X-Archive-Action: 1` header. Packet and decision requests use `application/json`. The API returns 409 for conflicting transitions, 404 for unknown cases, and 422 for invalid data. Inference failures leave the current stage available for retry and increment a counter. Server logs identify the case, stage, and exception class without logging any of the source notes or model output. The workbench displays evidence quotations for clear and held findings. An unknown finding displays its status and the original source for manual review.

### Trust boundaries

Source text is untrusted. Models cannot call tools, change case state, approve a case, or publish media. Quote matching proves that a string occurs in a source of the right type. Semantic entailment, completeness, and document authenticity require review. Browser rendering uses text nodes for case and model content. Host and origin checks plus a custom mutation header limit cross-site browser requests. The deployment assumes a trusted local operating-system user. Any local process with access to the API or database can act as that operator. The event log is operational evidence and can be modified by a user with database access. The app has no user accounts, retention management, signed approval records, or multi-user deployment controls.
