# PRD — ArchGuard: Multi-Agent Architecture Validation Pipeline

| | |
|---|---|
| **Document** | Product Requirements Document (PRD) |
| **Product** | ArchGuard — AI Architecture Validation & Assurance Pipeline |
| **Version** | 0.1 (Draft for review) |
| **Status** | Proposed |
| **Owner** | Srinivas A N |
| **Lifecycle phase** | Phase 2 — Provisioning (extends the "Policy & compliance check / Deployment gate" use case) |
| **Parent initiative** | *AI Across the Infrastructure Lifecycle* (project proposal) |
| **Last updated** | 23 June 2026 |

---

## 1. Executive summary

ArchGuard is a multi-agent pipeline that ingests an architecture diagram and returns a defensible, evidence-backed verdict on whether the design is sound: whether it aligns with AWS best practice, satisfies the organisation's compliance obligations, moves data appropriately, and is free of material security exposure. Where the design falls short, ArchGuard returns prioritised, actionable remediation — including Infrastructure-as-Code (IaC) snippets — rather than a bare pass/fail.

The pipeline decomposes the review into specialised agents (parsing, AWS Well-Architected, compliance, data-flow, security/threat-modelling, remediation) coordinated by an orchestrator. This mirrors the way a senior architecture review board operates — a cloud architect, a compliance officer, a data engineer and a security lead each examine the same design through their own lens, then converge on a single decision.

ArchGuard slots directly into the Provisioning phase of the parent proposal as an enhanced **deployment gate**: a design that fails review is blocked (or flagged for human approval) before it reaches Terraform/ArgoCD apply.

---

## 2. Background & problem statement

Architecture reviews today are manual, slow, and inconsistent. They depend on the availability and mood of a small number of senior reviewers, who each apply their own mental checklist. The consequences:

- **Inconsistency.** Two reviewers reach different conclusions on the same diagram. Standards are applied unevenly across teams.
- **Coverage gaps.** A reviewer strong on networking may miss a data-residency violation; a security reviewer may not catch a cost or reliability anti-pattern.
- **Latency.** Reviews queue for days, becoming a bottleneck on delivery — exactly the "toil" the parent proposal targets.
- **No durable evidence.** Findings live in meeting notes and review comments, not in a structured, auditable record that maps to named controls.
- **Reactive remediation.** Issues surface in production (or in an audit) rather than at design time, when they are cheapest to fix.

The parent proposal already commits to a CI/CD policy-and-compliance gate using OPA/Checkov. That gate validates *generated IaC* against rules. ArchGuard addresses the layer above it: validating the *design intent* expressed as an architecture diagram, before code exists — catching structural problems that line-level IaC scanning cannot see (e.g., a missing trust boundary, an unencrypted cross-account data flow, a single-AZ critical path).

---

## 3. Goals & non-goals

### 3.1 Goals

- **G1.** Accept an architecture diagram in common formats and produce a structured, normalised model of it.
- **G2.** Evaluate the design against the **AWS Well-Architected Framework** (six pillars) and surface pillar-level findings.
- **G3.** Evaluate the design against a **configurable compliance profile** (e.g., CIS AWS Foundations, NIST 800-53, ISO 27001, SOC 2, PCI-DSS, HIPAA, GDPR, RBI/SEBI for financial-services contexts).
- **G4.** Validate **data flows**: encryption in transit/at rest, data-classification propagation, residency, egress boundaries, and segmentation.
- **G5.** Identify **peripheral and perimeter security risks** via structured threat modelling (STRIDE) and attack-surface analysis.
- **G6.** Produce a single **verdict** (Pass / Pass-with-conditions / Fail) with a transparent score and the evidence behind it.
- **G7.** For every material finding, emit **prioritised remediation** with concrete fixes and IaC snippets where applicable.
- **G8.** Operate as a **deployment gate** — callable from CI/CD and from an interactive UI.

### 3.2 Non-goals (v1)

