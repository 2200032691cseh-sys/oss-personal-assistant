#!/usr/bin/env python3
"""Simple integration test for web search."""

from tools import detect_tools, run_tools

print("=" * 70)
print("WEB SEARCH TOOL - INTEGRATION TEST")
print("=" * 70)

test_cases = [
    ("who is Isaac Newton", "Who-is pattern"),
    ("what is artificial intelligence", "What-is pattern"),
    ("find information about climate change", "Find-info pattern"),
]

for prompt, description in test_cases:
    print(f"\nPrompt: {prompt}")
    print(f"Type: {description}")
    
    detected = detect_tools(prompt)
    print(f"Tools: {detected if detected else 'none'}")
    
    if 'web_search' in detected:
        results = run_tools(prompt)
        if results:
            for result in results:
                success = "PASS" if result.success else "FAIL"
                preview = result.output[:80].replace('\n', ' ')
                print(f"Result [{success}]: {preview}...")

print("\n" + "=" * 70)
print("TEST COMPLETE")
print("=" * 70)
