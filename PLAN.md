# PLAN — ArchGuard Single-Step Milestone Plan

| | |
|---|---|
| **Companion to** | PRD — ArchGuard; ARCHITECTURE.md; AI_RULES.md |
| **Purpose** | Break the build into atomic, independently verifiable steps. Each milestone is one discrete unit of work with a single, checkable "done" condition and explicit dependencies — sized to be picked up and finished in one sitting (or one agentic loop). |
| **How to read** | `[ ]` = not started. **Dep** = must be done first. **Done when** = the acceptance check. Steps are ordered; within a phase, anything with satisfied deps can run in parallel. |
| **Phases** | P0 Spike → P1 MVP Gate → P2 Hardening → P3 Roadmap (per PRD §19). |

---

## Phase P0 — Spike (prove the contract end-to-end)

Goal: a thin slice — one structured input, one agent, a verdict — running through the orchestrator on real designs.

- [ ] **P0-01 · Repo scaffold.** Create the tree from ARCHITECTURE.md (empty packages + `pyproject.toml` + `Makefile`). **Dep:** none. **Done when:** `make setup` installs and `make test` runs (zero tests OK).
- [ ] **P0-02 · CI baseline.** Add `.github/workflows/ci.yml` (lint, type-check, pytest). **Dep:** P0-01. **Done when:** CI is green on an empty commit.
- [ ] **P0-03 · Canonical model types.** Implement `canonical/model.py` (Node, Edge, Boundary, Unknown, Confidence) + `schema.json`. **Dep:** P0-01. **Done when:** a sample model validates against the schema in a unit test.
- [ ] **P0-04 · Canonical validators.** Implement `canonical/validators.py` (dangling edges, unlabelled nodes, orphan sinks). **Dep:** P0-03. **Done when:** unit tests cover one pass + three failure cases.
- [ ] **P0-05 · draw.io parser.** Implement `parsers/drawio.py` → canonical model. **Dep:** P0-03. **Done when:** a fixture `.drawio` parses to the expected model.
- [ ] **P0-06 · AWS service ontology (seed).** Implement `ontology/aws_services.py` for the ~20 most common services. **Dep:** P0-03. **Done when:** label/icon → service type resolves for the seed set.
- [ ] **P0-07 · A1 Ingestion (structured only).** Wire parser + ontology + unknown-marking into `agents/a1_ingestion`. **Dep:** P0-05, P0-06. **Done when:** a `.drawio` fixture yields a canonical model with unknowns flagged and a confidence score.
- [ ] **P0-08 · LLM client chokepoint.** Implement `llm/client.py` with a mockable interface + `llm/budget.py`. **Dep:** P0-01. **Done when:** a unit test exercises the client fully mocked, no network.
- [ ] **P0-09 · Rule-pack loader + one security pillar pack.** Implement `common/config.py` loading + author `rule_packs/aws_well_architected/security.yaml` (5–10 rules). **Dep:** P0-01. **Done when:** pack loads, validates against its schema, version is readable.
- [ ] **P0-10 · A2 (Security pillar only).** Implement `agents/a2_well_architected` running the security pack: deterministic graph checks + grounded LLM checks. **Dep:** P0-07, P0-08, P0-09. **Done when:** finds a planted public-DB issue and cites the rule.
- [ ] **P0-11 · Minimal scorer + verdict.** Implement `scoring/severity.py`, `scoring/scorer.py`, and a minimal `a6_synthesis/verdict.py`. **Dep:** P0-10. **Done when:** the planted-issue design returns `FAIL` with a traceable score.
- [ ] **P0-12 · Orchestrator (linear).** Wire A1 → A2 → A6 in `orchestrator/graph.py` with shared `state.py`. **Dep:** P0-11. **Done when:** one CLI command takes a `.drawio` and prints a verdict object.
- [ ] **P0-13 · Spike eval.** Run P0 on 5–10 real designs; eyeball correctness. **Dep:** P0-12. **Done when:** results reviewed and a short findings note is written. **← P0 exit gate.**

---

## Phase P1 — MVP Gate (usable deployment gate for one pilot team)

Goal: all six pillars, baseline compliance, core data-flow and security, remediation, and a CI gate + UI.

