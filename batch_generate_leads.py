"""
batch_generate_leads.py
───────────────────────
Automated script to run OmniAgent's Lead Generator across
multiple high-value categories/personas to maximize the extraction
of public email addresses for marketing campaigns.

Categories:
1. Small Business Owners
2. Marketing Agencies
3. Real Estate Agents
4. University Student Clubs
5. Freelance Designers
6. E-commerce Store Owners
7. Tech Startups
8. Local Restaurants
9. Gym Owners
10. Event Planners
"""

import subprocess
import time

CATEGORIES = [
    "small business owner",
    "marketing agency",
    "real estate agent",
    "university student club",
    "freelance designer",
    "ecommerce store owner",
    "tech startup founder",
    "local restaurant manager",
    "gym owner",
    "event planner"
]

LOCATION = "United States"
RESULTS_PER_SEARCH = 30  # Search deeper to find more emails

def main():
    print("=" * 60)
    print("  OmniAgent — Batch AI Lead Generation")
    print("=" * 60)
    print(f"Targeting {len(CATEGORIES)} distinct categories in {LOCATION}...\n")

    for i, category in enumerate(CATEGORIES, 1):
        print(f"\n[{i}/{len(CATEGORIES)}] Starting extraction for: {category.upper()}")
        
        command = [
            "python3",
            "tools/lead_generator.py",
            "--persona", category,
            "--location", LOCATION,
            "--results", str(RESULTS_PER_SEARCH)
        ]
        
        try:
            # Run the generator and stream output to the console
            subprocess.run(command, check=True)
            print(f"✅ Completed category: {category}")
        except subprocess.CalledProcessError as e:
            print(f"❌ Error running extraction for {category}: {e}")
            
        print("Waiting 5 seconds before next search to avoid rate limits...\n")
        time.sleep(5)

    print("=" * 60)
    print("🎉 All 10 categories processed! Check the 'output/' folder for CSVs.")
    print("=" * 60)


if __name__ == "__main__":
    main()
