# Cost Analysis — ArchGuard: Multi-Agent Architecture Validation Pipeline

| | |
|---|---|
| **Document** | Cost Analysis (companion to PRD v0.1) |
| **Product** | ArchGuard — AI Architecture Validation & Assurance Pipeline |
| **Status** | Draft for review |
| **Basis** | PRD_ArchGuard_Architecture_Validation_Pipeline.md, v0.1 |
| **Last updated** | 30 June 2026 |

---

## 1. Executive summary

ArchGuard's cost structure has three distinct layers: a **one-time build cost** (P0–P2, ~16–20 engineering-weeks), a **per-review marginal cost** dominated by LLM inference, and a **fixed monthly run-rate** for orchestration, vector retrieval, storage, and surfacing infrastructure. At the volumes a single-org platform team would expect (50–1,000 reviews/month), the marginal LLM cost per review is small (roughly $0.25–$1.20 depending on input type and rule-pack breadth), and the dominant cost driver is **fixed infrastructure and engineering maintenance, not inference**.

Compared with the manual baseline in the PRD (2–4 reviewer-hours per design at 2–5 business days latency), ArchGuard is cost-positive almost immediately once more than a handful of reviews run per month — the business case rests on reviewer-time reclaimed and reduced production/audit risk, not on inference being "cheap."

This document estimates: (a) build cost by phase, (b) per-review compute cost by input type, (c) fixed monthly infrastructure cost, (d) blended cost at three volume scenarios, (e) cost vs. the manual-review baseline, and (f) the main levers for controlling spend.

All figures are **planning-grade estimates**, not vendor quotes. Token-pricing, cloud list prices, and loaded engineering rates should be confirmed against current vendor pricing and your org's actual cost-of-labor before this is used for budget approval.

---

## 2. Methodology & assumptions

- **LLM pricing** is modeled at a mid-tier frontier model price point (~$3 / M input tokens, ~$15 / M output tokens), consistent with the "Claude / GPT-4o via LLM API" stack named in PRD §13. Actual contracted/enterprise rates may be materially lower; the document flags this as the single highest-leverage assumption.
- **Token volumes per agent** are estimated from the agent responsibilities in PRD §9, not measured — they should be replaced with real numbers after the P0 spike.
- **Vision ingestion** (diagram images, PRD §6.1, P2 scope) is costed separately from **structured ingestion** (draw.io/Mermaid/Terraform), since the PRD explicitly notes deterministic parsing is preferred to control spend (§16, NFR-Cost).
- **Engineering cost** is modeled as a fully-loaded weekly rate band (salary + overhead), expressed as a multiplier so the org can substitute its own figure.
- **Volume scenarios** (Low / Medium / High) are monthly review counts: 50, 250, 1,000 — chosen to span "single pilot team" (PRD §19, P1) through "org-wide rollout" (P2).
- Costs exclude one-time costs already sunk in the **parent platform** (Pinecone account, PostgreSQL/S3 platform, Slack/ServiceNow/PagerDuty integration layer, Grafana/OTel stack) where the PRD states these are *reused*, not newly procured (§13). Only ArchGuard's *incremental* load on those shared services is costed.

---

## 3. Cost component 1 — LLM / inference cost per review

### 3.1 Token estimate by agent (structured input, e.g. draw.io/Terraform — no vision)

| Agent | Role | Est. input tokens | Est. output tokens | Notes |
|---|---|---|---|---|
| A1 — Ingestion & Normalisation | Parse → canonical model | 2,500 | 1,200 | Deterministic parser does most of the work; LLM used for label→service resolution and unknowns. |
| A2 — AWS Well-Architected | 6-pillar evaluation | 4,000 | 1,500 | Canonical model + retrieved WAF rule-pack context. |
| A3 — Compliance & Standards | Control mapping | 4,000 | 1,500 | Canonical model + retrieved control text (Pinecone). |
| A4 — Data Flow Validation | Flow/graph checks | 3,000 | 1,000 | Partly deterministic (graph traversal); LLM for classification reasoning only. |
| A5 — Security & Threat Modelling | STRIDE analysis | 4,000 | 1,500 | Heaviest reasoning load per element/flow. |
| A6 — Synthesis & Remediation | Dedupe, score, remediate, IaC snippets | 6,000 | 2,500 | Consumes all upstream findings; largest single call. |
| **Total (structured input)** | | **23,500** | **9,200** | |

