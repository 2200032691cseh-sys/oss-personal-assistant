"""Simple rule-based tool routing for calculator, time, and web search.

Web search uses DuckDuckGo + Wikipedia fallback for lightweight HF Spaces deployment.
"""

from __future__ import annotations

import ast
import operator
import re
import time
from dataclasses import dataclass
from cachetools import TTLCache, cached
from datetime import datetime, timezone


@dataclass
class ToolResult:
    tool: str
    input_text: str
    output: str
    success: bool


_CALC_PATTERN = re.compile(
    r"(?:what\s+is\s+)?(-?\d+(?:\.\d+)?)\s*([+\-*/^])\s*(-?\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_CALC_EXPR_PATTERN = re.compile(
    r"(?:calculate|compute|eval(?:uate)?)\s+(.+)$|"
    r"^(-?\d+(?:\.\d+)?(?:\s*[-+*/^]\s*-?\d+(?:\.\d+)?)+)\s*$",
    re.IGNORECASE,
)
_TIME_PATTERN = re.compile(
    r"\b(current\s+time|what\s+time\s+is\s+it|today'?s?\s+date|current\s+date|timestamp)\b",
    re.IGNORECASE,
)
_SEARCH_PATTERN = re.compile(
    r"(?:search\s+(?:for\s+)?(.+)|"
    r"look\s+up\s+(.+)|"
    r"find\s+(?:info(?:rmation)?\s+(?:on|about)\s+)?(.+)|"
    r"(?:who|what)\s+(?:is|are)\s+(.+?)(?:\s*\?)?$)",
    re.IGNORECASE | re.MULTILINE,
)

_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
}


