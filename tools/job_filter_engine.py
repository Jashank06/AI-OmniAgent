"""
job_filter_engine.py
────────────────────
Smart job filtering and scoring engine for the Job Application Bot.
Ensures the bot only applies to high-quality, relevant jobs.

Features:
  ✓ Duplicate detection (URL + title hash)
  ✓ Company/keyword blacklisting
  ✓ Relevance scoring (keyword-based + LLM optional)
  ✓ Freshness filtering
  ✓ Easy Apply detection
  ✓ Salary range matching

Usage:
    from tools.job_filter_engine import job_filter
    if job_filter.should_apply(url, title, company, description):
        # proceed with application
"""

import hashlib
import re
from datetime import datetime, timedelta
from typing import Optional

from tools.job_bot_config import config
from tools.job_ai_brain import ai_brain


class JobFilterEngine:
    """Smart filtering to ensure quality applications only."""

    def __init__(self):
        self._session_applied = 0  # Track within current session

    def should_apply(
        self,
        url: str,
        title: str,
        company: str = "",
        description: str = "",
        salary_text: str = "",
        posted_date: str = "",
        is_easy_apply: bool = True,
        max_daily_limit: Optional[int] = None,
    ) -> tuple[bool, str]:
        """
        Evaluate whether the bot should apply to this job.

        Returns:
            (should_apply: bool, reason: str)
        """
        # ── Check 1: Easy Apply only ─────────────────────────────────────
        if not is_easy_apply:
            return False, "Not Easy Apply (external redirect)"

        # ── Check 2: Daily limit ─────────────────────────────────────────
        limit = max_daily_limit or config.max_applies_per_day
        if config.today_apply_count() >= limit:
            return False, f"Daily limit reached ({limit})"

        # ── Check 3: Session limit ───────────────────────────────────────
        if self._session_applied >= config.max_applies_per_session:
            return False, f"Session limit reached ({config.max_applies_per_session})"

        # ── Check 4: Already applied ─────────────────────────────────────
        if config.is_already_applied(url):
            return False, "Already applied"

        # ── Check 5: Blacklisted company ─────────────────────────────────
        if company:
            for bc in config.blacklisted_companies:
                if bc.lower() in company.lower():
                    return False, f"Blacklisted company: {bc}"

        # ── Check 6: Blacklisted keywords ────────────────────────────────
        text = f"{title} {description}".lower()
        for bk in config.blacklisted_keywords:
            if bk.lower() in text:
                return False, f"Blacklisted keyword: {bk}"

        # ── Check 7: Relevance check ────────────────────────────────────
        relevance = ai_brain.quick_relevance_check(title, description)
        # Relaxed per user request: if it shows up in tech search, apply!
        if relevance < 0.00: 
            return False, f"Low relevance ({relevance:.2f})"

        # ── Check 8: Salary check (if available) ─────────────────────────
        if salary_text:
            min_salary = self._parse_salary(salary_text)
            if min_salary and min_salary < config.min_salary * 0.7:  # 30% tolerance
                return False, f"Salary too low: {salary_text}"

        # All checks passed!
        return True, f"✅ Relevant (score: {relevance:.2f})"

    def mark_applied(
        self,
        url: str,
        title: str,
        company: str = "",
        platform: str = "",
        salary_text: str = "",
        extra: dict = None,
    ):
        """Record a successful job application."""
        record = {
            "url": url,
            "title": title,
            "company": company,
            "platform": platform,
            "salary": salary_text,
            "applied_at": datetime.now().isoformat(),
            "status": "applied",
        }
        if extra:
            record.update(extra)

        config.save_application(record)
        self._session_applied += 1

    def get_session_stats(self, max_daily_limit: Optional[int] = None) -> dict:
        """Get stats for the current session."""
        limit = max_daily_limit or config.max_applies_per_day
        return {
            "session_applied": self._session_applied,
            "today_total": config.today_apply_count(),
            "daily_limit": limit,
            "remaining_today": limit - config.today_apply_count(),
        }

    def _parse_salary(self, salary_text: str) -> Optional[int]:
        """
        Parse salary from text like:
        - "₹5,00,000 - ₹8,00,000"
        - "5-8 LPA"
        - "50,000/month"
        - "₹5L - ₹8L"
        """
        text = salary_text.lower().replace(",", "").replace(" ", "")

        # LPA format: "5-8 lpa" or "5lpa"
        lpa_match = re.findall(r'(\d+(?:\.\d+)?)\s*(?:lpa|lakhs?|lac)', text)
        if lpa_match:
            return int(float(lpa_match[0]) * 100000)

        # Monthly format: "50000/month"
        monthly_match = re.findall(r'(\d+)(?:/month|per\s*month|pm)', text)
        if monthly_match:
            return int(monthly_match[0]) * 12

        # Direct number (likely annual if > 100000)
        nums = re.findall(r'(\d{5,})', text)
        if nums:
            val = int(nums[0])
            if val > 100000:
                return val
            elif val > 10000:
                return val * 12  # Likely monthly

        return None

    def reset_session(self):
        """Reset session counter (call at the start of each bot run)."""
        self._session_applied = 0


# Module-level singleton
job_filter = JobFilterEngine()
