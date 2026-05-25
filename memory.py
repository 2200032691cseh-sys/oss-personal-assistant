"""Lightweight conversational memory with turn truncation."""

from __future__ import annotations

from dataclasses import dataclass, field

from assistant import Turn


@dataclass
class ConversationMemory:
    """Rolling in-session memory (last N user/assistant turn pairs)."""

    max_turns: int = 8
    turns: list[Turn] = field(default_factory=list)
    summary: str | None = None

    def add(self, role: str, content: str) -> None:
        self.turns.append(Turn(role=role, content=content))
        self._truncate()

    def add_exchange(self, user_message: str, assistant_message: str) -> None:
        self.add("user", user_message)
        self.add("assistant", assistant_message)

    def _truncate(self) -> None:
        max_messages = self.max_turns * 2
        if len(self.turns) > max_messages:
            dropped = self.turns[: len(self.turns) - max_messages]
            self.turns = self.turns[-max_messages:]
            self._maybe_summarize(dropped)

    def _maybe_summarize(self, dropped: list[Turn]) -> None:
        """Placeholder for future summarization-based long-term memory."""
        if not dropped:
            return
        snippet = " | ".join(f"{t.role}: {t.content[:80]}" for t in dropped[-2:])
        placeholder = f"[Earlier context truncated — {len(dropped)} turns dropped. {snippet}]"
        if self.summary:
            self.summary = f"{self.summary}\n{placeholder}"
        else:
            self.summary = placeholder

    def get_messages(self) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if self.summary:
            messages.append(
                {
                    "role": "system",
                    "content": f"Conversation summary (truncated history): {self.summary}",
                }
            )
        return messages + [{"role": t.role, "content": t.content} for t in self.turns]

    def reset(self) -> None:
        self.turns.clear()
        self.summary = None

    @property
    def turn_count(self) -> int:
        return len(self.turns)
