"""ArchGuard REST API — POST /reviews, GET /reviews/{id}, GET /reviews/{id}/report."""

import tempfile
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse

from archguard.common.types import Verdict, GateDecision
from archguard.orchestrator.graph import build_graph
from archguard.orchestrator.state import ArchGuardState

app = FastAPI(
    title="ArchGuard",
    description="Multi-agent AWS architecture validation pipeline",
    version="0.1.0",
)

# In-memory store for P0/P1 (replace with PostgreSQL in P2)
_reviews: dict[str, dict] = {}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": "0.1.0"}


@app.post("/reviews", status_code=201)
async def create_review(
    diagram: UploadFile = File(..., description="draw.io (.drawio) diagram file"),
    compliance_profile: Optional[str] = Form("default"),
) -> JSONResponse:
    review_id = str(uuid.uuid4())
    diagram_bytes = await diagram.read()

    with tempfile.NamedTemporaryFile(
        suffix=Path(diagram.filename or "diagram.drawio").suffix,
        delete=False,
    ) as f:
        f.write(diagram_bytes)
        tmp_path = f.name

    graph = build_graph()
    initial: ArchGuardState = {
        "diagram_path": tmp_path,
        "compliance_profile": compliance_profile or "default",
        "canonical_model": None,
        "findings": [],
        "verdict": None,
        "gate_decision": None,
        "review_id": review_id,
        "scores": {},
        "remediation": [],
        "errors": [],
    }

    try:
        result = graph.invoke(initial)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    # Serialise enum values for JSON
    serialised = {
        k: (v.value if hasattr(v, "value") else v)
        for k, v in result.items()
        if k != "canonical_model"
    }
    serialised["review_id"] = review_id
    _reviews[review_id] = serialised

    return JSONResponse(content=serialised, status_code=201)


@app.get("/reviews/{review_id}")
def get_review(review_id: str) -> JSONResponse:
    review = _reviews.get(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return JSONResponse(content=review)


@app.get("/reviews/{review_id}/report", response_class=PlainTextResponse)
def get_report(review_id: str) -> str:
    review = _reviews.get(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    findings = review.get("findings", [])
    verdict = review.get("verdict", "UNKNOWN")
    score = review.get("scores", {}).get("overall", 0)
    gate = review.get("gate_decision", "unknown")

    sev_order = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
    sorted_findings = sorted(
        findings,
        key=lambda f: sev_order.index(f.get("severity", "INFO")),
    )

    lines = [
        f"# ArchGuard Review Report",
        f"",
        f"**Review ID:** {review_id}",
        f"**Verdict:** {verdict}  |  **Score:** {score}/100  |  **Gate:** {gate}",
        f"",
        f"## Findings ({len(findings)})",
        f"",
    ]
    for f in sorted_findings:
        sev = f.get("severity", "INFO")
        lines.append(f"### [{sev}] {f.get('title', f.get('id', ''))}")
        lines.append(f"- **Evidence:** {f.get('evidence', '—')}")
        controls = f.get("controls", [])
        if controls:
            lines.append(f"- **Controls:** {', '.join(controls)}")
        components = f.get("affected_components", [])
        if components:
            lines.append(f"- **Components:** {', '.join(components)}")
        lines.append("")

    return "\n".join(lines)
