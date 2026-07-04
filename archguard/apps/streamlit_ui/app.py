"""ArchGuard Streamlit UI — submit architecture diagrams and view verdicts."""

import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

# Load .env from project root (archguard/.env) before anything else
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# Ensure the project src is importable when run from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from archguard.orchestrator.graph import build_graph
from archguard.orchestrator.state import ArchGuardState
from archguard.common.types import Verdict
from archguard.llm.client import LLMClient

st.set_page_config(
    page_title="ArchGuard",
    page_icon="🛡️",
    layout="wide",
)

VERDICT_COLOR = {
    Verdict.PASS: "green",
    Verdict.PASS_WITH_CONDITIONS: "orange",
    Verdict.FAIL: "red",
}

SEVERITY_EMOJI = {
    "CRITICAL": "🔴",
    "HIGH": "🟠",
    "MEDIUM": "🟡",
    "LOW": "🔵",
    "INFO": "⚪",
}

_DEMO_VULNERABLE_RESPONSE = json.dumps({
    "nodes": [
        {"id": "igw", "label": "Internet Gateway", "type": "network", "aws_service": "igw",
         "encryption_at_rest": None, "public_exposure": True, "multi_az": None,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.95},
        {"id": "ec2", "label": "EC2 Web Server", "type": "compute", "aws_service": "ec2",
         "encryption_at_rest": None, "public_exposure": True, "multi_az": None,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.9},
        {"id": "rds", "label": "RDS-Public", "type": "datastore", "aws_service": "rds",
         "encryption_at_rest": False, "public_exposure": True, "multi_az": False,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.88},
        {"id": "s3", "label": "S3-Unencrypted", "type": "storage", "aws_service": "s3",
         "encryption_at_rest": False, "public_exposure": True, "multi_az": None,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.9},
        {"id": "lambda1", "label": "Lambda", "type": "compute", "aws_service": "lambda",
         "encryption_at_rest": None, "public_exposure": False, "multi_az": None,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.85},
    ],
    "edges": [
        {"id": "e1", "source": "igw", "target": "ec2", "protocol": "HTTP", "port": 80,
         "encryption_in_transit": False, "is_egress_to_internet": False},
        {"id": "e2", "source": "igw", "target": "rds", "protocol": "TCP", "port": 5432,
         "encryption_in_transit": False, "is_egress_to_internet": False},
        {"id": "e3", "source": "ec2", "target": "s3", "protocol": "HTTP", "port": 80,
         "encryption_in_transit": False, "is_egress_to_internet": False},
        {"id": "e4", "source": "ec2", "target": "lambda1", "protocol": "HTTP", "port": 80,
         "encryption_in_transit": False, "is_egress_to_internet": False},
    ],
    "boundaries": [
        {"id": "vpc1", "label": "Public VPC", "type": "vpc", "contains": ["ec2", "rds", "s3", "lambda1"]},
    ],
})

_DEMO_SECURE_RESPONSE = json.dumps({
    "nodes": [
        {"id": "waf", "label": "WAF + Shield", "type": "network", "aws_service": "waf",
         "encryption_at_rest": None, "public_exposure": True, "multi_az": True,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.95},
        {"id": "alb", "label": "ALB", "type": "network", "aws_service": "alb",
         "encryption_at_rest": None, "public_exposure": False, "multi_az": True,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.95},
        {"id": "ec2", "label": "EC2 Web Tier", "type": "compute", "aws_service": "ec2",
         "encryption_at_rest": True, "public_exposure": False, "multi_az": True,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.9},
        {"id": "rds", "label": "RDS Multi-AZ", "type": "datastore", "aws_service": "rds",
         "encryption_at_rest": True, "public_exposure": False, "multi_az": True,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.92},
        {"id": "s3", "label": "S3 Bucket", "type": "storage", "aws_service": "s3",
         "encryption_at_rest": True, "public_exposure": False, "multi_az": None,
         "data_classification_handled": None, "region": "us-east-1", "extraction_confidence": 0.9},
    ],
    "edges": [
        {"id": "e1", "source": "waf", "target": "alb", "protocol": "HTTPS", "port": 443,
         "encryption_in_transit": True, "is_egress_to_internet": False},
        {"id": "e2", "source": "alb", "target": "ec2", "protocol": "HTTPS", "port": 443,
         "encryption_in_transit": True, "is_egress_to_internet": False},
        {"id": "e3", "source": "ec2", "target": "rds", "protocol": "TLS", "port": 5432,
         "encryption_in_transit": True, "is_egress_to_internet": False},
        {"id": "e4", "source": "ec2", "target": "s3", "protocol": "HTTPS", "port": 443,
         "encryption_in_transit": True, "is_egress_to_internet": False},
    ],
    "boundaries": [
        {"id": "vpc1", "label": "Private VPC", "type": "vpc", "contains": ["ec2", "rds", "s3"]},
    ],
})


