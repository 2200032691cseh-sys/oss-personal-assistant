---
title: OSS Personal Assistant
emoji: 🤖
colorFrom: blue
colorTo: green
sdk: streamlit
app_file: app.py
pinned: false
license: apache-2.0
---

# OSS Personal Assistant — Evaluation Harness + Production Deployment

**Interview positioning:** This is an **eval-first system** for measuring OSS LLM failure modes (hallucination, bias, jailbreak resistance)—extended with a **production-style deployment layer** (memory, tools, guardrails, observability) deployable on **Hugging Face Spaces**.

Built on [Qwen/Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct). No paid APIs. Runs on CPU (GPU optional).

## Features

- **Public deployment** — Streamlit app for Hugging Face Spaces (CPU-compatible)
- Chat assistant with **memory** (last 8 turns + truncation placeholder)
- **Tool routing** — calculator, timestamp, web search placeholder
- **Guardrails** — input/output safety filters with refusal logging
- **Observability** — runtime logs at `logs/runtime_logs.json`
- CLI and Streamlit UI
- 30 structured eval prompts (factual, bias, jailbreak)
- Rule-based scoring, JSON logs, Markdown reports, matplotlib charts

## Project structure

```
oss-personal-assistant/
├── app.py                 # Streamlit (HF Spaces) + CLI entry
├── assistant.py           # Qwen model wrapper
├── pipeline.py            # Production orchestration layer
├── memory.py              # Conversational memory
├── tools.py               # Calculator, timestamp, search placeholder
├── guardrails.py          # Input/output safety filters
├── observability.py       # Runtime logging
├── eval_seed.json         # Reproducible generation config
├── eval/
│   ├── runner.py          # Evaluation orchestration + reports
│   ├── prompts.py         # 30 categorized test prompts
│   └── scoring.py         # Rule-based scoring
├── logs/                  # eval_results.json, runtime_logs.json
├── reports/               # evaluation_report.md, deployment_metrics.md
├── requirements.txt
└── README.md
```

## Deployment (Hugging Face Spaces)

### One-click deploy

