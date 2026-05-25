#!/usr/bin/env python3
"""Debug DuckDuckGo search."""

try:
    from ddgs import DDGS
    print("Testing DuckDuckGo search...")
    with DDGS(timeout=10) as ddgs:
        results = list(ddgs.text("Python programming language", max_results=3))
        print(f"✅ Got {len(results)} results")
        for i, r in enumerate(results[:2], 1):
            print(f"\nResult {i}:")
            print(f"  Title: {r.get('title', 'N/A')[:60]}")
            print(f"  Body: {r.get('body', 'N/A')[:60]}")
            print(f"  Link: {r.get('href', 'N/A')[:60]}")
except ImportError:
    print("❌ ddgs not installed")
except Exception as e:
    print(f"❌ Error: {type(e).__name__}: {e}")