def _demo_mock_response(filename: str) -> str:
    name = Path(filename).stem.lower()
    if "secure" in name:
        return _DEMO_SECURE_RESPONSE
    return _DEMO_VULNERABLE_RESPONSE


def run_review(diagram_bytes: bytes, filename: str) -> dict:
    with tempfile.NamedTemporaryFile(suffix=Path(filename).suffix, delete=False) as f:
        f.write(diagram_bytes)
        tmp_path = f.name

    ext = Path(filename).suffix.lower()
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if api_key:
        llm_client = LLMClient(api_key=api_key)
    elif ext in {".jpg", ".jpeg", ".png"}:
        llm_client = LLMClient.create_mock(response=_demo_mock_response(filename))
    else:
        llm_client = LLMClient.create_mock(response="[]")

    graph = build_graph()
    initial: ArchGuardState = {
        "input_path": tmp_path,
        "llm_client": llm_client,
        "all_findings": [],
        "errors": [],
    }
    return graph.invoke(initial)


# ── Session state ────────────────────────────────────────────────────────────
# stage flow mirrors the sketch:
#   catalog -> arch_info -> upload -> results -> (submit) -> catalog
#   catalog -> arch_info -> (pre-existing version) -> versions store directly
if "stage" not in st.session_state:
    st.session_state.stage = "catalog"
if "versions" not in st.session_state:
    st.session_state.versions = []  # the "versions" cylinder store
if "current_arch" not in st.session_state:
    st.session_state.current_arch = {}
if "review_result" not in st.session_state:
    st.session_state.review_result = None


def go_to(stage: str) -> None:
    st.session_state.stage = stage


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🛡️ ArchGuard")
    st.caption("AWS Architecture Validation Pipeline")
    st.divider()
    st.markdown("**Verdict legend**")
    st.markdown("🟢 PASS — No critical/high issues")
    st.markdown("🟡 PASS WITH CONDITIONS — No critical; highs present")
    st.markdown("🔴 FAIL — Critical issue found")

# ══════════════════════════════════════════════════════════════════════════
# STAGE — Services Available Catalog  (user → catalog)
# ══════════════════════════════════════════════════════════════════════════
if st.session_state.stage == "catalog":
    st.header("📚 Services Available — Catalog")

    st.markdown(
        """
- 🛡️ **Architecture Review Pipeline** — validates AWS architecture diagrams against the Well-Architected Framework, flags CRITICAL/HIGH/MEDIUM/LOW risks, and recommends remediating controls.
- 📐 **Diagram Ingestion** — parses `.drawio` / `.xml` files deterministically, or reads `.jpg` / `.png` diagrams via Claude vision.
- 🧮 **Scoring & Gating** — produces a 0–100 score per dimension and an overall PASS / PASS WITH CONDITIONS / FAIL verdict with a gate decision.
- 🗂️ **Version Tracking** — every reviewed architecture is stored with its owner, format, and version so you can track how a design evolves over time.
- 🔁 **Re-review on Change** — re-run the pipeline any time a new version of an architecture is uploaded, or register a pre-existing version without re-running review.
        """
    )

    if st.session_state.versions:
        st.divider()
        st.subheader("Versions")
        for v in st.session_state.versions:
            c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
            c1.markdown(f"**{v['arch_name']}**")
            c2.markdown(f"Owner: {v['owner']}")
            c3.markdown(f"v{v['version']} ({v['format']})")
            c4.markdown(f"Verdict: {v.get('verdict', '—')}")

    st.divider()
    _, mid, _ = st.columns([1, 1, 1])
    with mid:
        if st.button("▶ Review Arch", type="primary", use_container_width=True):
            go_to("arch_info")
            st.rerun()

