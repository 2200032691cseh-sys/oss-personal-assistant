#!/usr/bin/env python3
"""Test tool detection and execution."""

from tools import detect_tools, run_tools

# Test various prompt patterns
test_prompts = [
    "search for Python tutorials",
    "who is Alan Turing?",
    "what is machine learning",
    "find information about climate change",
    "calculate 25 * 19",
    "what time is it"
]

print("=" * 70)
print("TOOL DETECTION & EXECUTION TEST")
print("=" * 70)

for prompt in test_prompts:
    detected = detect_tools(prompt)
    print(f"\n📝 Prompt: {prompt}")
    print(f"🔧 Detected tools: {detected if detected else 'None'}")
    
    # Run tools
    if detected:
        results = run_tools(prompt)
        if results:
            for r in results:
                preview = r.output[:100].replace('\n', ' ')
                success_icon = "✅" if r.success else "❌"
                print(f"   {success_icon} [{r.tool}] {preview}...")

print("\n" + "=" * 70)
print("TEST COMPLETE")
print("=" * 70)
