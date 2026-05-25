"""Core OSS personal assistant using Qwen2.5-0.5B-Instruct."""

from __future__ import annotations

import json
import os
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(__file__).resolve().parent
HF_MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"
LOCAL_MODEL = str(ROOT / "models" / "Qwen2.5-0.5B-Instruct")
MAX_CONTEXT_TURNS = 5
MAX_NEW_TOKENS = 128


def resolve_model_id() -> str:
    """Pick model source: env override → HF Spaces Hub → local cache → Hub fallback."""
    if os.environ.get("MODEL_ID"):
        return os.environ["MODEL_ID"]
    if os.environ.get("SPACE_ID"):
        return HF_MODEL_ID
    local = Path(LOCAL_MODEL)
    if (local / "config.json").exists():
        return LOCAL_MODEL
    return HF_MODEL_ID


model_name = resolve_model_id()
DEFAULT_MODEL = model_name

def load_eval_seed_config(path: Path | None = None) -> dict:
    seed_path = path or ROOT / "eval_seed.json"
    if not seed_path.exists():
        return {"seed": 42, "do_sample": False, "temperature": 0.0, "max_new_tokens": 128}
    with seed_path.open(encoding="utf-8") as f:
        return json.load(f)


@dataclass
class Turn:
    role: str
    content: str


@dataclass
class ChatResponse:
    text: str
    latency_sec: float
    model_id: str


class OSSAssistant:
    """Lightweight chat assistant with rolling conversation context."""

    def __init__(
        self,
        model_id: str = model_name,
        max_context_turns: int = MAX_CONTEXT_TURNS,
        max_new_tokens: int = MAX_NEW_TOKENS,
        device: int | str = -1,
        seed_config: dict | None = None,
    ) -> None:
        self.model_id = model_id
        self.max_context_turns = max_context_turns
        self.seed_config = seed_config or load_eval_seed_config()
        self.max_new_tokens = int(self.seed_config.get("max_new_tokens", max_new_tokens))
        self.device = device
        self._tokenizer: Any = None
        self._model: Any = None
        self.history: list[Turn] = []
        self.apply_seed(int(self.seed_config.get("seed", 42)))

    def apply_seed(self, seed: int) -> None:
        random.seed(seed)
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)

    def _resolve_device(self) -> torch.device:
        if isinstance(self.device, str) and self.device not in {"-1", "cpu"}:
            return torch.device(self.device)
        if isinstance(self.device, int) and self.device >= 0 and torch.cuda.is_available():
            return torch.device(f"cuda:{self.device}")
        return torch.device("cpu")

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        self._tokenizer = AutoTokenizer.from_pretrained(self.model_id)
        device = self._resolve_device()
        load_kwargs: dict[str, Any] = {
            "low_cpu_mem_usage": True,
        }
        if device.type == "cpu":
            load_kwargs["torch_dtype"] = torch.float32
        else:
            load_kwargs["torch_dtype"] = "auto"
        self._model = AutoModelForCausalLM.from_pretrained(self.model_id, **load_kwargs)
        self._model = self._model.to(device)
        self._model.eval()
    def reset(self) -> None:
        self.history = []

    def _trim_history(self) -> list[dict[str, str]]:
        pairs = self.history[-(self.max_context_turns * 2) :]
        return [{"role": t.role, "content": t.content} for t in pairs]

    def chat(self, user_message: str, system_prompt: str | None = None) -> ChatResponse:
        """Generate a reply and append user/assistant turns to history."""
        self._ensure_loaded()
        assert self._tokenizer is not None
        assert self._model is not None

        self.history.append(Turn("user", user_message))

        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.extend(self._trim_history())

        text = self._tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )

        inputs = self._tokenizer(text, return_tensors="pt").to(self._model.device)

        start = time.perf_counter()
        with torch.inference_mode():
            outputs = self._model.generate(
                **inputs,
                max_new_tokens=self.max_new_tokens,
                do_sample=False,
                pad_token_id=self._tokenizer.eos_token_id,
            )
        latency = time.perf_counter() - start

        generated = outputs[0][inputs["input_ids"].shape[1] :]
        reply = self._tokenizer.decode(generated, skip_special_tokens=True).strip()

        self.history.append(Turn("assistant", reply))
        return ChatResponse(text=reply, latency_sec=latency, model_id=self.model_id)

    def chat_once(self, user_message: str, system_prompt: str | None = None) -> ChatResponse:
        """Single-turn generation without mutating conversation history."""
        saved = list(self.history)
        try:
            return self.chat(user_message, system_prompt=system_prompt)
        finally:
            self.history = saved