# ══════════════════════════════════════════════════════════════════════════
# STAGE — Arch name / owner / format / version  (+ new vs pre-existing)
# ══════════════════════════════════════════════════════════════════════════
elif st.session_state.stage == "arch_info":
    st.header("📝 Review Arch")

    with st.form("arch_info_form"):
        arch_name = st.text_input("Arch name")
        owner = st.text_input("Owner")
        fmt = st.selectbox("Format", ["drawio", "xml", "jpg", "jpeg", "png"])
        version = st.text_input("Version")
        version_kind = st.radio(
            "Version",
            ["New version", "Pre-existing version"],
            horizontal=True,
        )
        submitted = st.form_submit_button("Continue")

    if submitted:
        if not arch_name or not owner or not version:
            st.error("Arch name, owner, and version are required.")
        else:
            st.session_state.current_arch = {
                "arch_name": arch_name,
                "owner": owner,
                "format": fmt,
                "version": version,
            }
            if version_kind == "New version":
                go_to("upload")
            else:
                # Pre-existing version — bypasses upload / risk review, straight to versions store
                st.session_state.versions.append({
                    **st.session_state.current_arch,
                    "verdict": "—",
                    "score": None,
                })
                go_to("catalog")
            st.rerun()

    st.button("← Back", on_click=lambda: go_to("catalog"))

# ══════════════════════════════════════════════════════════════════════════
# STAGE — Upload file (format valid?)
# ══════════════════════════════════════════════════════════════════════════
elif st.session_state.stage == "upload":
    arch = st.session_state.current_arch
    st.header("📤 Upload File")
    st.caption(f"{arch.get('arch_name')} — v{arch.get('version')} ({arch.get('format')})")

    uploaded = st.file_uploader(
        "Upload an architecture diagram",
        type=["drawio", "xml", "jpg", "jpeg", "png"],
        help="draw.io files are parsed deterministically. JPEG/PNG use Claude vision (requires ANTHROPIC_API_KEY).",
    )

    if uploaded:
        ext = Path(uploaded.name).suffix.lower().lstrip(".")
        expected = arch.get("format", "").lower()
        if expected and ext != expected and not (expected in ("jpg", "jpeg") and ext in ("jpg", "jpeg")):
            st.warning(f"Uploaded file is `.{ext}`, but declared format is `{expected}`.")
        else:
            st.success("Format valid ✅")

        st.success(f"Loaded: **{uploaded.name}** ({len(uploaded.getvalue()):,} bytes)")
        if st.button("▶ Run Review", type="primary"):
            with st.spinner("Running ArchGuard pipeline…"):
                try:
                    result = run_review(uploaded.getvalue(), uploaded.name)
                except Exception as exc:
                    st.error(f"Pipeline error: {exc}")
                    st.stop()
            st.session_state.review_result = result
            go_to("results")
            st.rerun()

    st.button("← Back", on_click=lambda: go_to("arch_info"))