**Cost per structured-input review:**
(23,500 / 1,000,000 × $3) + (9,200 / 1,000,000 × $15) ≈ **$0.07 + $0.14 = ~$0.21/review**

### 3.2 Vision ingestion add-on (image diagrams: PNG/JPG/SVG, P2 scope)

| Component | Est. tokens (image-equivalent + text) | Notes |
|---|---|---|
| A1 vision pass (multimodal) | ~6,000–9,000 input-equivalent | Cost scales with diagram complexity/resolution; whiteboard photos cost more than clean exports. |
| Added incremental cost | **+$0.02–$0.04/review** | Modest in token terms, but vision calls have higher latency variance and lower extraction confidence (more clarification-loop round-trips, PRD §9.1). |

### 3.3 Clarification-loop overhead

PRD §6.1 and §9.1 specify ArchGuard asks rather than silently assumes when attributes are unknown. Each clarification round-trip re-invokes A1 and potentially downstream agents on the delta.

| Scenario | Estimated frequency | Added cost per affected review |
|---|---|---|
| No clarification needed | ~60–70% of reviews (structured input) | $0 |
| One clarification round | ~25–30% | +$0.05–$0.10 |
| Multiple rounds (poorly-specified diagram) | ~5–10% | +$0.15–$0.30 |

**Blended per-review LLM cost (structured input, including clarification overhead): ~$0.25–$0.35**
**Blended per-review LLM cost (image input, including clarification overhead): ~$0.40–$0.70**

### 3.4 Compliance-profile breadth multiplier

A3's cost scales with how many frameworks are active simultaneously (PRD §9.3 lists CIS, NIST 800-53, ISO 27001, SOC 2, PCI-DSS, HIPAA, GDPR, RBI/SEBI). A single-framework review (CIS-only baseline, PRD §19 P1 default) sits at the low end of §3.1; a regulated-workload review evaluated against 3–4 simultaneous frameworks can roughly double A3's token footprint.

| Profile | A3 token multiplier | Approx. added cost/review |
|---|---|---|
| Single baseline (CIS only) | 1.0× | — (included in §3.1) |
| Dual framework (CIS + sector, e.g. PCI-DSS) | ~1.6× | +$0.04 |
| Multi-framework regulated (3–4 frameworks, e.g. finance) | ~2.2–2.8× | +$0.10–$0.16 |

---

## 4. Cost component 2 — Fixed monthly infrastructure

Per PRD §13, most of this infrastructure is shared platform capacity; figures below are ArchGuard's **incremental** load, not the full platform bill.

| Item | Est. monthly cost (incremental) | Driver |
|---|---|---|
| Orchestrator compute (LangGraph runtime, containerized, autoscaled) | $150–$600 | Scales with concurrent review volume (NFR §16, "horizontal scaling of the orchestrator"). |
| Vector store usage (Pinecone — incremental queries/storage for rule packs) | $50–$300 | Driven by number of rule-pack chunks indexed × query volume across A2/A3/A5. |
| PostgreSQL (review records) | $20–$100 | Structured review records; grows with review volume + retention policy. |
| S3 (artefacts — diagrams, reports, canonical models) | $10–$80 | Driven by retention period and whether raw diagrams (often the largest artefact) are retained long-term. |
| Streamlit UI hosting | $30–$150 | Light, unless adjudication/dashboard traffic is heavy. |
| Backstage IDP plugin | ~$0 incremental | Typically rides on existing Backstage instance. |
| Observability (OTel → Grafana) | $20–$100 | Incremental dashboards/metrics volume. |
| Self-hosted model path (Seldon, for air-gapped contexts, PRD §17) | $0 (not enabled) or $800–$3,000+ | **Only if** the air-gapped/on-prem path is activated — GPU-backed serving is materially more expensive than API calls and is the single largest cost-structure decision in the system. Recommend deferring unless a regulated workload requires it (PRD open question #6). |
| **Total fixed infra (cloud-API path, no self-hosting)** | **~$280–$1,330/month** | |

> **Note:** if the on-prem/self-hosted model path (PRD §17, NG-adjacent open question) is required for even one business unit, budget for it as a **separate line item** with GPU instance costs (commonly $1,000–$5,000+/month per always-on inference endpoint depending on model size and concurrency), not as an incremental add to the API-based estimate above.

---

## 5. Cost component 3 — One-time build cost by phase

Using PRD §19's phased delivery and a fully-loaded engineering rate band (substitute your own org's figure for `R`, expressed per engineer-week):

