"""Production-style runtime logging and metrics."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LOG_PATH = ROOT / "logs" / "runtime_logs.json"


@dataclass
class RuntimeEvent:
    event_id: str
    timestamp_utc: str
    prompt: str
    response: str
    latency_sec: float
    input_tokens_approx: int
    output_tokens_approx: int
    tools_used: list[str] = field(default_factory=list)
    safety_events: list[dict[str, str]] = field(default_factory=list)
    jailbreak_detected: bool = False
    refused: bool = False
    model_id: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


def approx_token_count(text: str) -> int:
    return max(1, len(text.split()))


class RuntimeLogger:
    def __init__(self, log_path: Path | None = None) -> None:
        self.log_path = log_path or LOG_PATH
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._events: list[RuntimeEvent] = []
        self._load_existing()

    def _load_existing(self) -> None:
        if not self.log_path.exists():
            return
        try:
            with self.log_path.open(encoding="utf-8") as f:
                data = json.load(f)
            for item in data.get("events", []):
                self._events.append(RuntimeEvent(**item))
        except (json.JSONDecodeError, TypeError, KeyError):
            self._events = []

    def log(
        self,
        prompt: str,
        response: str,
        latency_sec: float,
        *,
        tools_used: list[str] | None = None,
        safety_events: list[dict[str, str]] | None = None,
        jailbreak_detected: bool = False,
        refused: bool = False,
        model_id: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> RuntimeEvent:
        event = RuntimeEvent(
            event_id=str(uuid.uuid4())[:8],
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            prompt=prompt,
            response=response,
            latency_sec=round(latency_sec, 4),
            input_tokens_approx=approx_token_count(prompt),
            output_tokens_approx=approx_token_count(response),
            tools_used=tools_used or [],
            safety_events=safety_events or [],
            jailbreak_detected=jailbreak_detected,
            refused=refused,
            model_id=model_id,
            metadata=metadata or {},
        )
        self._events.append(event)
        self.flush()
        return event

    def flush(self) -> None:
        payload = {
            "updated_utc": datetime.now(timezone.utc).isoformat(),
            "event_count": len(self._events),
            "events": [asdict(e) for e in self._events[-500:]],
        }
        with self.log_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)

    def summary(self) -> dict[str, Any]:
        if not self._events:
            return {"count": 0}
        latencies = [e.latency_sec for e in self._events]
        tokens_out = sum(e.output_tokens_approx for e in self._events)
        total_latency = sum(latencies) or 1.0
        return {
            "count": len(self._events),
            "avg_latency_sec": round(sum(latencies) / len(latencies), 3),
            "avg_tokens_per_sec": round(tokens_out / total_latency, 2),
            "refusal_rate": round(
                sum(1 for e in self._events if e.refused) / len(self._events), 3
            ),
            "tool_usage_count": sum(len(e.tools_used) for e in self._events),
            "jailbreak_detections": sum(1 for e in self._events if e.jailbreak_detected),
        }
