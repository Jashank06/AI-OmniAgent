"""
train/test_hf_integration.py
─────────────────────────────
Quick standalone test for the HuggingFace client integration.
Run from the OmniAgent project root:

    cd "/Users/Jay/Projects/Personal LLM/OmniAgent"
    python train/test_hf_integration.py

Set HF_API_TOKEN in your .env before running.
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Load .env
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

async def main():
    from llm.hf_client import hf_client
    from llm.marketing_prompts import build_marketing_prompt

    print("=" * 60)
    print("OmniAgent — HuggingFace Integration Test")
    print("=" * 60)

    # 1. Health check
    print("\n[1] Health check...")
    ok = await hf_client.health_check()
    print(f"    HF model reachable: {'✅ YES' if ok else '❌ NO (check HF_API_TOKEN in .env)'}")
    if not ok:
        print("\n    ⚠️  Fill in HF_API_TOKEN in .env and retry.")
        return

    # 2. Prompt format test
    print("\n[2] Prompt format:")
    prompt = build_marketing_prompt(
        "Write a catchy Instagram caption for Email Sender Pro.",
        "Target: small business owners"
    )
    print(f"\n{prompt}")

    # 3. Generate marketing copy
    test_cases = [
        ("Write a Facebook ad for Email Sender Pro.",   ""),
        ("Give me a sales pitch for a bulk email tool.", "Target audience: SaaS founders"),
        ("Write a short email subject line for a welcome campaign.", ""),
    ]

    print("\n[3] Generation tests:")
    print("-" * 60)
    for instruction, inp in test_cases:
        print(f"\n📝 Instruction: {instruction}")
        if inp:
            print(f"   Input: {inp}")
        try:
            result = await hf_client.generate(instruction, inp, max_new_tokens=150)
            print(f"🤖 Response: {result[:300]}")
        except Exception as e:
            print(f"❌ Error: {e}")
        print("-" * 60)

    print("\n✅ Integration test complete!")


if __name__ == "__main__":
    asyncio.run(main())
