# ARCHITECTURE — ArchGuard Folder Structure & Module Boundaries

| | |
|---|---|
| **Companion to** | PRD — ArchGuard: Multi-Agent Architecture Validation Pipeline |
| **Purpose** | Define the repository layout, what lives where, and the module boundaries between agents, the orchestrator, rule packs, and interfaces. |
| **Version** | 0.1 |
| **Status** | Proposed |

---

## 1. Design principles

1. **The canonical model is the contract.** Parsing is decoupled from evaluation. Every agent reads/writes the canonical architecture model and nothing else crosses agent boundaries.
2. **Rule packs are data, not code.** Standards (AWS WAF, CIS, NIST, STRIDE…) live as versioned, declarative content under `rule_packs/`, never hard-coded inside agents.
3. **Agents are isolated and independently testable.** Each of A1–A6 is its own package with a stable input/output schema, its own prompts, and its own tests.
4. **Deterministic-first.** Parsers and graph checks are pure Python; LLM calls are confined to clearly marked modules so they can be mocked and budgeted.
5. **One repo, clear seams.** A monorepo with strict internal boundaries — easy to reason about, deploy as services later if needed.

---

## 2. Top-level tree

```
archguard/
├── README.md
├── ARCHITECTURE.md                  # this document
├── AI_RULES.md                      # runtime + development constraints
├── PLAN.md                          # single-step milestone plan
├── pyproject.toml                   # deps, tooling, lint/test config
├── Makefile                         # make setup | test | eval | run | gate
├── .env.example                     # required env vars (no secrets committed)
├── docker-compose.yml               # local stack: postgres, vector db, app
├── .github/
│   └── workflows/
│       ├── ci.yml                   # lint, type-check, unit + integration tests
│       ├── eval.yml                 # runs the labelled-corpus eval harness
│       └── release.yml              # build, version pin, publish image
│
├── config/                          # runtime configuration (data, not code)
│   ├── settings.yaml                # thresholds, timeouts, model routing
│   ├── weights.yaml                 # pillar/domain scoring weights
│   └── compliance_profiles/         # selectable profiles → which packs apply
│       ├── default.yaml
│       ├── pci_dss.yaml
│       ├── hipaa.yaml
│       └── finance_in_rbi_sebi.yaml
│
├── rule_packs/                      # ★ versioned standards as data
│   ├── README.md                    # how packs are authored & versioned
│   ├── aws_well_architected/
│   │   ├── manifest.yaml            # pack id + semver (recorded in every verdict)
│   │   ├── operational_excellence.yaml
│   │   ├── security.yaml
│   │   ├── reliability.yaml
│   │   ├── performance.yaml
│   │   ├── cost.yaml
│   │   └── sustainability.yaml
│   ├── compliance/
│   │   ├── cis_aws_foundations/
│   │   ├── nist_800_53/
│   │   ├── iso_27001/
│   │   ├── soc2/
│   │   ├── pci_dss/
│   │   ├── hipaa/
│   │   ├── gdpr/
│   │   └── rbi_sebi/
│   ├── data_flow/
│   │   └── data_flow_rules.yaml     # encryption, residency, segmentation, egress
│   └── stride/
│       └── stride_rules.yaml        # threat patterns per element/flow
│
├── src/
│   └── archguard/
│       ├── __init__.py
│       │
│       ├── orchestrator/            # ★ LangGraph graph: parse → fan-out → synthesise
│       │   ├── graph.py             # node/edge wiring of A1..A6
│       │   ├── state.py             # shared state (canonical model + findings)
│       │   ├── routing.py           # verdict → allow/block/require_human_approval
│       │   └── hitl.py              # human-in-the-loop handoff triggers
│       │
│       ├── canonical/              # ★ the contract every agent shares
│       │   ├── model.py             # Node, Edge, Boundary, Unknown, Confidence
│       │   ├── schema.json          # JSON schema for the canonical model
│       │   └── validators.py        # structural integrity checks on the graph
│       │
│       ├── agents/
│       │   ├── base.py              # Agent ABC: run(model, ctx) -> Findings
│       │   ├── a1_ingestion/
│       │   │   ├── agent.py
│       │   │   ├── prompts/
│       │   │   └── normalise.py     # labels/icons → canonical, mark unknowns
│       │   ├── a2_well_architected/
│       │   │   ├── agent.py
│       │   │   ├── prompts/
│       │   │   └── checks.py        # deterministic graph checks per pillar
│       │   ├── a3_compliance/
│       │   │   ├── agent.py
│       │   │   ├── prompts/
│       │   │   └── coverage.py      # control-coverage matrix builder
│       │   ├── a4_data_flow/
│       │   │   ├── agent.py
│       │   │   ├── prompts/
│       │   │   └── reachability.py  # graph traversal for flow validation
│       │   ├── a5_security/
│       │   │   ├── agent.py
│       │   │   ├── prompts/
│       │   │   └── stride.py        # STRIDE per element/flow + attack surface
│       │   └── a6_synthesis/
│       │       ├── agent.py
│       │       ├── prompts/
│       │       ├── dedupe.py        # cluster overlapping findings by root cause
│       │       └── verdict.py       # severity reconciliation + final verdict
│       │
│       ├── parsers/                 # diagram/IaC → canonical (deterministic first)
│       │   ├── drawio.py
│       │   ├── mermaid.py
│       │   ├── plantuml.py
│       │   ├── terraform.py
│       │   ├── cloudformation.py
│       │   └── vision.py            # ONLY place image→graph extraction lives
│       │
│       ├── ontology/
│       │   └── aws_services.py      # icon/label → AWS service type resolution
│       │
│       ├── scoring/
│       │   ├── severity.py          # CRITICAL..INFO ladder
│       │   └── scorer.py            # weighted domain & overall scores
│       │
│       ├── remediation/
│       │   ├── builder.py           # finding → remediation item
│       │   ├── patterns/            # remediation-pattern library, keyed by finding
│       │   └── iac_templates/       # terraform/ snippets the builder fills in
│       │
│       ├── retrieval/
│       │   ├── store.py             # Pinecone client wrapper
│       │   └── grounding.py         # fetch the controls an agent must cite
│       │
│       ├── llm/
│       │   ├── client.py            # single chokepoint for Claude/GPT calls
│       │   ├── budget.py            # per-review token accounting
│       │   └── prompts_base.py      # shared prompt scaffolding
│       │
│       ├── reporting/
│       │   ├── verdict_object.py    # the JSON verdict shape (PRD App. B)
│       │   ├── markdown.py          # human-readable report
│       │   └── pdf.py
│       │
│       ├── api/
│       │   ├── server.py            # POST /reviews, GET /reviews/{id}, /report
│       │   └── models.py            # request/response DTOs
│       │
│       ├── gate/
│       │   └── ci_gate.py           # exit-code gate + PR comment for pipelines
│       │
│       └── common/
│           ├── config.py            # loads config/ + rule_packs/ manifests
│           ├── telemetry.py         # OpenTelemetry spans → Grafana
│           ├── errors.py
│           └── types.py             # Finding, Severity, Verdict, ReviewId
│
├── apps/
│   ├── streamlit_ui/                # submission, adjudication, dashboards
│   │   └── app.py
│   └── backstage_plugin/            # IDP card: latest verdict per system
│
├── interfaces/
│   └── openapi.yaml                 # API contract (source of truth for clients)
│
├── deploy/
│   ├── terraform/                   # ArchGuard's OWN infra (eat our own dog food)
│   ├── helm/
│   └── k8s/
│
├── evals/                           # ★ how we prove quality
│   ├── corpus/                      # ≥50 labelled historical designs
│   │   ├── designs/
│   │   └── labels/                  # expected verdict + expected findings
│   ├── harness.py                   # runs corpus, computes agreement / FP / FN
│   └── reports/                     # eval run outputs
│
├── tests/
│   ├── unit/                        # per-module, LLM mocked
│   ├── integration/                 # orchestrator end-to-end on fixtures
│   └── fixtures/                    # sample diagrams + expected canonical models
│
├── scripts/
│   ├── new_rule_pack.py             # scaffold a versioned rule pack
│   └── validate_rule_packs.py       # lint packs against their schema
│
└── docs/
    ├── canonical_model.md
    ├── rule_pack_authoring.md
    ├── adding_a_framework.md
    └── runbook.md
```

