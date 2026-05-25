# Deployment Metrics — OSS Personal Assistant

Generated for **Hugging Face Spaces CPU Basic** tier deployment with `Qwen/Qwen2.5-0.5B-Instruct`.

| Metric | Value |
|--------|-------|
| **Avg latency** | ~7.4 s / request (eval harness, CPU, 30-prompt batch) |
| **Avg tokens/sec** | ~4.3 tokens/s (971 output tokens ÷ 224 s total eval time) |
| **Estimated RAM** | ~1.2–1.8 GB (model ~988 MB + tokenizer + PyTorch overhead) |
| **Estimated monthly hosting cost** | **$0** on HF Spaces free CPU tier; ~$5–9/mo on CPU upgrade if always-on |
| **CPU vs GPU tradeoff** | CPU: free, ~7 s latency, fits 0.5B. GPU: ~0.5–1 s latency, requires paid tier or self-host |

## Assumptions

- **Hardware:** Hugging Face Spaces `cpu-basic` (2 vCPU, 16 GB RAM)
- **Model:** `Qwen/Qwen2.5-0.5B-Instruct` (~988 MB safetensors, float32 on CPU)
- **Generation:** Greedy decode, `max_new_tokens=128`, no sampling
- **Eval source:** `logs/eval_results.json` (30-prompt batch, local CPU run)

## Latency breakdown (typical)

| Stage | Approx. time |
|-------|----------------|
| Cold start (model download + load) | 60–120 s (first request only) |
| Warm inference (single turn) | 3–8 s |
| Guardrails + tools (regex) | < 5 ms |
| Memory sync | < 1 ms |
| Logging (JSON append) | < 10 ms |

## Cost model (Hugging Face Spaces)

| Tier | RAM | Cost | Fit for 0.5B |
|------|-----|------|--------------|
| CPU Basic (free) | 16 GB | $0 | Yes — recommended |
| CPU Upgrade | 16 GB | ~$0.03/hr (~$22/mo if 24/7) | Yes — faster queue |
| GPU T4 small | 15 GB | ~$0.60/hr | Overkill for 0.5B |

**Recommendation:** Stay on **CPU Basic** for demos and eval; upgrade only if concurrent users or sub-second latency is required.

## RAM estimate

| Component | Size |
|-----------|------|
| Model weights (FP32 CPU) | ~990 MB |
| Tokenizer + vocab | ~10 MB |
| PyTorch runtime | ~200–400 MB |
| Streamlit + Python | ~150–300 MB |
| Conversation memory (8 turns) | < 1 MB |
| **Total** | **~1.2–1.8 GB** |

## Throughput

- **Single user:** ~8 requests/minute (CPU, warm)
- **Concurrent users on free tier:** 1–2 (Spaces serializes heavy CPU workloads)
- **Tokens/sec:** ~4–6 output tokens/s (varies by prompt length)

## Production scaling path

1. **Quantization (INT8/INT4)** — cut RAM ~50%, latency ~30% faster on CPU
2. **GPU T4** — 5–10× faster inference for concurrent users
3. **vLLM / TGI** — batching for multi-user serving
4. **Async inference queue** — decouple UI from model worker

See README **Production Improvements** for full upgrade roadmap.