- **NG1.** ArchGuard does not *generate* architectures from scratch; it validates a supplied design. (Generation is a candidate for a later release.)
- **NG2.** ArchGuard does not replace human accountability for high-risk (P1-equivalent) designs; it informs a human approver.
- **NG3.** v1 targets **AWS** as the primary cloud. Azure/GCP rule packs are a roadmap item, not v1 scope.
- **NG4.** ArchGuard does not perform live runtime scanning of deployed infrastructure (that is covered by the proposal's AIOps/Security phases). It reasons about *design*, not running state.
- **NG5.** No automatic, unattended remediation-apply in v1. ArchGuard recommends; humans (or a separate, gated automation) apply.

---

## 4. Success metrics

| Metric | Baseline (manual) | Target (v1) |
|---|---|---|
| Time to first review verdict | 2–5 business days | < 10 minutes |
| Review coverage (checks applied per design) | Variable, reviewer-dependent | 100% of active rule catalogue |
| Critical/High issues caught at design time | Unknown / leaked to prod | ≥ 85% caught pre-deploy |
| False-positive rate on findings | n/a | < 15% (measured against reviewer adjudication) |
| Reviewer effort per design | 2–4 hours | < 30 min (adjudication only) |
| Audit evidence completeness | Ad hoc | Structured record per review, control-mapped |

Acceptance for v1: on a labelled corpus of ≥ 50 historical designs, ArchGuard reproduces the human reviewer's *block/allow* decision with ≥ 90% agreement, with a false-negative rate on Critical findings of < 5%.

---

## 5. Users & personas

- **Cloud / platform architect** — submits designs, consumes the verdict and remediation, adjudicates findings.
- **Security / GRC lead** — owns the compliance profile, reviews security findings, signs off on exceptions.
- **Delivery engineer** — hits the gate in CI/CD; needs fast, specific, fixable feedback.
- **Engineering leadership** — consumes aggregate trends (common failure modes, mean time-to-green, gate pass rate).
- **Auditor (internal/external)** — consumes the structured, control-mapped evidence record.

---

## 6. Scope — inputs & outputs

### 6.1 Supported inputs

| Input type | Examples | Handling |
|---|---|---|
| Diagram image | PNG, JPG, SVG of a draw.io / Lucidchart / Excalidraw / whiteboard diagram | Vision model + OCR → component & edge extraction |
| Structured diagram | draw.io XML (`.drawio`), Mermaid, PlantUML, C4 model | Parsed deterministically, no vision needed |
| IaC-as-source-of-truth | Terraform plan/HCL, CloudFormation, CDK synth output | Parsed into the canonical model directly |
| Cloud export | AWS Application Composer / Perspective export, account topology JSON | Mapped to canonical model |
| Context metadata | Data classification, environment (prod/non-prod), region(s), compliance profile, business criticality | Supplied alongside the diagram; drives rule selection |

> A diagram alone is often under-specified. ArchGuard treats missing attributes (e.g., "is this bucket encrypted?") as **explicit unknowns** and either (a) asks for them, or (b) flags them as findings with an assumption stated — never silently assumes "safe".

### 6.2 Outputs

- **Verdict object** — `PASS` / `PASS_WITH_CONDITIONS` / `FAIL`, overall score, per-pillar and per-domain scores.
- **Findings list** — each with severity, category, affected components, the violated rule/control, evidence, and confidence.
- **Remediation plan** — prioritised fixes, each with rationale, reference, effort estimate, and (where applicable) an IaC snippet.
- **Structured review record** — machine-readable JSON for audit + a human-readable report (Markdown/PDF).
- **Gate decision** — `allow` / `block` / `require_human_approval`, consumable by CI/CD.

---

## 7. System overview

ArchGuard is an orchestrated graph of agents. The orchestrator parses once, fans out to four specialist validators in parallel, then converges on synthesis and remediation.

```
                         ┌──────────────────────────┐
   Diagram + context ───▶│   Orchestrator (LangGraph)│
                         └────────────┬─────────────┘
                                      │
                          ┌───────────▼────────────┐
                          │  A1 · Ingestion &       │
                          │     Normalisation Agent │
                          │  (diagram → canonical   │
                          │   architecture model)   │
                          └───────────┬────────────┘
                                      │  canonical model (graph)
              ┌───────────────┬───────┴────────┬────────────────┐
              ▼               ▼                ▼                 ▼
        ┌───────────┐   ┌───────────┐   ┌────────────┐   ┌────────────┐
        │ A2 · AWS  │   │ A3 ·      │   │ A4 · Data  │   │ A5 ·       │
        │ Well-     │   │ Compliance│   │ Flow       │   │ Security & │
        │Architected│   │ & Industry│   │ Validation │   │ Threat     │
        │ Agent     │   │ Standards │   │ Agent      │   │ Modelling  │
        │           │   │ Agent     │   │            │   │ Agent      │
        └─────┬─────┘   └─────┬─────┘   └─────┬──────┘   └─────┬──────┘
              │ findings      │ findings      │ findings       │ findings
              └───────────────┴───────┬───────┴────────────────┘
                                      ▼
                          ┌────────────────────────┐
                          │  A6 · Synthesis &       │
                          │     Remediation Agent   │
                          │  (dedupe, score, verdict│
                          │   prioritised fixes)    │
                          └───────────┬────────────┘
                                      ▼
                       Verdict · Report · Gate decision
                                      │
                          (P1-equivalent / FAIL) → Human-in-the-loop approval
```

**Why multi-agent rather than one large prompt?** Separation of concerns gives each agent a focused rule context (improving precision and reducing hallucination), enables parallelism (lower latency), allows independent versioning of rule packs, and produces self-contained, auditable evidence per domain. It also maps cleanly onto how real review boards are structured.

---

## 8. The canonical architecture model

All agents reason over a single normalised representation produced by A1. This is the contract that decouples *parsing* from *evaluation*.

**Graph schema (conceptual):**

- **Nodes (components)** — `id`, `label`, `type` (compute | storage | datastore | network | identity | edge/CDN | queue/stream | external | managed-service), `aws_service` (e.g., `ec2`, `s3`, `rds`, `lambda`, `alb`, `apigw`, `dynamodb`), and attributes: `encryption_at_rest`, `public_exposure`, `multi_az`, `iam_role`, `data_classification_handled`, `region`, `account`, `config{}`.
- **Edges (connections / data flows)** — `source`, `target`, `direction`, `protocol`, `port`, `encryption_in_transit`, `auth_mechanism`, `data_classification`, `is_cross_account`, `is_cross_region`, `is_egress_to_internet`.
- **Boundaries (trust zones)** — VPC, subnet (public/private/isolated), security group, account, region, on-prem vs cloud, DMZ. Boundaries are first-class so the data-flow and security agents can reason about what crosses them.
- **Unknowns** — every attribute that could not be determined from the input is recorded with `value: UNKNOWN` and a `source: inferred|missing` tag.

**Confidence:** A1 attaches an extraction-confidence score per node/edge. Low-confidence extractions are surfaced to the user for confirmation and never silently drive a Critical finding.

---

## 9. Agent specifications

Each agent has a stable contract: **input**, **responsibilities**, **key checks**, **tools/models**, **output**, **failure handling**.

### 9.1 A1 — Ingestion & Normalisation Agent

- **Input:** raw diagram (image or structured) + context metadata.
- **Responsibilities:** detect input type; for images, run vision + OCR to identify components, labels, icons (AWS service icons), and connectors; for structured inputs, parse deterministically; resolve labels to AWS service types; build the canonical model; mark unknowns; emit extraction confidence.
- **Key checks:** completeness (are there dangling edges? unlabelled nodes?), icon→service disambiguation, boundary inference (grouping/containers → trust zones).
- **Tools/models:** multimodal LLM (Claude / GPT-4o per the proposal stack) for vision; deterministic parsers for draw.io/Mermaid/PlantUML/Terraform; an AWS service ontology/lookup.
- **Output:** canonical architecture model (JSON graph) + extraction report.
- **Failure handling:** if confidence is below threshold or the diagram is unreadable, return a structured clarification request rather than guessing.

### 9.2 A2 — AWS Well-Architected Agent

- **Input:** canonical model.
- **Responsibilities:** evaluate the design against the six pillars of the AWS Well-Architected Framework and emit pillar-scored findings.
- **Pillars & representative checks:**
  - **Operational Excellence** — observability present (metrics/logs/traces); deployment/rollback path; IaC-managed.
  - **Security** — least-privilege IAM; encryption at rest/in transit; secrets management (no hard-coded creds); private subnets for data tiers; WAF/shield on public edges; no overly-permissive security groups (e.g., `0.0.0.0/0` to sensitive ports).
  - **Reliability** — multi-AZ for critical components; no single points of failure; health checks; backup/DR posture; quotas considered.
  - **Performance Efficiency** — right-sized compute; appropriate data store for access pattern; caching/CDN where warranted.
  - **Cost Optimisation** — managed vs self-managed trade-off; obvious over-provisioning; lifecycle policies on storage; serverless candidates.
  - **Sustainability** — region carbon-awareness; right-sizing; managed services that improve utilisation.
- **Tools/models:** LLM reasoning grounded by a curated AWS Well-Architected rule pack (versioned); deterministic graph checks (e.g., "is there a single-AZ node on a critical path?").
- **Output:** findings tagged by pillar, each with severity, evidence, and a Well-Architected reference.
- **Failure handling:** UNKNOWN attributes produce `INFO`/`MEDIUM` "cannot verify" findings, not silent passes.

### 9.3 A3 — Compliance & Industry Standards Agent

- **Input:** canonical model + active compliance profile (from context metadata).
- **Responsibilities:** map the design to the controls in the selected framework(s) and identify violations and gaps.
- **Supported frameworks (rule packs, configurable):** CIS AWS Foundations Benchmark, NIST 800-53, ISO/IEC 27001, SOC 2, PCI-DSS, HIPAA, GDPR, and finance-sector profiles (RBI / SEBI) for regulated workloads.
- **Key checks:** encryption mandates; logging/audit-trail requirements (e.g., CloudTrail equivalent in design); network segmentation requirements; data-residency constraints; access-control and MFA expectations; retention/disposal requirements.
- **Tools/models:** LLM grounded by control-mapped rule packs; each finding carries the **specific control ID** it maps to (this is what makes the output audit-grade).
- **Output:** control-mapped findings + a coverage matrix (which mandated controls are satisfied / violated / unverifiable).
- **Failure handling:** if no profile is supplied, default to a baseline (CIS + org default) and state the assumption explicitly.

### 9.4 A4 — Data Flow Validation Agent

- **Input:** canonical model (edges + boundaries + data classifications).
- **Responsibilities:** verify that data moves appropriately across the design.
- **Key checks:**
  - **Encryption in transit** on every edge carrying sensitive data (no plaintext HTTP/unencrypted protocols for classified data).
  - **Classification propagation** — sensitive data must not flow into a lower-classification or less-protected zone without a control (tokenisation/masking).
  - **Residency** — classified data must not cross prohibited region/geography boundaries.
  - **Egress control** — no unmanaged path from a private/sensitive tier directly to the internet; egress is via controlled gateways.
  - **Segmentation** — data tier reachable only from app tier, not directly from edge; no flat network for sensitive stores.
  - **PII handling** — PII reaches only components rated to hold it; disposal/retention path exists.
  - **Flow integrity** — no orphaned sinks, no dead-ends for critical flows, no implied data duplication into uncontrolled stores.
- **Tools/models:** graph traversal/reachability analysis + LLM for classification reasoning.
- **Output:** per-flow findings with the offending path highlighted.
- **Failure handling:** missing classification → flagged as a finding ("data classification not specified for flow X"), not assumed public/non-sensitive.

### 9.5 A5 — Security & Threat-Modelling Agent

- **Input:** canonical model (with emphasis on boundaries, exposure, identity).
- **Responsibilities:** identify peripheral/perimeter security risks and model threats systematically.
- **Method — STRIDE per element & per flow:**
  - **S**poofing — authentication on every trust-boundary crossing; identity federation; no anonymous access to sensitive endpoints.
  - **T**ampering — integrity controls; signed artefacts; immutable logs.
  - **R**epudiation — audit logging on privileged actions.
  - **I**nformation disclosure — encryption, least-exposure, no public data stores.
  - **D**enial of service — rate limiting, WAF, autoscaling, DDoS protection at the edge.
  - **E**levation of privilege — least-privilege IAM, no wildcard policies, blast-radius containment, network segmentation.
- **Additional checks:** attack-surface enumeration (every internet-facing entry point); exposed management planes (SSH/RDP/DB ports open to the world); secrets in transit/at rest; supply-chain/edge dependencies; missing perimeter controls (WAF/Shield/API gateway); over-broad trust relationships across accounts.
- **Tools/models:** LLM threat-modelling grounded by a STRIDE rule pack + deterministic exposure checks on the graph; optional enrichment from a CVE/known-misconfig knowledge source.
- **Output:** threat findings mapped to STRIDE category, affected element, attack scenario, and severity.
- **Failure handling:** conservative — ambiguous exposure is treated as a risk and surfaced for confirmation.

### 9.6 A6 — Synthesis & Remediation Agent

- **Input:** findings from A2–A5 + canonical model.
- **Responsibilities:** deduplicate and cluster overlapping findings; resolve conflicts; compute scores and the overall verdict; generate prioritised remediation.
- **Key behaviours:**
  - **Dedup/cluster** — the same root cause (e.g., "RDS publicly exposed") may be reported by A2, A3, and A5; collapse into one finding with multiple control references.
  - **Severity reconciliation** — take the highest justified severity; record dissent.
  - **Scoring & verdict** — see §10.
  - **Remediation** — for each finding: plain-English fix, *why* it matters (linked control/pillar), an **IaC snippet** (Terraform/CloudFormation) where the fix is codifiable, effort estimate (Low/Med/High), and priority rank.
- **Tools/models:** LLM for synthesis and remediation drafting; a remediation-pattern library keyed by finding type.
- **Output:** verdict object + findings + remediation plan + report.
- **Failure handling:** if agents disagree irreconcilably on a Critical item, the verdict defaults to `FAIL` / `require_human_approval`.

### 9.7 Orchestrator

- **Responsibilities:** manage the agent graph (LangGraph), enforce the parse→fan-out→synthesise flow, handle retries/timeouts per agent, aggregate telemetry, and emit the gate decision. Routes P1-equivalent or `FAIL` outcomes to the human-in-the-loop approval step before any downstream automation proceeds.
- **State:** the canonical model + accumulating findings are the shared state passed between nodes.

---

## 10. Scoring, verdict & "fool-proof" definition

"Fool-proof" is operationalised, not claimed absolutely. A design earns **PASS** when it clears the bar across every domain:

- **Severity ladder:** `CRITICAL` (blocks), `HIGH` (blocks unless explicitly waived), `MEDIUM`, `LOW`, `INFO`.
- **Domain scores:** each of the six WAF pillars + compliance + data-flow + security produces a 0–100 score derived from weighted open findings.
- **Overall score:** weighted aggregate (weights configurable; Security and Compliance weighted highest for regulated workloads).

| Verdict | Condition |
|---|---|
| **PASS** | No open `CRITICAL` or `HIGH`; overall score ≥ pass threshold (default 80); no unresolved Critical UNKNOWNs. |
| **PASS_WITH_CONDITIONS** | No `CRITICAL`; one or more `HIGH`/`MEDIUM` open but each has an accepted remediation plan or signed exception. |
| **FAIL** | Any open `CRITICAL`, or score below threshold, or unverifiable Critical control. |

**Gate mapping:** `PASS` → `allow`; `PASS_WITH_CONDITIONS` → `allow` (CI) but record conditions / optionally `require_human_approval`; `FAIL` → `block`.

The verdict always ships with its evidence: every point deducted traces to a specific finding, control, or pillar. No black-box score.

---

## 11. Remediation output (contract)

Each remediation item contains:

- `finding_id`, `title`, `severity`, `priority_rank`
- `affected_components` (canonical IDs)
- `why_it_matters` — linked pillar / control ID / STRIDE category
- `recommended_fix` — plain English
- `iac_snippet` — Terraform / CloudFormation where codifiable (else `null`)
- `reference` — AWS Well-Architected / CIS / NIST / etc. citation
- `effort` — Low / Medium / High
- `validation_hint` — how to confirm the fix closes the finding (e.g., "re-run gate" or a Checkov/OPA rule it should now pass)

This dovetails with the proposal's existing OPA/Checkov CI gate: ArchGuard remediation can name the exact policy a corrected design should satisfy downstream.

---

## 12. End-to-end sequence

1. Engineer submits diagram + context (or CI triggers on a PR containing a design/IaC change).
2. Orchestrator invokes **A1**; canonical model + extraction confidence produced. Low-confidence/unknowns → optional clarification loop.
3. Orchestrator fans out to **A2–A5** in parallel; each returns domain findings.
4. **A6** dedupes, scores, decides the verdict, drafts remediation, renders the report.
5. Orchestrator emits the gate decision. `FAIL` / P1-equivalent → human approver notified (Slack/ServiceNow per proposal stack) for sign-off or exception.
6. Structured record persisted for audit; metrics emitted to the observability stack.

---

## 13. Technical stack (aligned to the parent proposal)

| Concern | Choice | Notes |
|---|---|---|
| Orchestration | **LangGraph** | Already named in the proposal's Procurement/Provisioning orchestration layer. |
| Reasoning / vision | **Claude / GPT-4o** via LLM API | Shared "LLM API" backbone in the reference architecture. |
| Deterministic policy | **OPA / Checkov** | Reuse the CI/CD gate; ArchGuard sits above it on design intent. |
| Rule packs & ontology | Versioned rule repositories (WAF, CIS, NIST, STRIDE) + AWS service ontology | Each pack independently versioned and testable. |
| Vector store (rule retrieval) | **Pinecone** | Per the shared AI platform; grounds agents in the correct control text. |
| Diagram parsing | draw.io XML / Mermaid / PlantUML / Terraform parsers | Deterministic path avoids vision where possible. |
| Persistence | **PostgreSQL** (records) + **S3** (artefacts) | Matches the platform data layer. |
| Surfacing | **Streamlit** UI + **Backstage** IDP plugin + CI/CD gate | Three entry points: portal, IDP, pipeline. |
| Notifications / HITL | **Slack / ServiceNow / PagerDuty** | Reuse existing integration layer. |
| Observability | OpenTelemetry → Grafana | Latency, pass rate, false-positive rate dashboards. |

---

## 14. Interfaces

- **REST/gRPC API** — `POST /reviews` (diagram + context) → review object; `GET /reviews/{id}`; `GET /reviews/{id}/report`.
- **CI/CD gate** — pipeline step returns non-zero on `block`; posts the report as a PR comment/check.
- **IDP plugin** — Backstage card showing latest verdict per component/system.
- **UI** — Streamlit app for submission, adjudication, exception management, and trend dashboards.

---

## 15. Human-in-the-loop

Consistent with the parent proposal's stance on P1 automation, ArchGuard never auto-blocks-and-forgets high-stakes designs in a vacuum:

- `FAIL` on a production / business-critical design → routed to a named approver before downstream automation proceeds.
- Reviewers can **accept**, **waive (with reason + expiry)**, or **reject** individual findings; waivers are logged and feed the false-positive metric.
- Adjudications are training signal for tuning rule packs and confidence thresholds.

---

## 16. Non-functional requirements

- **Latency:** p50 < 5 min, p95 < 10 min for a typical design (≤ ~60 components).
- **Determinism:** identical input + rule-pack version ⇒ identical verdict. Rule-pack versions are pinned and recorded per review.
- **Auditability:** every review is reproducible from its stored canonical model + rule-pack versions.
- **Extensibility:** new rule packs / frameworks added without code changes to agents.
- **Scalability:** parallel agent execution; horizontal scaling of the orchestrator for concurrent reviews.
- **Cost:** token budget per review monitored; deterministic parsers preferred over vision to control LLM spend.

---

## 17. Security & privacy of ArchGuard itself

- Submitted diagrams may reveal sensitive topology; treat as confidential — encrypt at rest/in transit, restrict access, retain per policy.
- For air-gapped / highly-sensitive contexts, support a self-hosted model-serving path (Seldon) per the proposal's on-prem deployment model, avoiding external LLM calls.
- No diagram content is used to train external models.

---

## 18. Risks & mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| **Hallucinated findings** (LLM invents a violation) | False positives erode trust | Ground every finding in a retrieved rule/control; require evidence + confidence; deterministic checks for structural facts; track FP rate. |
| **Missed Critical issue** (false negative) | False sense of safety — the worst failure mode | Conservative defaults on unknowns; "fail-closed" on ambiguity; mandatory human sign-off on prod FAILs; red-team the rule packs. |
| **Diagram under-specification** | Garbage-in | Explicit UNKNOWN handling + clarification loop; never assume "safe". |
| **Vision mis-extraction** | Wrong model → wrong verdict | Prefer structured inputs; surface low-confidence extractions for confirmation. |
| **Rule-pack drift / staleness** | Outdated standards | Versioned packs with review cadence; verdicts record pack version. |
| **Over-blocking** | Becomes a delivery bottleneck | `PASS_WITH_CONDITIONS` lane; waivers with expiry; tune thresholds on adjudication data. |

---

## 19. Phased delivery

| Phase | Scope | Outcome |
|---|---|---|
| **P0 — Spike (3–4 wks)** | A1 (structured inputs only) + A2 (AWS WAF Security pillar) + minimal A6; CLI output | Prove the canonical-model contract and end-to-end flow on real designs. |
| **P1 — MVP gate (6–8 wks)** | All six pillars in A2; A3 with CIS baseline; A4 core flows; A5 STRIDE core; verdict + remediation; CI/CD gate + Streamlit | Usable deployment gate for one pilot team. |
| **P2 — Hardening (6–8 wks)** | Vision ingestion (image diagrams); full compliance profiles incl. finance (RBI/SEBI); IaC remediation snippets; HITL + exceptions; dashboards | Org-wide rollout, audit-grade evidence. |
| **P3 — Roadmap** | Multi-cloud rule packs (Azure/GCP); architecture *generation*; auto-remediation PRs behind approval | Beyond v1. |

This maps onto the parent roadmap as a **Tier-1/Tier-2 Provisioning** capability — a low-to-medium-effort quick win that strengthens the existing policy-and-compliance gate.

---

## 20. Open questions

1. **Compliance profile ownership** — does GRC own and version the control rule packs, or platform engineering?
2. **Default framework** when none is specified — CIS-only, or CIS + an org baseline?
3. **Waiver authority** — who can approve a `HIGH` waiver, and what is the default expiry?
4. **Source of truth** — when both a diagram and its Terraform exist and disagree, which wins? (Proposed: IaC wins; flag the divergence.)
5. **Scope of "industry standards"** — confirm the exact framework set required for the first regulated workloads.
6. **Self-hosted LLM** — is an on-prem model path required for v1, or deferred to P2?

---

## 21. Appendix A — Illustrative finding & remediation

**Finding (clustered):** Public RDS instance in a public subnet, unencrypted at rest, security group allows `0.0.0.0/0:5432`.

- **Severity:** CRITICAL
- **Reported by:** A2 (Security pillar), A3 (CIS 2.3.x / PCI-DSS), A4 (sensitive store in public zone), A5 (Information Disclosure, Elevation of Privilege)
- **Why it matters:** customer data store directly reachable from the internet and unencrypted — violates least-exposure, encryption-at-rest mandates, and network-segmentation controls.
- **Recommended fix:** move RDS to an isolated private subnet; restrict the security group to the app-tier SG only; enable storage encryption (KMS); enforce TLS in transit.
- **IaC hint (Terraform):** `publicly_accessible = false`; `storage_encrypted = true`, `kms_key_id = <key>`; security-group ingress from `app_sg_id` on 5432 only; place in `private_subnet_ids`.
- **Reference:** AWS Well-Architected — Security pillar (data protection, network protection); CIS AWS Foundations.
- **Effort:** Medium · **Validation:** re-run gate; design should now pass the corresponding Checkov/OPA data-protection policies.

---

## 22. Appendix B — Verdict object (shape)

```json
{
  "review_id": "uuid",
  "verdict": "FAIL",
  "overall_score": 62,
  "scores": {
    "pillars": { "security": 40, "reliability": 75, "operational_excellence": 70,
                 "performance": 80, "cost": 78, "sustainability": 82 },
    "compliance": 55, "data_flow": 60, "security_threat": 38
  },
  "gate_decision": "block",
  "rule_pack_versions": { "waf": "2026.05", "cis": "3.0.0", "stride": "1.4" },
  "findings": [ { "id": "F-001", "severity": "CRITICAL", "category": "security",
                  "components": ["rds-prod-1"], "controls": ["CIS-2.3.2", "PCI-1.2"],
                  "confidence": 0.96, "evidence": "..." } ],
  "remediation": [ { "finding_id": "F-001", "priority_rank": 1, "effort": "Medium",
                     "iac_snippet": "..." } ],
  "human_approval_required": true
}
```