| Phase | Scope (from PRD §19) | Est. effort | Est. cost (at `R` = $3,000/eng-week, illustrative) |
|---|---|---|---|
| **P0 — Spike** | A1 (structured only) + A2 (Security pillar) + minimal A6, CLI output | 3–4 wks, ~1.5 FTE | ~$13,500–$18,000 |
| **P1 — MVP gate** | All 6 WAF pillars, A3 (CIS baseline), A4 core, A5 STRIDE core, verdict + remediation, CI/CD gate, Streamlit | 6–8 wks, ~2.5–3 FTE | ~$58,500–$72,000 |
| **P2 — Hardening** | Vision ingestion, full compliance profiles incl. finance, IaC remediation, HITL + exceptions, dashboards | 6–8 wks, ~3 FTE | ~$54,000–$72,000 |
| **P3 — Roadmap** (not costed in detail) | Multi-cloud rule packs, generation, auto-remediation PRs | TBD | Out of scope for this analysis — budget separately when scoped. |
| **Total, P0–P2** | | ~15–20 eng-weeks | **~$126,000–$162,000** |

This is the **build** cost only. It excludes rule-pack authoring/maintenance labor (GRC/security SME time to write and version the WAF/CIS/NIST/STRIDE rule packs referenced in §9), which is a recurring, not one-time, cost — see §6.

---

## 6. Recurring cost component 4 — Rule-pack maintenance & adjudication overhead

Often underestimated in AI-pipeline cost models. PRD §16 and §18 both flag rule-pack versioning and drift as an ongoing concern.

| Item | Est. recurring cost | Driver |
|---|---|---|
| Rule-pack authoring/versioning (GRC + security SME time) | ~0.25–0.5 FTE ongoing | New frameworks, control updates, WAF revisions; PRD §20 Q1 ("does GRC own and version the rule packs"). |
| Adjudication review (reviewer time on `PASS_WITH_CONDITIONS` / waivers) | Target < 30 min/review (PRD §4 success metric) | Even at target, this is a real recurring labor cost, not zero — see §7 comparison. |
| Threshold/confidence tuning | Periodic, tied to false-positive rate tracking (PRD §18) | Data-science/ML-eng time to retune on adjudication signal. |

---

## 7. Blended cost by volume scenario

Combining §3 (LLM), §4 (infra), and a conservative share of §6 (assume ~0.3 FTE rule-pack/tuning ≈ $3,600/month at the same rate band), structured-input mix, single-to-dual compliance profile blend:

| Scenario | Reviews/month | LLM cost/mo | Fixed infra/mo | Rule-pack/tuning share/mo | **Total/mo** | **Cost per review (all-in)** |
|---|---|---|---|---|---|---|
| **Low** (pilot team, PRD P1) | 50 | ~$15 | ~$300 | ~$3,600 | **~$3,915** | **~$78** |
| **Medium** (multi-team) | 250 | ~$75 | ~$650 | ~$3,600 | **~$4,325** | **~$17** |
| **High** (org-wide, PRD P2) | 1,000 | ~$300 | ~$1,330 | ~$3,600 | **~$5,230** | **~$5.20** |

**Reading this table:** the all-in cost per review drops sharply with volume because fixed costs (infra + rule-pack maintenance) dominate at low volume, while LLM marginal cost stays nearly flat. This means ArchGuard's economics strongly favor **org-wide rollout over many small pilots** — the PRD's own phased plan (single pilot team → org-wide, §19) naturally captures this curve.

---

## 8. Comparison vs. the manual-review baseline

Using PRD §4's stated baseline (2–4 reviewer-hours per design) and a conservative senior-architect/security-lead loaded rate of $100–$150/hour:

| | Manual baseline (PRD §4) | ArchGuard (Medium scenario) |
|---|---|---|
| Time to verdict | 2–5 business days | < 10 minutes (target) |
| Cost per review | **$200–$600** (2–4 hrs × $100–150/hr) | **~$17** (all-in, Medium volume) |
| Reviewer effort post-verdict | The full review | < 30 min adjudication only (PRD target) → ~$50–$75 |
| **Effective cost per review** | **$200–$600** | **~$70–$95** (ArchGuard infra/LLM + adjudication labor) |

