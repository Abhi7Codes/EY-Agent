# ArchGuard — P0 Spike

Multi-agent AWS architecture validation pipeline built with LangGraph.

## Architecture

```
draw.io diagram
     │
     ▼
[Parser] → CanonicalModel
     │
     ▼
[A1 Ingestion] → normalise + validate structure
     │
     ▼
[A2 Well-Architected] → deterministic WAF rule checks + optional LLM pass
     │
     ▼
[A6 Synthesis] → deduplicate + score + verdict
     │
     ▼
JSON Verdict Object
```

## Quick Start

```bash
# Install dependencies
poetry install

# Run against the vulnerable fixture (no API key needed — rules are deterministic)
make run-example

# Run tests (no network required)
make test
```

## Running with LLM features

```bash
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY=sk-ant-...
source .env
python -m archguard.cli path/to/diagram.drawio
```

## Exit codes

| Code | Meaning |
|------|---------|
| 0    | PASS |
| 1    | PASS_WITH_CONDITIONS |
| 2    | FAIL |
| 3    | Internal error |

## Design rules (AI_RULES.md summary)

1. Agents never import each other — state only via orchestrator.
2. Only `llm/client.py` makes LLM calls.
3. Every Finding cites a control from a rule pack.
4. UNKNOWN attributes are never treated as safe — fail closed.
5. Tests never hit the network.

## Project structure

See `ARCHITECTURE.md` for the full folder layout.