- [ ] **P1-01 · Verdict object schema.** Finalise `reporting/verdict_object.py` to the PRD App. B shape. **Dep:** P0-11. **Done when:** schema-validated in tests.
- [ ] **P1-02 · WAF packs — remaining 5 pillars.** Author `operational_excellence / reliability / performance / cost / sustainability` rule packs. **Dep:** P0-09. **Done when:** each loads + has ≥5 rules with references.
- [ ] **P1-03 · A2 full.** Extend A2 to evaluate all six pillars + per-pillar deterministic checks in `checks.py`. **Dep:** P1-02. **Done when:** a multi-issue fixture yields findings across ≥3 pillars.
- [ ] **P1-04 · Retrieval grounding.** Implement `retrieval/store.py` (Pinecone) + `grounding.py`; index rule packs. **Dep:** P0-09. **Done when:** an agent retrieves the exact control text it cites (verified in a test with a local stub).
- [ ] **P1-05 · CIS compliance pack.** Author `rule_packs/compliance/cis_aws_foundations/` with control IDs. **Dep:** P0-09. **Done when:** pack loads + control IDs resolve.
- [ ] **P1-06 · Compliance profiles.** Implement `config/compliance_profiles/default.yaml` + profile selection in `common/config.py`. **Dep:** P1-05. **Done when:** selecting a profile changes which packs apply.
- [ ] **P1-07 · A3 Compliance.** Implement `agents/a3_compliance` + `coverage.py` (control-coverage matrix). **Dep:** P1-04, P1-06. **Done when:** findings carry control IDs and a coverage matrix is produced.
- [ ] **P1-08 · Data-flow rules + reachability.** Author `rule_packs/data_flow/data_flow_rules.yaml` + implement `agents/a4_data_flow/reachability.py`. **Dep:** P0-03. **Done when:** graph traversal flags an unencrypted sensitive flow and an uncontrolled egress.
- [ ] **P1-09 · A4 Data Flow.** Implement `agents/a4_data_flow` (encryption-in-transit, classification propagation, residency, segmentation). **Dep:** P1-08. **Done when:** the four check classes each have a passing + failing fixture.
- [ ] **P1-10 · STRIDE pack + engine.** Author `rule_packs/stride/stride_rules.yaml` + implement `agents/a5_security/stride.py` + attack-surface enumeration. **Dep:** P0-03. **Done when:** STRIDE categories map to findings on a fixture; open management ports flagged.
- [ ] **P1-11 · A5 Security.** Implement `agents/a5_security`. **Dep:** P1-10. **Done when:** spoofing/disclosure/EoP findings produced with affected elements + scenarios.
- [ ] **P1-12 · A6 dedupe + reconciliation.** Implement `a6_synthesis/dedupe.py` (cluster by root cause) + severity reconciliation. **Dep:** P0-11. **Done when:** one root cause reported by 3 agents collapses to a single finding with 3 references.
- [ ] **P1-13 · Weighted scoring + verdict bands.** Implement `config/weights.yaml` + full verdict logic (PASS / PASS_WITH_CONDITIONS / FAIL). **Dep:** P1-12. **Done when:** band thresholds behave per PRD §10 in tests.
- [ ] **P1-14 · Remediation builder + IaC templates.** Implement `remediation/builder.py`, `patterns/`, and seed `iac_templates/` (Terraform). **Dep:** P1-13. **Done when:** the public-DB finding yields a remediation item with a Terraform snippet + validation hint.
- [ ] **P1-15 · Orchestrator fan-out.** Upgrade `graph.py` to A1 → [A2,A3,A4,A5] parallel → A6. **Dep:** P1-03, P1-07, P1-09, P1-11, P1-14. **Done when:** the four validators run in parallel and converge.
- [ ] **P1-16 · Gate routing + HITL stub.** Implement `routing.py` (verdict→allow/block/require_human_approval) + `hitl.py` notification stub. **Dep:** P1-15. **Done when:** a FAIL routes to the approval path.
- [ ] **P1-17 · REST API.** Implement `api/server.py` (`POST /reviews`, `GET /reviews/{id}`, `/report`) + `interfaces/openapi.yaml`. **Dep:** P1-15. **Done when:** a review can be created and fetched over HTTP.
- [ ] **P1-18 · CI/CD gate.** Implement `gate/ci_gate.py` (exit code + PR comment). **Dep:** P1-17. **Done when:** a failing design returns non-zero and posts a report.
- [ ] **P1-19 · Markdown report.** Implement `reporting/markdown.py`. **Dep:** P1-13. **Done when:** a human-readable report renders from a verdict object.
- [ ] **P1-20 · Streamlit UI (submit + view).** Implement `apps/streamlit_ui/app.py` for submission and verdict display. **Dep:** P1-17. **Done when:** a user can upload a `.drawio` and see the verdict + remediation.
- [ ] **P1-21 · Eval corpus v1 + harness.** Assemble ≥50 labelled designs + implement `evals/harness.py` (agreement, FP, FN). **Dep:** P1-15. **Done when:** harness reports the three metrics on the corpus.
- [ ] **P1-22 · Hit acceptance bar.** Tune until ≥90% block/allow agreement and <5% CRITICAL false-negative on the corpus. **Dep:** P1-21. **Done when:** metrics meet PRD §4. **← P1 exit gate.**