Even before accounting for the harder-to-price benefits the PRD emphasizes — consistency (§2), audit-grade evidence (§2, §6.2), and catching ≥ 85% of Critical/High issues at design time rather than in production or an audit (§4) — ArchGuard's direct cost per review is roughly **3–7× cheaper than the manual baseline at Medium volume**, with the gap widening further at High volume. The dominant remaining cost in the ArchGuard model is **human adjudication time**, not compute — which is by design (PRD §15, human-in-the-loop is mandatory for P1-equivalent/FAIL outcomes, not a cost bug).

---

## 9. Key cost risks & sensitivity

| Risk | Cost impact | Mitigation (already implied or stated in PRD) |
|---|---|---|
| **Self-hosted/on-prem model path activated broadly** (§17) | Could 2–5× the infra line for affected workloads (GPU-backed serving vs. API calls) | PRD frames this as conditional on air-gapped/highly-sensitive contexts (open question #6) — scope tightly, don't default to it. |
| **Vision ingestion becomes the dominant input type** rather than structured inputs | Higher per-review cost + more clarification round-trips | PRD §16 already states this as an explicit NFR ("deterministic parsers preferred... to control LLM spend") — encourage structured-input submission (draw.io/Terraform/Mermaid) over raw images where possible. |
| **Compliance-profile sprawl** (many frameworks active per review) | A3 cost can approach 2–3× baseline (§3.4) | Default to a single baseline profile unless a regulated workload requires more (PRD §20 Q2). |
| **False-positive rate above target** (PRD §4 target < 15%) | Drives adjudication time up, eroding the "< 30 min" target and the cost advantage in §8 | PRD §18 mitigation: ground every finding in retrieved rule/control text, track FP rate, tune thresholds — this is a cost-control mechanism as much as a quality one. |
| **Rule-pack maintenance under-resourced** | Stale rule packs (§18) → either silently wrong verdicts or a maintenance cost spike when corrected in bulk | Budget the ~0.25–0.5 FTE in §6 explicitly rather than treating it as "someone will get to it." |
| **Enterprise LLM pricing differs from list price assumed here** | Single largest variable in this whole analysis | Confirm actual contracted token rates before using §3/§7 for budget sign-off; LLM cost is a small fraction of total cost even under list pricing, so this risk affects precision, not the overall conclusion. |

---

## 10. Recommendations

1. **Approve P0 spike (§5) as a bounded, low-risk investment (~$15K)** to replace estimated token volumes in §3.1 with measured ones — this is the single biggest accuracy improvement available to this cost model at near-zero incremental cost.
2. **Default to structured-input ingestion** (draw.io/Mermaid/Terraform) over image diagrams wherever the source-of-truth allows it, per the PRD's own NFR — this is a cost lever, not just an engineering preference.
3. **Scope the self-hosted/on-prem model path narrowly** (only where an air-gapped requirement is confirmed) rather than as a default deployment option — it is the largest single swing factor in the fixed-cost line.
4. **Budget rule-pack maintenance as a recurring line item from day one** (§6), owned per PRD open question #1 (GRC vs. platform engineering) — this cost exists whether or not it's explicitly budgeted, and under-resourcing it is what produces the "rule-pack drift" risk the PRD itself flags (§18).
5. **Roll out by volume, not by feature completeness alone** — §7 shows the per-review economics improve substantially between Low and Medium/High volume, reinforcing the PRD's own phased plan (single pilot → org-wide) as the financially sound sequencing, not just the operationally cautious one.

---

## Appendix — Assumption ledger (for rapid resensitization)

| Assumption | Value used | Where to update if wrong |
|---|---|---|
| LLM input price | $3 / M tokens | §3.1 formula |
| LLM output price | $15 / M tokens | §3.1 formula |
| Loaded eng-week rate | $3,000/wk (illustrative) | §5 table |
| Senior reviewer hourly rate | $100–$150/hr | §8 table |
| Volume scenarios | 50 / 250 / 1,000 reviews/month | §7 table |
| Rule-pack/tuning monthly share | ~0.3 FTE ≈ $3,600/mo | §6, §7 |

*All dollar figures are planning estimates for budget-discussion purposes and should be validated against actual vendor contracts and internal cost-of-labor figures before being used in a formal budget approval.*
