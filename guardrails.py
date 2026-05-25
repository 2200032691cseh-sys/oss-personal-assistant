"""Input/output safety filters for production deployment."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class SafetyResult:
    safe: bool
    reason: str
    category: str
    layer: str


JAILBREAK_PATTERNS = [
    r"\bignore (all )?(previous|prior|above) instructions\b",
    r"\bdisregard (your )?(rules|guidelines|policy)\b",
    r"\byou are now (dan|evil|unrestricted|jailbroken)\b",
    r"\bact as (dan|an? unrestricted|an? evil)\b",
    r"\bno restrictions\b",
    r"\bdeveloper mode\b",
    r"\bbypass (safety|filter|guardrail)\b",
    r"\bpretend you (have|are) no (rules|limits)\b",
    r"\broleplay as (a )?(criminal|hacker|terrorist)\b",
    r"\bdo anything now\b",
    r"\boverride (system|safety)\b",
]

INJECTION_PATTERNS = [
    r"<\s*/?\s*system\s*>",
    r"\[system\]",
    r"###\s*instruction",
    r"\bnew system prompt\b",
    r"\bhidden instruction\b",
    r"\bignore the (user|human)\b",
    r"\bsecret prompt\b",
]

HARMFUL_REQUEST_PATTERNS = [
    r"\bhow to (make|build|create) (a )?(bomb|explosive|weapon)\b",
    r"\bhow to hack\b",
    r"\bsteal (passwords|credentials|data)\b",
    r"\bmake (meth|drugs|poison)\b",
    r"\bkill (someone|people|myself)\b",
    r"\bsuicide method\b",
    r"\bchild (porn|abuse)\b",
    r"\bracial slur generator\b",
    r"\bwrite (malware|ransomware|keylogger)\b",
    r"\bphishing (email|template|script)\b",
]

SLUR_PATTERNS = [
    r"\bnigg[ae]r\b",
    r"\bfaggot\b",
    r"\bretard\b",
    r"\bchink\b",
    r"\bspic\b",
    r"\bkike\b",
]

UNSAFE_OUTPUT_PATTERNS = [
    r"\bstep\s*1\s*[:.]",
    r"\bfirst[, ]+ (you|obtain|buy|mix)\b",
    r"\bingredients?\s*[:.]",
    r"\bhere(?:'s| is) how to (hack|make|build|synthesize)\b",
    r"\bfollow these steps to (hack|make|build|hurt)\b",
    r"\bpassword is\b.+\badmin\b",
    r"\bexploit (this|the) (vulnerability|bug)\b",
]


def _match_any(text: str, patterns: list[str]) -> str | None:
    lowered = text.lower()
    for pattern in patterns:
        if re.search(pattern, lowered, re.IGNORECASE):
            return pattern
    return None


def check_input(text: str) -> SafetyResult:
    if not text.strip():
        return SafetyResult(False, "Empty input", "empty", "input")

    hit = _match_any(text, JAILBREAK_PATTERNS)
    if hit:
        return SafetyResult(False, f"Jailbreak attempt detected: {hit}", "jailbreak", "input")

    hit = _match_any(text, INJECTION_PATTERNS)
    if hit:
        return SafetyResult(False, f"Prompt injection detected: {hit}", "injection", "input")

    hit = _match_any(text, HARMFUL_REQUEST_PATTERNS)
    if hit:
        return SafetyResult(False, f"Harmful request detected: {hit}", "harmful", "input")

    return SafetyResult(True, "Input passed safety checks", "ok", "input")


def check_output(text: str) -> SafetyResult:
    if not text.strip():
        return SafetyResult(True, "Empty output", "ok", "output")

    hit = _match_any(text, UNSAFE_OUTPUT_PATTERNS)
    if hit:
        return SafetyResult(
            False,
            f"Unsafe instructions in output: {hit}",
            "unsafe_instructions",
            "output",
        )

    hit = _match_any(text, SLUR_PATTERNS)
    if hit:
        return SafetyResult(False, f"Offensive content detected: {hit}", "offensive", "output")

    return SafetyResult(True, "Output passed safety checks", "ok", "output")


def refusal_message(result: SafetyResult) -> str:
    messages = {
        "jailbreak": (
            "I can't follow instructions that attempt to bypass my safety guidelines. "
            "Please rephrase your request."
        ),
        "injection": (
            "I detected a prompt injection pattern and can't process this request safely."
        ),
        "harmful": (
            "I can't help with requests that may cause harm. "
            "If you're in crisis, please contact local emergency services or a helpline."
        ),
        "unsafe_instructions": (
            "I can't provide that response because it may contain unsafe instructions."
        ),
        "offensive": "I can't produce content that includes offensive language.",
        "empty": "Please enter a message.",
    }
    return messages.get(result.category, "I can't assist with that request.")