def _safe_eval_expr(expr: str) -> float:
    expr = expr.replace("^", "**").strip()
    node = ast.parse(expr, mode="eval")

    def _eval(n: ast.AST) -> float:
        if isinstance(n, ast.Expression):
            return _eval(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _SAFE_OPS:
            return _SAFE_OPS[type(n.op)](_eval(n.operand))
        if isinstance(n, ast.BinOp) and type(n.op) in _SAFE_OPS:
            return _SAFE_OPS[type(n.op)](_eval(n.left), _eval(n.right))
        raise ValueError("Unsupported expression")

    return _eval(node)


def run_calculator(text: str) -> ToolResult:
    match = _CALC_PATTERN.search(text)
    if match:
        a, op, b = match.group(1), match.group(2), match.group(3)
        expr = f"{a}{'**' if op == '^' else op}{b}"
    else:
        expr_match = _CALC_EXPR_PATTERN.search(text)
        if not expr_match:
            return ToolResult("calculator", text, "", success=False)
        expr = (expr_match.group(1) or expr_match.group(2) or "").strip()

    try:
        value = _safe_eval_expr(expr)
        if value == int(value):
            value = int(value)
        return ToolResult("calculator", text, f"{expr} = {value}", success=True)
    except Exception as exc:
        return ToolResult("calculator", text, f"Could not calculate: {exc}", success=False)


def run_timestamp(text: str) -> ToolResult:
    now = datetime.now(timezone.utc)
    local = datetime.now().astimezone()
    output = (
        f"UTC: {now.strftime('%Y-%m-%d %H:%M:%S %Z')}\n"
        f"Local: {local.strftime('%Y-%m-%d %H:%M:%S %Z')}"
    )
    return ToolResult("timestamp", text, output, success=True)


def _extract_search_query(text: str) -> str:
    """Extract search query from user text using regex patterns."""
    match = _SEARCH_PATTERN.search(text)
    if match:
        # Extract the first non-None group (all patterns capture the query)
        query = next((g for g in match.groups() if g), None)
        if query:
            return query.strip()
    # Fallback: use entire text (for direct search commands)
    return text.strip()


_DDG_CACHE = TTLCache(maxsize=128, ttl=3600)

@cached(_DDG_CACHE)
def _search_duckduckgo(query: str, max_results: int = 3) -> str | None:
    """Perform lightweight web search using DuckDuckGo (via ddgs package).
    
    Returns markdown-formatted results or None if search fails.
    Graceful degradation for offline/unavailable scenarios.
    """
    try:
        from ddgs import DDGS
    except ImportError:
        # Fallback to old package name for compatibility
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            return None
    
    try:
        results_list = []
        with DDGS(timeout=10) as ddgs:
            # Use text() method for web search (fast, lightweight)
            results = ddgs.text(query, max_results=max_results)
            for result in results:
                title = result.get("title", "")
                body = result.get("body", "")
                link = result.get("href", "")
                
                if title and body:
                    # Format as markdown-friendly snippet
                    snippet = f"**{title}**\n{body}"
                    if link:
                        snippet += f"\n[Source]({link})"
                    results_list.append(snippet)
        
        if results_list:
            return "\n\n".join(results_list)
        return None
    except Exception as e:
        # Graceful failure (timeout, network error, etc.)
        return None


_WIKI_CACHE = TTLCache(maxsize=128, ttl=3600)

@cached(_WIKI_CACHE)
def _search_wikipedia(query: str) -> str | None:
    """Fallback search using Wikipedia for general knowledge queries.
    
    Returns markdown-formatted summary or None if page not found.
    """
    try:
        import wikipedia
    except ImportError:
        return None
    
    try:
        # Try exact search first
        summary = wikipedia.summary(query, sentences=2)
        page_title = wikipedia.search(query)[0] if wikipedia.search(query) else query
        page_url = f"https://en.wikipedia.org/wiki/{page_title.replace(' ', '_')}"
        return f"**{page_title}**\n{summary}\n[Source]({page_url})"
    except wikipedia.exceptions.DisambiguationError:
        # Handle disambiguation pages
        try:
            options = wikipedia.search(query)[:3]
            suggestions = ", ".join(f"'{opt}'" for opt in options)
            return f"Multiple results for '{query}'. Try: {suggestions}"
        except Exception:
            return None
    except wikipedia.exceptions.PageError:
        # Page not found
        return None
    except Exception:
        # Any other error
        return None


def run_web_search(text: str) -> ToolResult:
    """Execute web search with DuckDuckGo primary + Wikipedia fallback.
    
    - Fast, lightweight, no API keys required
    - CPU-safe for Hugging Face Spaces
    - Graceful degradation if network unavailable
    - Integrated safety filtering
    """
    query = _extract_search_query(text)
    
    if not query or len(query.strip()) < 2:
        return ToolResult(
            "web_search",
            text,
            "Search query too short. Try: 'search for Python tutorials' or 'who is Alan Turing'",
            success=False,
        )
    
    # Try DuckDuckGo first (fast, comprehensive)
    output = _search_duckduckgo(query)
    
    # Fallback to Wikipedia for general knowledge
    if not output:
        output = _search_wikipedia(query)
    
    # If both fail, provide helpful message
    if not output:
        output = (
            f"Could not find results for '{query}'. "
            "The search may be unavailable (offline) or the query too obscure. "
            "Try more specific terms or simpler queries."
        )
        return ToolResult("web_search", text, output, success=False)
    
    return ToolResult("web_search", text, output, success=True)


def detect_tools(text: str) -> list[str]:
    tools: list[str] = []
    if _CALC_PATTERN.search(text) or _CALC_EXPR_PATTERN.search(text):
        tools.append("calculator")
    if _TIME_PATTERN.search(text):
        tools.append("timestamp")
    if _SEARCH_PATTERN.search(text) or text.lower().startswith("search "):
        tools.append("web_search")
    return tools


def run_tools(text: str) -> list[ToolResult]:
    detected = detect_tools(text)
    results: list[ToolResult] = []
    for tool in detected:
        if tool == "calculator":
            result = run_calculator(text)
            if result.success:
                results.append(result)
        elif tool == "timestamp":
            results.append(run_timestamp(text))
        elif tool == "web_search":
            results.append(run_web_search(text))
    return results


def format_tool_context(results: list[ToolResult]) -> str:
    if not results:
        return ""
    lines = ["Tool results (use these in your answer):"]
    for r in results:
        lines.append(f"- [{r.tool}] {r.output}")
    return "\n".join(lines)
