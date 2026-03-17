"""
job_bot_config.py
─────────────────
Centralized configuration for the OmniAgent Job Application Bot.
Loads profile, preferences, filters, and credentials from .env.

Usage:
    from tools.job_bot_config import config
    print(config.job_titles)
    print(config.naukri_email)
"""

import os
import sys
import json
from dataclasses import dataclass, field
from typing import Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ── Helper ────────────────────────────────────────────────────────────────────
def _list(env_key: str, default: str = "") -> list[str]:
    """Parse comma-separated env var into a cleaned list."""
    raw = os.environ.get(env_key, default)
    return [s.strip() for s in raw.split(",") if s.strip()]


# ── Config Class ──────────────────────────────────────────────────────────────
@dataclass
class JobBotConfig:
    """All configuration for the job application bot."""

    # ── Platform Credentials ──────────────────────────────────────────────
    naukri_email: str = os.environ.get("NAUKRI_EMAIL", "")
    naukri_password: str = os.environ.get("NAUKRI_PASSWORD", "")

    internshala_email: str = os.environ.get("INTERNSHALA_EMAIL", "")
    internshala_password: str = os.environ.get("INTERNSHALA_PASSWORD", "")

    indeed_email: str = os.environ.get("INDEED_EMAIL", "")  # OTP-based, limited

    # ── Personal Profile ──────────────────────────────────────────────────
    seeker_name: str = os.environ.get("JOB_SEEKER_NAME", "Jay Kumar")
    seeker_email: str = os.environ.get("JOB_SEEKER_EMAIL", "jaykumar0305@gmail.com")
    seeker_phone: str = os.environ.get("JOB_SEEKER_PHONE", "")
    current_ctc: str = os.environ.get("JOB_CURRENT_CTC", "550000")
    expected_ctc: str = os.environ.get("JOB_EXPECTED_CTC", "800000")
    notice_period: str = os.environ.get("JOB_NOTICE_PERIOD", "7 days")
    experience_years: str = os.environ.get("JOB_EXPERIENCE_YEARS", "2")
    preferred_locations: list[str] = field(default_factory=lambda: _list(
        "JOB_PREFERRED_LOCATIONS",
        "Bangalore,Mumbai,Delhi,Hyderabad,Pune,Chennai,Kolkata,Noida,Gurgaon,Remote"
    ))
    resume_path: str = os.environ.get("JOB_RESUME_PATH", "")

    # ── Extended Profile (for external ATS forms) ─────────────────────
    linkedin_url: str = os.environ.get("JOB_LINKEDIN_URL", "")
    github_url: str = os.environ.get("JOB_GITHUB_URL", "")
    portfolio_url: str = os.environ.get("JOB_PORTFOLIO_URL", "")
    graduation_year: str = os.environ.get("JOB_GRADUATION_YEAR", "")
    degree: str = os.environ.get("JOB_DEGREE", "")
    college: str = os.environ.get("JOB_COLLEGE", "")
    gender: str = os.environ.get("JOB_GENDER", "")
    work_authorization: str = os.environ.get("JOB_WORK_AUTHORIZATION", "Authorized to work")
    address: str = os.environ.get("JOB_ADDRESS", "")

    # ── Skills ────────────────────────────────────────────────────────────
    skills: list[str] = field(default_factory=lambda: _list(
        "JOB_SKILLS",
        "Python,Java,JavaScript,TypeScript,React.js,Next.js,Node.js,Express.js,"
        "Flutter,Dart,HTML,CSS,Tailwind CSS,MongoDB,PostgreSQL,MySQL,SQL,"
        "Firebase,Redis,Docker,Kubernetes,AWS,GCP,Azure,Git,GitHub,"
        "REST API,GraphQL,FastAPI,Django,Flask,Spring Boot,"
        "Machine Learning,Deep Learning,TensorFlow,PyTorch,NLP,"
        "Data Analysis,Pandas,NumPy,Power BI,Tableau,"
        "CI/CD,Jenkins,GitHub Actions,Linux,Nginx,"
        "Android Development,iOS Development,React Native,"
        "Agile,Scrum,Jira,Figma,Postman"
    ))

    # ── Job Search Preferences ────────────────────────────────────────────
    job_titles: list[str] = field(default_factory=lambda: _list(
        "JOB_TITLES",
        "Software Developer,Software Engineer,Full Stack Developer,"
        "Frontend Developer,Backend Developer,Web Developer,"
        "Python Developer,Java Developer,MERN Stack Developer,"
        "React Developer,Node.js Developer,Flutter Developer,"
        "Mobile App Developer,Application Developer,"
        "Data Analyst,Data Engineer,Data Scientist,"
        "Machine Learning Engineer,AI Engineer,"
        "DevOps Engineer,Cloud Engineer,SRE,"
        "Junior Software Engineer,Associate Software Engineer,"
        "Trainee Software Engineer,Graduate Engineer Trainee"
    ))

    min_salary: int = int(os.environ.get("JOB_MIN_SALARY", "400000"))  # ₹4 LPA
    freshness_days: int = int(os.environ.get("JOB_FRESHNESS_DAYS", "7"))

    # ── Safety & Rate Limits ──────────────────────────────────────────────
    max_applies_per_day: int = int(os.environ.get("JOB_MAX_APPLIES_PER_DAY", "250"))
    max_applies_per_session: int = int(os.environ.get("JOB_MAX_APPLIES_PER_SESSION", "20"))
    min_delay_between_applies: int = int(os.environ.get("JOB_MIN_DELAY_SECONDS", "90"))
    max_delay_between_applies: int = int(os.environ.get("JOB_MAX_DELAY_SECONDS", "240"))
    session_browse_warmup: int = int(os.environ.get("JOB_WARMUP_SECONDS", "30"))

    # ── External Apply Settings ───────────────────────────────────────
    allow_external_apply: bool = os.environ.get("JOB_ALLOW_EXTERNAL_APPLY", "true").lower() == "true"
    max_external_form_pages: int = int(os.environ.get("JOB_MAX_EXTERNAL_PAGES", "8"))

    # ── Blacklists ────────────────────────────────────────────────────────
    blacklisted_companies: list[str] = field(default_factory=lambda: _list(
        "JOB_BLACKLISTED_COMPANIES", ""
    ))
    blacklisted_keywords: list[str] = field(default_factory=lambda: _list(
        "JOB_BLACKLISTED_KEYWORDS",
        "unpaid,commission only,volunteer,no stipend,bond,service agreement"
    ))

    # ── Paths ─────────────────────────────────────────────────────────────
    history_file: str = os.path.join("output", "job_applications.json")
    browser_data_dir: str = os.path.join("tmp", "job_bot_browser_data")
    log_file: str = os.path.join("logs", "job_bot.log")

    # ── Telegram Notifications ────────────────────────────────────────────
    telegram_bot_token: str = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id: str = os.environ.get("TELEGRAM_DEFAULT_CHAT_ID", "")

    def __post_init__(self):
        """Ensure output directories exist."""
        for path in [self.history_file, self.log_file]:
            os.makedirs(os.path.dirname(path), exist_ok=True)
        os.makedirs(self.browser_data_dir, exist_ok=True)

    # ── Application History ───────────────────────────────────────────────

    def load_history(self) -> list[dict]:
        """Load applied job history from JSON file."""
        if not os.path.exists(self.history_file):
            return []
        try:
            with open(self.history_file, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []

    def save_application(self, record: dict):
        """Append a job application record to history."""
        history = self.load_history()
        history.append(record)
        with open(self.history_file, "w") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)

    def is_already_applied(self, url: str) -> bool:
        """Check if we've already applied to this job URL."""
        normalized = url.split("?")[0].rstrip("/").lower()
        for record in self.load_history():
            if record.get("url", "").split("?")[0].rstrip("/").lower() == normalized:
                return True
        return False

    def today_apply_count(self) -> int:
        """Count how many jobs were applied to today."""
        from datetime import date
        today = date.today().isoformat()
        return sum(
            1 for r in self.load_history()
            if r.get("applied_at", "").startswith(today)
        )

    def can_apply_today(self) -> bool:
        """Check if we haven't exceeded the daily limit."""
        return self.today_apply_count() < self.max_applies_per_day

    def get_profile_summary(self) -> str:
        """Return a formatted profile summary for LLM context."""
        return (
            f"Name: {self.seeker_name}\n"
            f"Experience: {self.experience_years} years\n"
            f"Current CTC: ₹{int(self.current_ctc):,}\n"
            f"Expected CTC: ₹{int(self.expected_ctc):,}\n"
            f"Notice Period: {self.notice_period}\n"
            f"Locations: {', '.join(self.preferred_locations)}\n"
            f"Key Skills: {', '.join(self.skills[:20])}..."
        )


# Module-level singleton
config = JobBotConfig()
