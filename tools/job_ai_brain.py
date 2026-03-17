"""
job_ai_brain.py
───────────────
LLM-powered intelligence for the Job Application Bot.
Uses OmniAgent's hf_client (with Ollama fallback) to:
  1. Answer custom application questions contextually
  2. Generate tailored cover letters per job
  3. Score job relevance vs candidate profile
  4. Generate natural descriptions for text fields

Usage:
    from tools.job_ai_brain import JobAIBrain
    brain = JobAIBrain()
    answer = await brain.answer_question("Why do you want this role?", job_context)
    cover = await brain.generate_cover_letter(job_title, company, description)
"""

import sys
import os
import json
import re
import aiohttp
from dotenv import load_dotenv

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from llm.hf_client import hf_client
from tools.job_bot_config import config
from tools.adaptive_memory import memory_bank

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip().strip("'").strip('"')


class JobAIBrain:
    """AI intelligence for smart job applications with Gemini & Local Memory."""

    def __init__(self):
        self.profile = config.get_profile_summary()

    async def _gemini_generate(self, prompt: str, image_bytes: bytes = None) -> str:
        """Fast generation using Gemini 2.0 Flash Experimental REST API."""
        if not GEMINI_API_KEY:
            return await self._generate(prompt) # Fallback to HF
            
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
        headers = {'Content-Type': 'application/json'}
        
        contents = [{"parts": [{"text": prompt}]}]
        if image_bytes:
            import base64
            b64_img = base64.b64encode(image_bytes).decode('utf-8')
            contents[0]["parts"].append({
                "inline_data": {
                    "mime_type": "image/jpeg",
                    "data": b64_img
                }
            })
            
        data = {"contents": contents}
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=headers, json=data) as resp:
                    if resp.status == 200:
                        json_data = await resp.json()
                        text = json_data.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
                        return text.strip()
                    else:
                        print(f"   ⚠️ Gemini API Error: {resp.status} - {await resp.text()}")
                        return await self._generate(prompt) # Fallback
        except Exception as e:
            print(f"   ⚠️ Gemini Request Failed: {e}")
            return await self._generate(prompt)

    async def analyze_vision_selector(self, base64_image: bytes, description: str) -> str:
        """Self-healing vision fallback: Ask Gemini to find an element."""
        if not GEMINI_API_KEY:
            return ""
        prompt = (
            f"You are a UI automation expert. Look at this screenshot of a job portal.\n"
            f"I am looking for the '{description}'.\n"
            f"If you can see it, describe exactly where it is (e.g., 'top right, blue button') "
            f"or what the exact text on it is. Keep it extremely brief."
        )
        return await self._gemini_generate(prompt, image_bytes=base64_image)

    async def _generate(self, instruction: str, max_tokens: int = 300, temp: float = 0.7) -> str:
        """Internal wrapper for LLM generation with error handling."""
        try:
            response = await hf_client.generate(
                instruction=instruction,
                input_text="",
                max_new_tokens=max_tokens,
                temperature=temp,
            )
            return response.strip()
        except Exception as e:
            print(f"   ⚠️ AI Brain error: {e}")
            return ""

    # ── Cover Letter Generation ───────────────────────────────────────────

    async def generate_cover_letter(
        self,
        job_title: str,
        company: str,
        job_description: str = "",
        platform: str = "general",
    ) -> str:
        """Generate a personalized cover letter for a specific job."""
        instruction = (
            f"Write a concise, professional cover letter for a job application.\n\n"
            f"CANDIDATE PROFILE:\n{self.profile}\n\n"
            f"JOB DETAILS:\n"
            f"- Position: {job_title}\n"
            f"- Company: {company}\n"
            f"- Description: {job_description[:500] if job_description else 'Not provided'}\n\n"
            f"RULES:\n"
            f"- Keep it under 200 words\n"
            f"- Be professional but enthusiastic\n"
            f"- Mention 2-3 specific relevant skills from the candidate's profile\n"
            f"- Reference the company name naturally\n"
            f"- DO NOT use generic templates or placeholder text\n"
            f"- DO NOT start with 'Dear Hiring Manager' — use a more modern opening\n"
            f"- End with a confident closing\n"
            f"- Output ONLY the cover letter text, no headers or metadata"
        )
        return await self._generate(instruction, max_tokens=400, temp=0.75)

    # ── Custom Question Answering ─────────────────────────────────────────

    async def answer_question(
        self,
        question: str,
        job_context: str = "",
    ) -> str:
        """Answer a custom application question using candidate profile + job context."""
        # 1. Check Persistent Memory (SQLite) for instant 0ms answer
        cached_answer = memory_bank.get_answer(question)
        if cached_answer:
            print(f"   ⚡ Memory Bank Hit: Answered instantly.")
            return cached_answer

        # 2. Hardcoded fallback checks just in case memory missed it
        standard_ans = self.answer_standard_field(question)
        if standard_ans:
            memory_bank.save_answer(question, standard_ans)
            return standard_ans

        # 3. Generate new answer via Gemini (Fast)
        instruction = (
            f"Answer this job application question professionally and concisely.\n\n"
            f"CANDIDATE PROFILE:\n{self.profile}\n\n"
            f"JOB CONTEXT: {job_context[:300] if job_context else 'General application'}\n\n"
            f"QUESTION: {question}\n\n"
            f"RULES:\n"
            f"- Be specific and relevant to the candidate's actual experience\n"
            f"- Keep answer under 100 words unless the question demands detail\n"
            f"- Be honest but present strengths positively\n"
            f"- Output ONLY the answer text, no prefix\n"
            f"- If it's a yes/no question, answer directly then briefly elaborate"
        )
        # Use Gemini for speed
        answer = await self._gemini_generate(instruction)
        
        # Save to memory bank for next time
        if answer:
            memory_bank.save_answer(question, answer)
            
        return answer

    # ── Numeric/Choice Questions ──────────────────────────────────────────

    def answer_standard_field(self, field_label: str) -> str:
        """
        Answer common form fields without LLM (faster, deterministic).
        Returns empty string if field is not recognized.
        """
        label = field_label.lower().strip()

        # Experience
        if any(k in label for k in ["years of experience", "total experience", "work experience"]):
            return config.experience_years

        # CTC
        if any(k in label for k in ["current ctc", "current salary", "current annual"]):
            return config.current_ctc
        if any(k in label for k in ["expected ctc", "expected salary", "expected annual"]):
            return config.expected_ctc

        # Notice Period
        if "notice" in label:
            return config.notice_period

        # Location
        if any(k in label for k in ["preferred location", "current location", "city", "preferred city"]):
            return config.preferred_locations[0] if config.preferred_locations else "Bangalore"

        # Name
        if any(k in label for k in ["full name", "your name", "candidate name"]):
            return config.seeker_name

        # Email
        if "email" in label:
            return config.seeker_email

        # Phone
        if any(k in label for k in ["phone", "mobile", "contact number"]):
            return config.seeker_phone

        # Availability
        if any(k in label for k in ["available", "join", "start date", "joining"]):
            return "Can join within 7 days"

        # Skills
        if "skill" in label:
            return ", ".join(config.skills[:10])

        # Relocate
        if "relocat" in label:
            return "Yes"

        # Remote
        if "remote" in label or "work from home" in label:
            return "Yes, open to both remote and on-site"

        # LinkedIn
        if "linkedin" in label:
            return config.linkedin_url

        # GitHub
        if "github" in label:
            return config.github_url

        # Portfolio / Website
        if any(k in label for k in ["portfolio", "website", "personal site", "blog"]):
            return config.portfolio_url

        # Degree / Education
        if any(k in label for k in ["degree", "qualification", "education level"]):
            return config.degree

        # College / University
        if any(k in label for k in ["college", "university", "institution", "school"]):
            return config.college

        # Graduation Year
        if any(k in label for k in ["graduation year", "year of completion", "graduated", "passing year"]):
            return config.graduation_year

        # Gender
        if "gender" in label or label == "sex":
            return config.gender

        # Work Authorization
        if any(k in label for k in ["work auth", "visa", "authorized to work", "sponsorship",
                                     "right to work", "legally authorized", "work permit"]):
            return config.work_authorization

        # Address
        if any(k in label for k in ["address", "street", "residential"]):
            return config.address

        # Current Title/Role
        if any(k in label for k in ["current title", "current role", "current position",
                                     "current designation", "job title"]):
            return config.job_titles[0] if config.job_titles else ""

        # Cover letter (trigger AI generation instead)
        if any(k in label for k in ["cover letter", "motivation letter", "letter of interest"]):
            return ""  # Return empty so AI generates one

        return ""

    # ── Job Relevance Scoring ─────────────────────────────────────────────

    def quick_relevance_check(self, job_title: str, job_description: str = "") -> float:
        """
        Fast keyword-based relevance scoring (0.0 to 1.0).
        No LLM needed — just keyword matching against profile.
        """
        text = f"{job_title} {job_description}".lower()

        # Check blacklisted keywords
        for bk in config.blacklisted_keywords:
            if bk.lower() in text:
                return 0.0

        # Score based on matching job titles
        title_matches = sum(
            1 for jt in config.job_titles
            if jt.lower() in text or any(word in text for word in jt.lower().split() if len(word) > 3)
        )

        # Score based on matching skills
        skill_matches = sum(
            1 for skill in config.skills
            if skill.lower() in text
        )

        # Normalize (max possible = all titles + all skills match)
        max_score = len(config.job_titles) + len(config.skills)
        score = (title_matches * 3 + skill_matches * 2) / max(max_score, 1)

        return min(1.0, score)

    # ── Smart Dropdown Matching ───────────────────────────────────────────

    def match_dropdown_option(self, options: list[str], field_label: str) -> str:
        """
        Given a list of dropdown options and a field label,
        find the best matching option for our profile.
        """
        label = field_label.lower()

        # Experience-related dropdowns
        if "experience" in label:
            exp = int(config.experience_years)
            for opt in options:
                # Match ranges like "1-3 years", "2-4 years"
                nums = re.findall(r'\d+', opt)
                if nums:
                    if len(nums) >= 2:
                        low, high = int(nums[0]), int(nums[1])
                        if low <= exp <= high:
                            return opt
                    elif int(nums[0]) == exp:
                        return opt

        # Notice period dropdowns
        if "notice" in label:
            for opt in options:
                if "immediate" in opt.lower() or "7" in opt or "1 week" in opt.lower():
                    return opt
            # Fallback to shortest
            return options[0] if options else ""

        # Location dropdowns
        if "location" in label or "city" in label:
            for opt in options:
                for loc in config.preferred_locations:
                    if loc.lower() in opt.lower():
                        return opt
            return options[0] if options else ""

        # Default: return first option
        return options[0] if options else ""

    # ── Boolean Question Answering ────────────────────────────────────────

    def answer_boolean_question(self, question: str) -> str:
        """
        Answer Yes/No questions intelligently based on common job form patterns.
        Returns 'Yes', 'No', or '' if unsure.
        """
        q = question.lower()

        # Almost always Yes
        yes_patterns = [
            "willing to relocate", "open to relocation", "authorized to work",
            "legally authorized", "right to work", "available to start",
            "willing to work", "comfortable with", "open to remote",
            "can you commute", "agree to terms", "consent", "acknowledge",
            "confirm", "18 years", "legally eligible", "background check",
            "available for", "interested in",
        ]
        for p in yes_patterns:
            if p in q:
                return "Yes"

        # Almost always No
        no_patterns = [
            "require sponsorship", "need visa", "need sponsorship",
            "require visa", "visa sponsorship", "sponsorship required",
            "disability", "veteran", "have you been convicted",
            "criminal record", "fired from", "terminated from",
            "felony", "misdemeanor",
        ]
        for p in no_patterns:
            if p in q:
                return "No"

        return ""  # Unsure — let AI handle

    # ── Form Field Analysis (Gemini Vision) ───────────────────────────────

    async def analyze_form_fields(self, screenshot: bytes, dom_html: str = "") -> str:
        """
        Use Gemini Vision to analyze a form screenshot and identify fields.
        Returns structured analysis of what fields exist and what to fill.
        """
        prompt = (
            "You are analyzing a job application form.\n"
            "List all visible form fields with their:\n"
            "1. Label/name\n"
            "2. Type (text/dropdown/radio/checkbox/file upload)\n"
            "3. Whether it appears required (asterisk or bold)\n"
            "4. Current value (if pre-filled)\n\n"
            "Be brief and structured. One field per line.\n"
            "Format: LABEL | TYPE | REQUIRED | CURRENT_VALUE"
        )
        if dom_html:
            prompt += f"\n\nDOM context (first 2000 chars):\n{dom_html[:2000]}"

        return await self._gemini_generate(prompt, image_bytes=screenshot)


# Module-level singleton
ai_brain = JobAIBrain()