★ = the load-bearing modules; read these first.

---

## 3. Module responsibilities (quick reference)

| Path | Owns | Talks to |
|---|---|---|
| `orchestrator/` | Flow control, shared state, verdict→gate routing, HITL | All agents, `scoring/`, `reporting/` |
| `canonical/` | The shared graph model + its integrity | Everything (it is the contract) |
| `agents/a1_ingestion/` | Diagram → canonical model, unknowns, confidence | `parsers/`, `ontology/` |
| `agents/a2..a5/` | Domain findings (WAF / compliance / data-flow / security) | `canonical/`, `retrieval/`, `rule_packs/`, `llm/` |
| `agents/a6_synthesis/` | Dedupe, score, verdict, remediation | `scoring/`, `remediation/` |
| `parsers/` | Format-specific extraction; `vision.py` is the only image path | `canonical/`, `ontology/` |
| `rule_packs/` | Standards as versioned data | Read by agents via `retrieval/grounding.py` |
| `retrieval/` | Ground agents in the exact control text they must cite | Pinecone, `rule_packs/` |
| `llm/` | The single chokepoint for model calls + token budgeting | Claude/GPT API |
| `remediation/` | Fixes + IaC snippets per finding | `rule_packs/`, `iac_templates/` |
| `gate/` | CI/CD entry point | `api/` or orchestrator directly |
| `evals/` | Proof of quality against labelled data | Whole pipeline |

---

## 4. Boundary rules (enforced, see AI_RULES.md)

- An agent **must not** import another agent. Agents communicate only through the orchestrator's shared state (the canonical model + findings).
- Only `parsers/vision.py` and modules under `llm/` may make model calls. Everywhere else is deterministic.
- No agent embeds standard text inline; it retrieves from `rule_packs/` so every finding cites a real, versioned control.
- `config/` and `rule_packs/` are data — changing a threshold or a standard must not require touching `src/`.
