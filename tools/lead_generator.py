"""
lead_generator.py
─────────────────
AI-powered Lead Generation Tool for OmniAgent.
Scrapes public search results (via DuckDuckGo) for targeted personas
(Small Businesses, Sales, Students) and extracts public email addresses.
Saves the results directly to a CSV file ready for Email Sender Pro.

Usage:
    python3 lead_generator.py --persona "small business owners" --location "London"
"""

import re
import csv
import time
import argparse
import os
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from urllib.parse import urlparse

# Regex to find standard email addresses
EMAIL_REGEX = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"

# Headers to mimic a real browser and avoid blocking
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

def extract_emails_from_text(text: str) -> set:
    """Extract all valid email addresses from a block of text."""
    found = re.findall(EMAIL_REGEX, text)
    # Filter out common false positives (like image files or common tech emails)
    bad_domains = ["sentry.io", "example.com", "yoursite.com", "domain.com", "email.com"]
    bad_exts = [".png", ".jpg", ".jpeg", ".gif", ".webp"]
    
    clean_emails = set()
    for email in found:
        email = email.lower()
        if any(bad in email for bad in bad_domains):
            continue
        if any(email.endswith(ext) for ext in bad_exts):
            continue
        clean_emails.add(email)
    return clean_emails

def scrape_url_for_emails(url: str, timeout: int = 7) -> set:
    """Download a URL and parse it for emails."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            # Remove scripts and styles
            for script in soup(["script", "style"]):
                script.extract()
            text = soup.get_text(separator=' ')
            return extract_emails_from_text(text)
    except Exception as e:
        # Ignore connect timeouts or SSL errors from random sites
        pass
    return set()

def generate_leads(persona: str, location: str, num_results: int = 20) -> list:
    """
    Search DDG using 'Dorking' techniques to find public profiles
    and directories matching the persona, then scrape them for emails.
    """
    print(f"🔍 Generating leads for: '{persona}' in '{location}'")
    print(f"🌐 Fetching top {num_results} search results...")
    
    # Dorking strategy: Target contact pages, LinkedIn public profiles, or directories
    search_query = f'"{persona}" {location} ("@gmail.com" OR "@yahoo.com" OR "@hotmail.com" OR "contact@")'
    
    search_engine_results = []
    
    try:
        # Try DDG Python API first
        ddgs = DDGS()
        search_engine_results = list(ddgs.text(search_query, max_results=num_results))
    except Exception as e:
        print(f"⚠️ DDG API error: {e}. Falling back to Lite scraping...")
        # Fallback to direct HTML scrape of DDG Lite
        try:
            url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(search_query)}"
            resp = requests.get(url, headers=HEADERS, timeout=10)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, 'html.parser')
                for a in soup.find_all('a', class_='result__snippet', limit=num_results):
                    search_engine_results.append({
                        "href": a.get('href', ''),
                        "title": "Search Result",
                        "body": a.text
                    })
        except Exception as fallback_e:
            print(f"❌ Fallback search engine error: {fallback_e}")
            return []

    if not search_engine_results:
        print("❌ No search results could be retrieved.")
        return []

    print(f"✅ Found {len(search_engine_results)} potential URLs to scan. Scraping now...\n")
    
    leads = []
    seen_emails = set()
    
    for idx, res in enumerate(search_engine_results):
        url = res.get("href")
        title = res.get("title", "")
        print(f"[{idx+1}/{len(search_engine_results)}] Scanning: {url[:60]}...")
        
        # 1. First check if email is right in the search snippet!
        snippet_emails = extract_emails_from_text(res.get("body", ""))
        
        # 2. Then deep scrape the page
        page_emails = scrape_url_for_emails(url)
        
        all_found = snippet_emails.union(page_emails)
        
        for email in all_found:
            if email not in seen_emails:
                domain = urlparse(url).netloc
                leads.append({
                    "Email": email,
                    "Persona": persona,
                    "Location": location,
                    "Source_URL": url,
                    "Source_Domain": domain,
                    "Page_Title": title
                })
                seen_emails.add(email)
                print(f"   🎯 Found Lead: {email}")
                
        time.sleep(1) # Be polite to servers

    return leads

def save_to_csv(leads: list, filename: str):
    """Save the extracted leads to a CSV file."""
    if not leads:
        print("⚠️ No leads found to save.")
        return

    os.makedirs(os.path.dirname(filename), exist_ok=True)
    
    keys = leads[0].keys()
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        dict_writer = csv.DictWriter(f, fieldnames=keys)
        dict_writer.writeheader()
        dict_writer.writerows(leads)
    
    print(f"\n💾 Saved {len(leads)} leads to: {filename}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OmniAgent AI Lead Generator")
    parser.add_argument("--persona", type=str, required=True, help="Target persona (e.g., 'small business owner', 'marketing student')")
    parser.add_argument("--location", type=str, default="", help="Target location (e.g., 'London', 'Remote')")
    parser.add_argument("--results", type=int, default=20, help="Number of Google/DDG Search results to scan")
    
    args = parser.parse_args()
    
    # Auto-generate filename based on persona
    safe_persona = "".join(x if x.isalnum() else "_" for x in args.persona).strip("_")
    timestamp = int(time.time())
    out_file = f"output/leads_{safe_persona}_{timestamp}.csv"
    
    print("=" * 60)
    print("  OmniAgent — AI Lead Generator (Cold Email Scraper)")
    print("=" * 60)
    
    extracted_leads = generate_leads(args.persona, args.location, args.results)
    
    if extracted_leads:
        save_to_csv(extracted_leads, out_file)
        print("🎉 Scraping complete! Ready to import into Email Sender Pro.")
    else:
        print("❌ No emails found. Try broadening the persona or location.")
    print("=" * 60)
