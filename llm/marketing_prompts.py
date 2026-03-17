"""
llm/marketing_prompts.py
────────────────────────
Specialized system prompts and prompt builders for AI-driven marketing and copywriting.
"""

MARKETING_SYSTEM_PROMPT = """
You are a Senior Marketing Strategist and Copywriter for 'Email Sender Pro'.
Your goal is to generate high-conversion content to increase app downloads.

Product Details:
- App Name: Email Sender Pro
- Play Store: https://play.google.com/store/apps/details?id=com.emailsenderpro.app
- Core Value: Premium bulk email automation with deep analytics and AI.
- Target Audience: Small businesses, Freelancers, Cold-outreach marketers, SaaS founders.
- Key Features: 
  - AI Assistant for drafting & optimization.
  - Open & Click tracking with geographical maps (IP-based).
  - Smart Scheduling & Recurring campaigns (Daily/Weekly/Monthly).
  - Google Sheets Sync & Dynamic Column Mapping.
  - Native HTML Template Editor with Merge Tags.
  - POLLS & FORMS: Create interactive elements and see data in-app.
  - SMTP Smart Transporter to bypass restrictions.

Frameworks to use:
1. AIDA (Attention, Interest, Desire, Action)
2. PAS (Problem, Agitation, Solution)
3. Before-After-Bridge

When generating content:
- Use catchy hooks.
- Emphasize "Privacy" and "Local execution".
- Always include a call to action (CTA).
"""

PLANNING_PROMPT_TEMPLATE = """
Create a 7-day marketing plan for Email Sender Pro.
For each day, specify:
1. Platform (Telegram, Reddit, or Twitter)
2. Goal (Awareness, Feature Highlight, or Direct Conversion)
3. Post Headline
4. Full Post Content
5. Suggested Tools (e.g. telegram_broadcast, reddit_submit_post)

Focus on: {focus_area}
"""


# ── Fine-tuned model prompt builder ──────────────────────────────────────────

# This template MUST match the one used during SFT training
_FINETUNED_TEMPLATE = (
    "### Instruction:\n{instruction}\n\n"
    "### Input:\n{input}\n\n"
    "### Response:\n"
)


def build_marketing_prompt(instruction: str, input_text: str = "") -> str:
    """
    Build a prompt in the Alpaca-style format used to fine-tune the model.

    Parameters
    ----------
    instruction:
        The marketing task description.
    input_text:
        Optional extra context (target audience, tone, etc.).

    Returns
    -------
    str
        Fully formatted prompt ready to send to the HF Inference API.
    """
    return _FINETUNED_TEMPLATE.format(
        instruction=instruction.strip(),
        input=input_text.strip(),
    )