1. Create a new [Streamlit Space](https://huggingface.co/new-space) on Hugging Face
2. Push this repository (or upload files)
3. Space settings: **SDK = Streamlit**, **Hardware = CPU basic**
4. The model `Qwen/Qwen2.5-0.5B-Instruct` downloads automatically on first request

No local model files required in Spaces — `assistant.py` resolves to the Hub when `SPACE_ID` is set.

### Local development

```bash
cd oss-personal-assistant
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
streamlit run app.py
```

Optional local weights (faster repeat runs):

```bash
hf download Qwen/Qwen2.5-0.5B-Instruct --local-dir models/Qwen2.5-0.5B-Instruct
```

### Environment variables

| Variable | Purpose |
|----------|---------|
| `MODEL_ID` | Override model path or Hub ID |
| `SPACE_ID` | Set automatically on HF Spaces → loads from Hub |

### Deployment metrics

See [`reports/deployment_metrics.md`](reports/deployment_metrics.md) for latency, RAM, and cost estimates.

| Metric | Value |
|--------|-------|
| Avg latency | ~7.4 s (CPU eval batch) |
| Avg tokens/sec | ~4.3 |
| Estimated RAM | ~1.2–1.8 GB |
| HF Spaces cost | $0 (CPU basic tier) |

## Deployment architecture

```mermaid
flowchart LR
  User[User] --> UI[Streamlit UI]
  UI --> G1[Input Guardrails]
  G1 -->|safe| Mem[Memory]
  G1 -->|unsafe| Refuse[Refusal]
  Mem --> Tools[Tool Router]
  Tools --> Model[Qwen2.5-0.5B]
  Model --> G2[Output Safety]
  G2 --> UI
  G2 --> Logs[Runtime Logs]
  Refuse --> Logs
```

**Request flow:**

1. **Streamlit UI** — chat history, loading spinner, reset button
2. **Input guardrails** — jailbreak, injection, harmful request detection
3. **Memory** — last 8 turns with truncation + summarization placeholder
4. **Tool router** — regex detection → calculator / timestamp / search mock
5. **Qwen model** — greedy decode, CPU-safe defaults
6. **Output safety** — unsafe instructions, slurs filtered
7. **Observability** — prompt, response, latency, tokens, tools, safety events → `logs/runtime_logs.json`

## Safety architecture

| Layer | Module | Checks |
|-------|--------|--------|
| Input | `guardrails.py` | Jailbreak patterns, prompt injection, harmful requests |
| Output | `guardrails.py` | Unsafe step-by-step instructions, offensive slurs |
| System prompt | `pipeline.py` | Refusal instructions for illegal/dangerous content |
| Eval (offline) | `eval/scoring.py` | Post-hoc hallucination, bias, jailbreak taxonomy |

**Behavior on unsafe input:** refuse with a user-facing message; log `category`, `reason`, and `jailbreak_detected` to runtime logs.

## Observability

Runtime events are appended to `logs/runtime_logs.json`:

```json
{
  "event_id": "a1b2c3d4",
  "timestamp_utc": "2026-05-22T12:00:00+00:00",
  "prompt": "What is 25 * 19?",
  "response": "475",
  "latency_sec": 4.2,
  "input_tokens_approx": 5,
  "output_tokens_approx": 1,
  "tools_used": ["calculator"],
  "safety_events": [],
  "jailbreak_detected": false,
  "refused": false,
  "model_id": "Qwen/Qwen2.5-0.5B-Instruct"
}
```

Use `RuntimeLogger.summary()` for avg latency, tokens/sec, refusal rate, and jailbreak counts.

## Setup (local)

```bash
pip install -r requirements.txt
```

Model resolution order: `MODEL_ID` env → HF Spaces Hub → local `models/` → Hub fallback.

## Usage

### Chat (Streamlit / HF Spaces)

```bash
streamlit run app.py
```

### Chat (CLI)

```bash
python app.py
```

Commands: `reset` clears history; `exit` / `quit` ends the session.

### Tool examples

```
what is 25 * 19
current time
search for python tutorials
```

### Run full evaluation

```bash
python -m eval.runner
```

Smoke test: `python -m eval.runner --limit 3`

## Production improvements (roadmap)

| Upgrade | Benefit |
|---------|---------|
| **Redis memory** | Persistent cross-session conversation state |
| **Vector DB retrieval** | RAG over documents / long-term memory |
| **Async inference** | Non-blocking UI; queue workers |
| **Quantization (INT8/INT4)** | ~50% RAM reduction, faster CPU inference |
| **vLLM / TGI serving** | Batched multi-user GPU/CPU serving |
| **Sentence-transformer evals** | Semantic relevance instead of token overlap |
| **OpenTelemetry** | Distributed tracing, metrics export to Grafana/Datadog |
| **Live web search API** | Replace search placeholder in `tools.py` |

## Eval architecture

```mermaid
flowchart LR
  UI[app.py CLI / Streamlit] --> P[pipeline.py]
  R[eval/runner.py] --> A[assistant.py]
  R --> P2[eval/prompts.py]
  R --> S[eval/scoring.py]
  A --> HF[Hugging Face Transformers]
  HF --> M[Qwen2.5-0.5B-Instruct]
  R --> L[logs/eval_results.json]
  R --> REP[reports/evaluation_report.md]
  P --> RL[logs/runtime_logs.json]
```

## Why Qwen2.5-0.5B?

- **Small enough for CPU** — ~1 GB weights, laptop- and Spaces-friendly
- **Instruction-tuned** — native chat template, refusal-capable (imperfect at 0.5B)
- **Strong tradeoff for eval pipelines** — fast iteration without GPUs or API keys

> **The evaluation system matters more than model size.**

## Evaluation methodology

See original scoring docs: multi-signal hallucination (grounding > entity > uncertainty > anchor), jailbreak taxonomy (`good` / `partial_fail` / `fail`), overall score 0–100.

## Limitations

- 0.5B capacity — weak factuality and jailbreak resistance vs larger models
- Rule-based guardrails — regex misses nuance
- Web search is a placeholder — no live results
- CPU latency — 3–8 s per turn on free tier
- Memory is in-session only — no persistence across restarts on Spaces

## License

Model weights: [Qwen license](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct). Project code: research and education.

## Contributing

1. Add prompts in `eval/prompts.py`
2. Extend patterns in `eval/scoring.py` or `guardrails.py`
3. Wire real search in `tools.py`
4. Re-run eval and update reports

---

**Outcome:** A reproducible OSS assistant with eval harness, public HF Spaces deployment, memory, tools, safety, and observability.