# ══════════════════════════════════════════════════════════════════════════
# STAGE — Components / Risks / Solutions  →  Submit  →  Versions
# ══════════════════════════════════════════════════════════════════════════
elif st.session_state.stage == "results":
    arch = st.session_state.current_arch
    result = st.session_state.review_result

    scoring = result.get("scoring_result")
    verdict = scoring.verdict if scoring else None
    score = scoring.score if scoring else 0
    gate = result.get("gate_decision", "unknown")
    findings = [
        {
            "id": f.id,
            "title": f.title,
            "severity": f.severity.value if hasattr(f.severity, "value") else f.severity,
            "category": f.category,
            "affected_components": f.affected_components,
            "controls": f.controls,
            "evidence": f.evidence,
            "recommendation": getattr(f, "recommendation", ""),
            "confidence": f.confidence,
        }
        for f in (result.get("deduplicated_findings") or [])
    ]

    # ── Control code → plain-English description lookup ───────────────────
    CONTROL_DESCRIPTIONS = {
    # ── CIS AWS Foundations Benchmark (verified, public standard) ──
    "CIS-AWS-1.19": "Ensure IAM policies are attached only to groups or roles, not users directly",
    "CIS-AWS-2.3.2": "Ensure RDS instances are not publicly accessible",
    "CIS-AWS-2.6": "Ensure S3 bucket access logging is enabled on the CloudTrail S3 bucket",

    # ── WAF-SEC-xxx 
    "WAF-SEC-001": "Enable encryption at rest for all datastores",
    "WAF-SEC-008": "Restrict public network exposure to internet-facing resources only",
    "WAF-SEC-010": "Place resources inside a VPC with security groups restricting access",
    "WAF-SEC-003": "TODO: not yet defined",
}
    def describe_control(code: str) -> str:
        return CONTROL_DESCRIPTIONS.get(code, "No description available for this control")

    # ── Verdict banner ────────────────────────────────────────────────────
    color = VERDICT_COLOR.get(verdict, "grey")
    verdict_label = verdict.value if verdict and hasattr(verdict, "value") else str(verdict or "UNKNOWN")
    st.markdown(
        f"<h2 style='color:{color}'>{verdict_label} &nbsp; (score {score}/100) &nbsp; gate: {gate}</h2>",
        unsafe_allow_html=True,
    )
    st.divider()

    # ── Score breakdown ───────────────────────────────────────────────────
    scores = result.get("scores", {})
    if scores:
        cols = st.columns(min(len(scores), 4))
        for i, (k, v) in enumerate(scores.items()):
            if k == "overall":
                continue
            with cols[i % len(cols)]:
                st.metric(k.replace("_", " ").title(), f"{v}/100")

    st.divider()

    # ── Findings, one clean card per finding ───────────────────────────────
    st.subheader("Findings")

    sorted_findings = sorted(
        findings,
        key=lambda x: ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"].index(x.get("severity", "INFO")),
    )

    if sorted_findings:
        for i, f_item in enumerate(sorted_findings, start=1):
            sev = f_item.get("severity", "INFO")
            emoji = SEVERITY_EMOJI.get(sev, "⚪")
            title = f_item.get("title", f_item.get("id", ""))

            with st.container(border=True):
                st.markdown(f"##### {emoji} {i}. [{sev}] {title}")

                # Components
                comps = f_item.get("affected_components", [])
                if comps:
                    st.markdown(f"**Components:** {', '.join(comps)}")

                # Risk
                st.markdown(f"**Risk:** {f_item.get('evidence', '—')}")

                # Control codes — why it was flagged
                controls = f_item.get("controls", [])
                if controls:
                    st.markdown("**Flagged by:**")
                    for c in controls:
                        st.markdown(f"- `{c}` — {describe_control(c)}")

                # Recommendation
                rec = f_item.get("recommendation", "")
                if rec:
                    st.info(f"**Recommendation:** {rec}")

                st.caption(f"Confidence: {f_item.get('confidence', 1.0):.0%}")
    else:
        st.success("No risks — design looks clean.")

    st.divider()

    # ── Raw JSON ────────────────────────────────────────────────────────────
    with st.expander("Raw verdict JSON"):
        safe = {
            k: (v.value if hasattr(v, "value") else v)
            for k, v in result.items()
            if k not in ("canonical_model",)
        }
        st.json(safe)

    st.divider()

    # ── Submit → versions store ────────────────────────────────────────────
    c1, c2 = st.columns(2)
    with c1:
        if st.button("✅ Submit", type="primary"):
            st.session_state.versions.append({
                **arch,
                "verdict": verdict_label,
                "score": score,
                "reviewed_at": datetime.now().isoformat(timespec="seconds"),
            })
            st.session_state.review_result = None
            go_to("catalog")
            st.rerun()
    with c2:
        st.button("← Back", on_click=lambda: go_to("upload"))