---

## Phase P2 — Hardening (org-wide, audit-grade)

- [ ] **P2-01 · Vision ingestion.** Implement `parsers/vision.py` (image → graph) + low-confidence confirmation loop in A1. **Dep:** P0-07. **Done when:** a PNG diagram parses with per-node confidence and prompts on low confidence.
- [ ] **P2-02 · Remaining compliance packs.** Author NIST 800-53, ISO 27001, SOC 2, PCI-DSS, HIPAA, GDPR. **Dep:** P1-05. **Done when:** each loads + control IDs resolve + a profile references it.
- [ ] **P2-03 · Finance profile (RBI/SEBI).** Author `rule_packs/compliance/rbi_sebi/` + `finance_in_rbi_sebi.yaml`. **Dep:** P2-02. **Done when:** selecting the finance profile changes applied controls.
- [ ] **P2-04 · IaC source-of-truth path.** Implement `parsers/terraform.py` + `cloudformation.py` and the "IaC wins on conflict" divergence finding. **Dep:** P0-07. **Done when:** a diagram/IaC mismatch produces a divergence finding.
- [ ] **P2-05 · Full HITL.** Implement real Slack/ServiceNow handoff + waivers (reason + expiry) + exception log. **Dep:** P1-16. **Done when:** an approver can accept/waive/reject and waivers expire.
- [ ] **P2-06 · Adjudication → metrics loop.** Feed adjudications into the false-positive metric + threshold tuning. **Dep:** P2-05, P1-21. **Done when:** FP rate updates from real adjudications.
- [ ] **P2-07 · Backstage plugin.** Implement `apps/backstage_plugin` card (latest verdict per system). **Dep:** P1-17. **Done when:** the card renders a system's latest verdict.
- [ ] **P2-08 · Dashboards.** Wire `common/telemetry.py` → Grafana (latency, pass rate, FP rate, common failure modes). **Dep:** P1-15. **Done when:** the four panels populate.
- [ ] **P2-09 · PDF report.** Implement `reporting/pdf.py`. **Dep:** P1-19. **Done when:** an audit-grade PDF generates from a verdict.
- [ ] **P2-10 · Self-hosted serving path.** Add Seldon-based serving for air-gapped mode (no external LLM). **Dep:** P0-08. **Done when:** a review completes with external calls disabled.
- [ ] **P2-11 · Determinism + version-pinning audit.** Verify same-input/same-pack reproducibility across environments. **Dep:** P1-22. **Done when:** identical verdicts reproduced locally and in CI.
- [ ] **P2-12 · Deploy ArchGuard's own infra.** Implement `deploy/terraform` + `helm`. **Dep:** P1-17. **Done when:** the stack deploys to the target cluster.
- [ ] **P2-13 · Rule-pack authoring tooling.** Implement `scripts/new_rule_pack.py` + `validate_rule_packs.py` + `docs/rule_pack_authoring.md`. **Dep:** P1-02. **Done when:** a new pack can be scaffolded and validated without code changes. **← P2 exit gate (org-wide rollout ready).**

---

## Phase P3 — Roadmap (beyond v1)

- [ ] **P3-01 · Azure rule packs** (WAF-equivalent + CIS Azure). **Dep:** P2-13.
- [ ] **P3-02 · GCP rule packs.** **Dep:** P2-13.
- [ ] **P3-03 · Architecture generation** (propose a compliant design, not just validate). **Dep:** P1-22.
- [ ] **P3-04 · Auto-remediation PRs** behind mandatory approval. **Dep:** P1-14, P2-05.
- [ ] **P3-05 · Continuous re-validation** on drift between design and deployed state (ties into the proposal's AIOps/Security phases). **Dep:** P2-04.

---

## Milestone summary

| Phase | Steps | Exit gate |
|---|---|---|
| P0 Spike | 13 | End-to-end verdict on real designs |
| P1 MVP Gate | 22 | ≥90% agreement, <5% CRITICAL FN; usable gate + UI |
| P2 Hardening | 13 | Audit-grade, org-wide, multi-framework |
| P3 Roadmap | 5 | Multi-cloud, generation, auto-remediation |

**Critical path (shortest route to a working gate):** P0-01 → 03 → 05 → 07 → 09 → 10 → 11 → 12 → P1-15 → 17 → 18 → 22.
