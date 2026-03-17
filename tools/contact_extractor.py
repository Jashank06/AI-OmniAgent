"""
contact_extractor.py
────────────────────
Extracts emails and phone numbers from job descriptions.
Saves discovered contacts to output/job_contacts.json.
Sends Telegram alerts when new contacts are found.

Usage:
    from tools.contact_extractor import contact_extractor
    contacts = contact_extractor.extract_from_text(jd_text)
    contact_extractor.save_contact(contacts, job_title, company, url, platform)
"""

import json
import os
import re
from datetime import datetime
from typing import Optional


CONTACTS_FILE = os.path.join("output", "job_contacts.json")

# ── Regex Patterns ────────────────────────────────────────────────────────────
# Email: standard pattern, excludes common non-personal patterns
EMAIL_PATTERN = re.compile(
    r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}',
    re.IGNORECASE
)

# Phone: Indian numbers (10 digits) with optional +91/0 prefix
PHONE_PATTERNS = [
    re.compile(r'(?:\+91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}'),          # +91 9876543210
    re.compile(r'(?:\+91[\s\-]?)?\d{5}[\s\-]?\d{5}'),                # 98765 43210
    re.compile(r'(?:0|\+91)?[\s\-]?\d{2,4}[\s\-]?\d{6,8}'),          # 011-23456789
    re.compile(r'\b[6-9]\d{9}\b'),                                     # 9876543210 (plain)
]

# Domains to exclude (not personal/recruiter emails)
EXCLUDED_EMAIL_DOMAINS = {
    'naukri.com', 'indeed.com', 'internshala.com', 'linkedin.com',
    'example.com', 'test.com', 'email.com', 'gmail.com',
    'sentry.io', 'google.com', 'facebook.com', 'twitter.com',
    'github.com', 'stackoverflow.com', 'w3.org', 'schema.org',
    'jquery.com', 'cloudflare.com', 'amazonaws.com',
    'placeholder.com', 'yourcompany.com', 'company.com',
}

# Patterns that indicate a non-contact email (appears in JS/HTML/legal text)
EXCLUDED_EMAIL_PATTERNS = [
    'noreply', 'no-reply', 'donotreply', 'mailer-daemon',
    'postmaster', 'webmaster', 'abuse@', 'admin@',
    'support@naukri', 'support@indeed', 'info@internshala',
    'privacy@', 'legal@', 'terms@', 'copyright@',
]


class ContactExtractor:
    """Extracts and manages recruiter/HR contact information from job descriptions."""

    def extract_from_text(self, text: str) -> dict:
        """
        Extract emails and phone numbers from text.

        Returns:
            {"emails": ["found@email.com"], "phones": ["9876543210"]}
        """
        if not text:
            return {"emails": [], "phones": []}

        emails = self._extract_emails(text)
        phones = self._extract_phones(text)

        return {"emails": emails, "phones": phones}

    def _extract_emails(self, text: str) -> list[str]:
        """Extract valid, non-generic emails from text."""
        raw_emails = EMAIL_PATTERN.findall(text)
        valid = []

        for email in raw_emails:
            email = email.strip().lower()

            # Skip if domain is excluded
            domain = email.split('@')[1] if '@' in email else ''
            if domain in EXCLUDED_EMAIL_DOMAINS:
                continue

            # Skip if matches excluded pattern
            if any(pat in email for pat in EXCLUDED_EMAIL_PATTERNS):
                continue

            # Skip if it looks like a file extension or code artifact
            if email.endswith(('.png', '.jpg', '.css', '.js', '.html', '.svg')):
                continue

            # Skip very short local parts (likely not real)
            local_part = email.split('@')[0]
            if len(local_part) < 2:
                continue

            if email not in valid:
                valid.append(email)

        return valid

    def _extract_phones(self, text: str) -> list[str]:
        """Extract valid Indian phone numbers from text."""
        phones = set()

        for pattern in PHONE_PATTERNS:
            matches = pattern.findall(text)
            for match in matches:
                # Clean: remove spaces, dashes, +91 prefix
                cleaned = re.sub(r'[\s\-\+]', '', match)
                if cleaned.startswith('91') and len(cleaned) == 12:
                    cleaned = cleaned[2:]
                elif cleaned.startswith('0') and len(cleaned) == 11:
                    cleaned = cleaned[1:]

                # Valid Indian mobile: 10 digits, starts with 6-9
                if len(cleaned) == 10 and cleaned[0] in '6789':
                    phones.add(cleaned)

        return list(phones)

    def save_contact(
        self,
        contacts: dict,
        job_title: str = "",
        company: str = "",
        url: str = "",
        platform: str = "",
    ) -> bool:
        """Save extracted contacts to JSON file. Returns True if new contacts found."""
        emails = contacts.get("emails", [])
        phones = contacts.get("phones", [])

        if not emails and not phones:
            return False

        os.makedirs(os.path.dirname(CONTACTS_FILE), exist_ok=True)

        # Load existing
        existing = []
        if os.path.exists(CONTACTS_FILE):
            try:
                with open(CONTACTS_FILE, "r") as f:
                    existing = json.load(f)
            except (json.JSONDecodeError, IOError):
                existing = []

        # Check for duplicates (same URL)
        existing_urls = {r.get("url", "").lower() for r in existing}
        if url.lower() in existing_urls:
            return False

        record = {
            "job_title": job_title,
            "company": company,
            "url": url,
            "platform": platform,
            "emails": emails,
            "phones": phones,
            "found_at": datetime.now().isoformat(),
        }

        existing.append(record)

        with open(CONTACTS_FILE, "w") as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)

        # Print discovery
        if emails:
            print(f"   📧 Emails found: {', '.join(emails)}")
        if phones:
            print(f"   📱 Phones found: {', '.join(phones)}")

        return True

    def get_all_contacts(self) -> list[dict]:
        """Return all saved contacts."""
        if not os.path.exists(CONTACTS_FILE):
            return []
        try:
            with open(CONTACTS_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []

    def get_summary(self) -> str:
        """Get a formatted summary of all discovered contacts."""
        contacts = self.get_all_contacts()
        if not contacts:
            return "No contacts discovered yet."

        total_emails = sum(len(c.get("emails", [])) for c in contacts)
        total_phones = sum(len(c.get("phones", [])) for c in contacts)

        lines = [
            f"📊 Contact Discovery Summary",
            f"━━━━━━━━━━━━━━━━━━━",
            f"📧 Total emails: {total_emails}",
            f"📱 Total phones: {total_phones}",
            f"📋 From {len(contacts)} job listings",
            "",
        ]

        for c in contacts[-10:]:  # Last 10
            emails_str = ", ".join(c.get("emails", []))
            phones_str = ", ".join(c.get("phones", []))
            info = f"• {c.get('company', '?')} — {c.get('job_title', '?')[:40]}"
            if emails_str:
                info += f"\n  📧 {emails_str}"
            if phones_str:
                info += f"\n  📱 {phones_str}"
            lines.append(info)

        return "\n".join(lines)


# Module-level singleton
contact_extractor = ContactExtractor()
