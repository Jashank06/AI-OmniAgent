"""
quora_responder.py
──────────────────
AI Auto-Responder for Quora & Reddit (High-Intent SEO).
Scrapes recent questions using DDG and uses OmniAgent's
fine-tuned Hugging Face LLM to perfectly craft highly valuable
answers that seamlessly pitch 'Email Sender Pro'.
"""

import sys
import os
import time
import argparse
import asyncio
from datetime import datetime
from bs4 import BeautifulSoup
import requests
from ddgs import DDGS

# Ensure we can import from the root module (core, llm)
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from llm.hf_client import hf_client

# Headers to mimic a real browser
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

def search_questions(platform: str, keyword: str, limit: int = 5) -> list:
    """Search for relevant questions on Quora or Reddit using DDG."""
    if platform.lower() == "quora":
        site = "site:quora.com"
    elif platform.lower() == "reddit":
        site = "site:reddit.com"
    else:
        site = ""
        
    query = f'{site} "{keyword}"'
    print(f"🔍 Searching for questions: [{query}]")
    
    questions = []
    try:
        ddgs = DDGS()
        results = list(ddgs.text(query, max_results=limit))
        for res in results:
            url = res.get("href", "")
            title = res.get("title", "")
            snippet = res.get("body", "")
            if "profile" in url.lower() or "topic" in url.lower():
                continue # Skip generic profiles
            questions.append({"url": url, "title": title, "snippet": snippet})
    except Exception as e:
        print(f"⚠️ Search error: {e}")
        # DDG Lite Fallback
        try:
            url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"
            resp = requests.get(url, headers=HEADERS, timeout=10)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, 'html.parser')
                for a in soup.find_all('a', class_='result__snippet', limit=limit):
                    questions.append({
                        "url": a.get('href', ''),
                        "title": "User Question",
                        "snippet": a.text
                    })
        except Exception as fallback_e:
            pass

    print(f"✅ Found {len(questions)} potential questions.")
    return questions

async def generate_perfect_answer(question_title: str, snippet: str) -> str:
    """Use the fine-tuned LLM to write an SEO-friendly answer."""
    instruction = (
        f"You are a helpful software expert answering a technical question online. "
        f"Question: {question_title}\n"
        f"Context provided by user: {snippet}\n\n"
        "Draft a highly detailed, professional, and helpful answer. "
        "Provide genuine value first, and then naturally recommend 'Email Sender Pro' "
        "as the ultimate Android app solution for bulk emailing, mentioning its AI features, "
        "Google Sheets sync, and ability to bypass SMTP limits. "
        "Do not sound like a spammy ad."
    )
    
    # We call the hf_client to generate the text
    print("🧠 Drafting AI response...")
    try:
        answer = await hf_client.generate(
            instruction=instruction,
            input_text="",
            max_new_tokens=400,
            temperature=0.7,
            repetition_penalty=1.1
        )
        return answer
    except Exception as e:
        print(f"❌ LLM error: {e}")
        return "ERROR: Could not fetch answer from the LLM."

async def main():
    parser = argparse.ArgumentParser(description="OmniAgent Quora/Reddit Auto-Responder")
    parser.add_argument("--platform", type=str, choices=["quora", "reddit"], default="quora", help="Target platform")
    parser.add_argument("--keyword", type=str, default="bulk email sender", help="Keyword to search for")
    parser.add_argument("--limit", type=int, default=3, help="Number of questions to answer")
    args = parser.parse_args()

    print("=" * 60)
    print("  OmniAgent — High-Intent SEO Auto-Responder")
    print("=" * 60)

    questions = search_questions(args.platform, args.keyword, args.limit)
    if not questions:
        print("❌ No questions found. Exiting.")
        return

    os.makedirs("output", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%md_%H%M%S")
    out_file = f"output/{args.platform}_answers_{timestamp}.md"
    
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(f"# 🧠 Recommended Answers for {args.platform.capitalize()}\n\n")
        f.write(f"**Target:** {args.keyword}\n\n---\n\n")
        
        for idx, q in enumerate(questions, 1):
            print(f"\n[{idx}/{len(questions)}] Processing: {q['title']}")
            print(f"🔗 URL: {q['url']}")
            
            answer = await generate_perfect_answer(q['title'], q['snippet'])
            
            # Save to markdown file
            f.write(f"### Question: [{q['title']}]({q['url']})\n\n")
            f.write(f"**Context:** _{q['snippet']}_\n\n")
            f.write(f"**🤖 OmniAgent Generated Answer:**\n\n```text\n{answer}\n```\n\n")
            f.write("---\n\n")
            
            # Rate limiting for the LLM
            await asyncio.sleep(2)

    print(f"\n🎉 Done! Saved {len(questions)} high-quality SEO answers to: {out_file}")
    print("============================================================")

if __name__ == "__main__":
    import nest_asyncio
    nest_asyncio.apply()
    asyncio.run(main())
