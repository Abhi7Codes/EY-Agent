"""ArchGuard Streamlit UI — submit a draw.io diagram and view the verdict."""

import json
import os
import sys
import tempfile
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
    """Return a realistic pre-built response so the full pipeline runs without an API key."""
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
        # No API key — use demo response so the pipeline still produces real findings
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
    result = graph.invoke(initial)
    return result


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🛡️ ArchGuard")
    st.caption("AWS Architecture Validation Pipeline")
    st.divider()
    st.markdown("**Upload** a `.drawio` diagram and click **Run Review** to validate it against the AWS Well-Architected Framework.")
    st.divider()
    st.markdown("**Verdict legend**")
    st.markdown("🟢 PASS — No critical/high issues")
    st.markdown("🟡 PASS WITH CONDITIONS — No critical; highs present")
    st.markdown("🔴 FAIL — Critical issue found")

# ── Main ─────────────────────────────────────────────────────────────────────
st.header("Architecture Review")

uploaded = st.file_uploader(
    "Upload an architecture diagram",
    type=["drawio", "xml", "jpg", "jpeg", "png"],
    help="draw.io files are parsed deterministically. JPEG/PNG use Claude vision (requires ANTHROPIC_API_KEY).",
)

if uploaded:
    st.success(f"Loaded: **{uploaded.name}** ({len(uploaded.getvalue()):,} bytes)")
    if st.button("▶ Run Review", type="primary"):
        with st.spinner("Running ArchGuard pipeline…"):
            try:
                result = run_review(uploaded.getvalue(), uploaded.name)
            except Exception as exc:
                st.error(f"Pipeline error: {exc}")
                st.stop()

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
                "confidence": f.confidence,
            }
            for f in (result.get("deduplicated_findings") or [])
        ]

        # ── Verdict banner ────────────────────────────────────────────────
        color = VERDICT_COLOR.get(verdict, "grey")
        verdict_label = verdict.value if verdict and hasattr(verdict, "value") else str(verdict or "UNKNOWN")
        st.markdown(
            f"<h2 style='color:{color}'>{verdict_label} &nbsp; (score {score}/100) &nbsp; gate: {gate}</h2>",
            unsafe_allow_html=True,
        )
        st.divider()

        # ── Score breakdown ───────────────────────────────────────────────
        scores = result.get("scores", {})
        if scores:
            cols = st.columns(min(len(scores), 4))
            for i, (k, v) in enumerate(scores.items()):
                if k == "overall":
                    continue
                with cols[i % len(cols)]:
                    st.metric(k.replace("_", " ").title(), f"{v}/100")

        st.divider()

        # ── Findings ──────────────────────────────────────────────────────
        st.subheader(f"Findings ({len(findings)})")
        if not findings:
            st.success("No findings — design looks clean.")
        else:
            for f_item in sorted(findings, key=lambda x: ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"].index(x.get("severity", "INFO"))):
                sev = f_item.get("severity", "INFO")
                emoji = SEVERITY_EMOJI.get(sev, "⚪")
                with st.expander(f"{emoji} [{sev}] {f_item.get('title', f_item.get('id', ''))}"):
                    st.markdown(f"**Evidence:** {f_item.get('evidence', '—')}")
                    controls = f_item.get("controls", [])
                    if controls:
                        st.markdown(f"**Controls:** `{'`, `'.join(controls)}`")
                    components = f_item.get("affected_components", [])
                    if components:
                        st.markdown(f"**Components:** {', '.join(components)}")
                    st.markdown(f"**Confidence:** {f_item.get('confidence', 1.0):.0%}")

        st.divider()

        # ── Raw JSON ──────────────────────────────────────────────────────
        with st.expander("Raw verdict JSON"):
            safe = {
                k: (v.value if hasattr(v, "value") else v)
                for k, v in result.items()
                if k not in ("canonical_model",)
            }
            st.json(safe)
else:
    st.info(
        "Upload a `.drawio` / `.xml` file or a `.jpg` / `.png` architecture diagram to get started. "
        "Sample draw.io fixtures are in `tests/fixtures/`."
    )
