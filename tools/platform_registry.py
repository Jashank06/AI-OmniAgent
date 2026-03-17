"""
platform_registry.py
────────────────────
Universal Platform Registry for the OmniAgent Job Bot.
Defines selectors, URLs, and apply flows for ALL supported platforms.

Each platform config contains:
  - Login flow (URL, email/password selectors, submit button)
  - Search flow (URL template, job card selectors, pagination)
  - Apply flow (button selectors, success indicators, form handlers)
  - Platform metadata (name, type, tier, etc.)

Usage:
    from tools.platform_registry import get_platform, get_all_platforms, PLATFORMS
    cfg = get_platform("timesjobs")
    print(cfg["login"]["url"])
"""

# ── Platform Type Constants ───────────────────────────────────────────────────
TYPE_JOB_PORTAL = "job_portal"       # Traditional job portals (1-click apply)
TYPE_STARTUP = "startup_board"       # Startup/tech job boards
TYPE_FREELANCE = "freelance"         # Freelance/gig platforms
TYPE_PROFILE_ONLY = "profile_only"   # Platforms that need tests/screening first


# ── Helper: Common Popup Selectors ────────────────────────────────────────────
COMMON_POPUP_CLOSE = [
    "button:has-text('Not Now')",
    "button:has-text('Not now')",
    "button:has-text('Later')",
    "button:has-text('No thanks')",
    "button:has-text('Got it')",
    "button:has-text('Dismiss')",
    "button:has-text('Close')",
    "button[aria-label='Close']",
    "button[title='Close']",
    ".modal_close_button",
    "[class*='close-btn']",
    "[class*='closeIcon']",
    "[class*='dismiss']",
    ".cta-close",
    "#close_popup",
]


# ══════════════════════════════════════════════════════════════════════════════
# PLATFORM DEFINITIONS
# ══════════════════════════════════════════════════════════════════════════════

PLATFORMS = {

    # ── TIER 1: Indian Job Portals ────────────────────────────────────────

    "timesjobs": {
        "name": "TimesJobs",
        "type": TYPE_JOB_PORTAL,
        "tier": 1,
        "base_url": "https://www.timesjobs.com",
        "env_email": "TIMESJOBS_EMAIL",
        "env_password": "TIMESJOBS_PASSWORD",
        "login": {
            "url": "https://login.timesinternet.in/login/login?channel=timesjobs",
            "email_selector": "input#email, input[name='email'], input[type='email']",
            "password_selector": "input#password, input[name='password'], input[type='password']",
            "submit_selector": "button[type='submit'], button:has-text('Login'), input[type='submit']",
            "success_indicator": ".user-nav, [class*='logged-in'], .my-profile, a[href*='logout']",
            "popup_close": COMMON_POPUP_CLOSE,
        },
        "search": {
            "url_template": "https://www.timesjobs.com/candidate/job-search.html?searchType=personal498izedSearch&from=submit&txtKeywords={keyword}&txtLocation=",
            "sort_by_date": "&sequence=1&startPage=1",
            "job_card_selector": ".job-bx, .srp-listing, [class*='job-card'], .clearfix.job-bx",
            "title_selector": "h2 a, .heading a, [class*='job-title'] a, .job-bx a.job-title",
            "company_selector": ".joblist-comp-name, [class*='company'], .comp-name, h3.joblist-comp-name",
            "location_selector": ".location-text, [class*='location'], .loc, ul.top-jd-dtl li:nth-child(2)",
            "salary_selector": ".salary, [class*='salary'], .sal",
            "skills_selector": ".tag-li, .more-skills-list li, [class*='skill'] li",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "button:has-text('Apply')",
                "a:has-text('Apply Now')",
                ".btn:has-text('Apply')",
                "a.apply-btn",
                "[class*='apply-button']",
                "button:has-text('Quick Apply')",
            ],
            "external_indicators": ["company site", "external site", "apply on company"],
            "already_applied": ["Already Applied", "already applied"],
            "success_indicators": [
                "text=Application Submitted",
                "text=Successfully Applied",
                "text=applied successfully",
                "text=Thank you for applying",
                "[class*='success']",
                "[class*='applied']",
            ],
            "form_fields": {
                "resume_upload": "input[type='file']",
                "cover_letter": "textarea[name*='cover'], textarea[id*='cover']",
            },
        },
    },

    "shine": {
        "name": "Shine.com",
        "type": TYPE_JOB_PORTAL,
        "tier": 1,
        "base_url": "https://www.shine.com",
        "env_email": "SHINE_EMAIL",
        "env_password": "SHINE_PASSWORD",
        "login": {
            "url": "https://www.shine.com/login/",
            "email_selector": "input#id_email_login, input#email, input[name='email']",
            "password_selector": "input#id_password, input#password, input[name='password']",
            "submit_selector": "button.cls_base_1_pw_login_btn, button[type='submit']:has-text('Login')",
            "success_indicator": "div.user-dropdown--has-dropdown, div.profile-overview, a[href*='/myshine/myprofile/']",
            "popup_close": COMMON_POPUP_CLOSE + [
                "button.close", "span[class*='close']", "span[class*='notificationWebNova_close']",
                ".job-alert-modal__close", ".register-now-modal__close", "button:has-text('Allow')", "span:has-text('Maybe Later')",
                "div[class*='register-now'] span[class*='close']", "div[class*='register-now'] button:has-text('X')",
                ".modal-close", ".close-icon"
            ],
            "guest_indicator": "a:has-text('Login'), button:has-text('Sign In'), a[href*='/login/']",
        },
        "search": {
            "url_template": "https://www.shine.com/job-search/{keyword_slug}-jobs?q={keyword}",
            "sort_by_date": "&sort=1",
            "job_card_selector": "div[itemprop='itemListElement'], div[class*='jobCardNova_jobCard']",
            "title_selector": "h3 a, h2 a, a.jobCardNova_title, [class*='jobCardNova_title'] a, a.job_title",
            "company_selector": "span[class*='jobCardNova_companyName'], .comp_name, [class*='company']",
            "location_selector": "span[class*='jobCardNova_location'], .loc, [class*='location']",
            "salary_selector": "[class*='salary'], .sal",
            "skills_selector": "[class*='skill'] li, .tag li",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "button[class*='jobApplyBtnNova_bigCardBottomApply']",
                "button.jdbigCardBottomApply",
                "button:has-text('Apply')",
                "button:has-text('Quick Apply')",
                "button:has-text('Apply Now')",
                "a:has-text('Apply Now')",
            ],
            "external_indicators": ["company site"],
            "already_applied": ["Already Applied", "Applied"],
            "success_indicators": [
                "text=Application Submitted",
                "text=Successfully applied",
                "button:has-text('Applied')",
                "button:has-text('Already Applied')",
                "a:has-text('Applied')",
                "[class*='success']",
            ],
            "form_fields": {},
        },
    },



    "placementindia": {
        "name": "PlacementIndia",
        "type": TYPE_JOB_PORTAL,
        "tier": 1,
        "base_url": "https://www.placementindia.com",
        "env_email": "PLACEMENTINDIA_EMAIL",
        "env_password": "PLACEMENTINDIA_PASSWORD",
        "login": {
            "url": "https://www.placementindia.com/login.php",
            "email_selector": "input[name='email'], input[name='username'], input[type='email']",
            "password_selector": "input[name='password'], input[type='password']",
            "submit_selector": "button[type='submit'], input[type='submit'], button:has-text('Login')",
            "success_indicator": "[class*='profile'], a[href*='dashboard'], [class*='logged']",
            "popup_close": COMMON_POPUP_CLOSE,
        },
        "search": {
            "url_template": "https://www.placementindia.com/job-search/{keyword_slug}-jobs.htm",
            "sort_by_date": "",
            "job_card_selector": ".job_listing, [class*='job-card'], .job-box",
            "title_selector": "a.job_link, [class*='title'] a, h3 a",
            "company_selector": ".company, [class*='company']",
            "location_selector": ".location, [class*='location']",
            "salary_selector": "[class*='salary']",
            "skills_selector": "[class*='skill'] li",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "button:has-text('Apply')",
                "a:has-text('Apply Now')",
                "[class*='apply']",
            ],
            "external_indicators": ["company site"],
            "already_applied": ["Already Applied"],
            "success_indicators": ["text=Application Submitted", "[class*='success']"],
            "form_fields": {},
        },
    },

    "ncs": {
        "name": "National Career Service",
        "type": TYPE_JOB_PORTAL,
        "tier": 1,
        "base_url": "https://www.ncs.gov.in",
        "env_email": "NCS_EMAIL",
        "env_password": "NCS_PASSWORD",
        "login": {
            "url": "https://www.ncs.gov.in/Pages/Login.aspx",
            "email_selector": "input#email, input[name='email'], input[type='email']",
            "password_selector": "input#password, input[name='password'], input[type='password']",
            "submit_selector": "button[type='submit'], input[type='submit'], button:has-text('Login')",
            "success_indicator": "[class*='profile'], a[href*='dashboard']",
            "popup_close": COMMON_POPUP_CLOSE,
        },
        "search": {
            "url_template": "https://www.ncs.gov.in/Pages/Search.aspx?search={keyword}",
            "sort_by_date": "",
            "job_card_selector": ".job-listing, [class*='job-card'], .result-item",
            "title_selector": "a.job-title, [class*='title'] a, h3 a",
            "company_selector": "[class*='company'], .org-name",
            "location_selector": "[class*='location']",
            "salary_selector": "[class*='salary']",
            "skills_selector": "[class*='skill'] li",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "button:has-text('Apply')",
                "a:has-text('Apply Now')",
                "[class*='apply']",
            ],
            "external_indicators": [],
            "already_applied": ["Already Applied"],
            "success_indicators": ["text=Application Submitted", "[class*='success']"],
            "form_fields": {},
        },
    },

    # ── TIER 2: Tech/Startup Platforms ────────────────────────────────────

    "glassdoor": {
        "name": "Glassdoor",
        "type": TYPE_STARTUP,
        "tier": 2,
        "base_url": "https://www.glassdoor.co.in",
        "env_email": "GLASSDOOR_EMAIL",
        "env_password": "GLASSDOOR_PASSWORD",
        "login": {
            "url": "https://www.glassdoor.co.in/profile/login_input.htm",
            "email_selector": "input#inlineUserEmail, input[name='username'], input[type='email']",
            "password_selector": "input#inlineUserPassword, input[name='password'], input[type='password']",
            "submit_selector": "button[type='submit'], button:has-text('Sign In'), button:has-text('Continue')",
            "success_indicator": "[class*='profile'], [data-test='header-profile'], a[href*='profile']",
            "popup_close": COMMON_POPUP_CLOSE + ["button:has-text('OK')", "[class*='ContentWall-close']"],
        },
        "search": {
            "url_template": "https://www.glassdoor.co.in/Job/{keyword_slug}-jobs-SRCH_KO0,{kw_len}.htm?fromAge=3",
            "sort_by_date": "&sortBy=date&jobType=fulltime",
            "job_card_selector": ".react-job-listing, [data-test='jobListing'], li.jl, [class*='JobCard']",
            "title_selector": "a[data-test='job-link'], .job-title a, [class*='jobTitle'] a, a.jobLink",
            "company_selector": "[data-test='emp-name'], .job-search-key-l44p3q, [class*='EmployerName']",
            "location_selector": "[data-test='emp-location'], [class*='location']",
            "salary_selector": "[data-test='detailSalary'], [class*='salary']",
            "skills_selector": "",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "button[data-test='apply-button']",
                "button:has-text('Easy Apply')",
                "button:has-text('Apply Now')",
                "button:has-text('Apply')",
                "[class*='apply-button']",
            ],
            "external_indicators": ["Apply on Company Site", "company site"],
            "already_applied": ["Applied"],
            "success_indicators": [
                "text=Application submitted",
                "text=Successfully applied",
                "[class*='success']",
            ],
            "form_fields": {
                "resume_upload": "input[type='file']",
            },
        },
    },

    "instahyre": {
        "name": "Instahyre",
        "type": TYPE_STARTUP,
        "tier": 2,
        "base_url": "https://www.instahyre.com",
        "env_email": "INSTAHYRE_EMAIL",
        "env_password": "INSTAHYRE_PASSWORD",
        "login": {
            "url": "https://www.instahyre.com/login/",
            "email_selector": "input#email, input[name='email'], input[type='email']",
            "password_selector": "input#password, input[name='password'], input[type='password']",
            "submit_selector": "button[type='submit'], button:has-text('Login'), button:has-text('Sign In')",
            "success_indicator": "a:has-text('Sign Out'), a[href*='sign-out'], nav a:has-text('Opportunities')",
            "popup_close": COMMON_POPUP_CLOSE,
        },
        "search": {
            # Job cards: each card is .opportunity-card with an <a> link containing the job URL
            "url_template": "https://www.instahyre.com/search-jobs/?designation={keyword}",
            "sort_by_date": "",  # Instahyre default sort is relevance; date sort breaks results
            "job_card_selector": ".opportunity-card",
            # The main card link (a#employer-profile-opportunity or a.row.text-link) has the href
            # Title is inside .job-title-container > div
            "title_selector": "a#employer-profile-opportunity, a.row.text-link, a.text-link",
            "company_selector": ".company-name, h4, [class*='company']",
            "location_selector": ".location, [class*='location']",
            "salary_selector": "[class*='salary']",
            "skills_selector": "[class*='skill'] span, .skill-tag",
            # href is on the <a> itself — grab from that link
            "link_attr": "href",
        },
        "apply": {
            # NO modal_trigger_selector — job cards already have a URL, navigate directly.
            # The job detail page (e.g. /job-384823-...) has an Apply button.
            "apply_button": [
                "button.btn-primary:has-text('Apply')",
                "button.btn-lg:has-text('Apply')",
                "button:has-text('Apply')",
                "button.btn-primary:has-text('Interested')",
                "button:has-text('Interested')",
                "button.btn-primary:has-text('Accept')",
                "button:has-text('Accept')",
            ],
            "external_indicators": [],
            "already_applied": ["Application sent", "Applied", "Accepted", "Already Applied"],
            "success_indicators": [
                "text=Application sent",
                "button:has-text('Application sent')",
                "text=Applied successfully",
                "text=Accepted",
                "[class*='success']",
            ],
            "form_fields": {},
        },
    },

    "hirist": {
        "name": "Hirist",
        "type": TYPE_STARTUP,
        "tier": 2,
        "base_url": "https://www.hirist.tech",
        "env_email": "HIRIST_EMAIL",
        "env_password": "HIRIST_PASSWORD",
        "daily_limit": 100, # Per user request: 100 apps daily
        "login": {
            "url": "https://www.hirist.tech/login",
            "trigger_selector": "button:has-text('Jobseeker Login')",
            "email_selector": "input[placeholder*='Email' i], input[type='email'], input#usernameField",
            "password_selector": "input[placeholder*='password'], input[name='password'], input[type='password']",
            "submit_selector": ".MuiDialog-root button:has-text('Login'), button[class*='MuiButton-fullWidth']:has-text('Login')",
            "success_indicator": "[class*='profile'], a[href*='dashboard'], .MuiAvatar-root, a[href*='/recruiter/']",
            "popup_close": COMMON_POPUP_CLOSE + [
                ".MuiDialog-root button:has([data-testid='CloseIcon'])", 
                "button:has-text('Got it')",
                "button:has-text('Accept All')"
            ],
        },
        "search": {
            "url_template": "https://www.hirist.tech/search/{keyword_slug}-jobs.html",
            "experience_filter": "?minexp=0&maxexp=2&posting=3", # 0-2 years, < 3 days
            "sort_by_date": "&sort=date",
            "job_card_selector": "div:has(> a[href*='/j/'])",
            "title_selector": "a[href*='/j/']",
            "company_selector": "a[href*='careers'], .company-name",
            "location_selector": ".location, [class*='location']",
            "salary_selector": "[class*='salary']",
            "skills_selector": "[class*='skill'] span",
            "link_attr": "href",
        },
        "bulk_apply": {
            "enabled": True,
            "checkbox_selector": "input.PrivateSwitchBase-input",
            "disabled_label_class": "Mui-disabled",
            "submit_selector": "button:has-text('Apply All')",
            "max_batch": 50, # Hirist supports up to 50 at once
        },
        "apply": {
            "apply_button": [
                "button:has-text('Apply')",
                "a:has-text('Apply')",
                "button:has-text('Apply Now')",
                "a:has-text('Apply Now')",
                "[class*='apply-button']",
                ".MuiButton-containedPrimary:has-text('Apply')",
            ],
            "external_indicators": ["company site", "apply on company", "external"],
            "already_applied": ["Applied", "already applied"],
            "success_indicators": [
                "button:has-text('Applied')", 
                "text=Applied successfully", 
                ".MuiAlert-message", 
                "text=Application submitted",
                "text=Applied",
                "[class*='success']"
            ],
            "form_fields": {},
        },
    },

    "cutshort": {
        "name": "Cutshort",
        "type": TYPE_STARTUP,
        "tier": 2,
        "base_url": "https://cutshort.io",
        "env_email": "CUTSHORT_EMAIL",
        "env_password": "CUTSHORT_PASSWORD",
        "login": {
            "url": "https://cutshort.io/login",
            "email_selector": "input[name='email'], input[type='email'], input[placeholder*='email' i]",
            "password_selector": "input[name='password'], input[type='password']",
            "submit_selector": "button[type='submit'], button:has-text('Login'), button:has-text('Sign In')",
            "success_indicator": "[class*='profile'], [class*='avatar'], a[href*='profile']",
            "popup_close": COMMON_POPUP_CLOSE,
        },
        "search": {
            "url_template": "https://cutshort.io/jobs?q={keyword}",
            "sort_by_date": "&sort=recent",
            "job_card_selector": "[class*='job-card'], [class*='listing'], .opportunity-card",
            "title_selector": "[class*='title'] a, h3 a, .job-title a",
            "company_selector": "[class*='company'], .company-name",
            "location_selector": "[class*='location']",
            "salary_selector": "[class*='salary']",
            "skills_selector": "[class*='skill'] span, .tech-tag",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "button:has-text('Apply')",
                "button:has-text('I am interested')",
                "button:has-text('Apply Now')",
                "[class*='apply']",
            ],
            "external_indicators": [],
            "already_applied": ["Applied", "Interested"],
            "success_indicators": ["text=Applied", "text=Interest shown", "[class*='success']"],
            "form_fields": {},
        },
    },


    "dice": {
        "name": "Dice",
        "type": TYPE_STARTUP,
        "tier": 2,
        "base_url": "https://www.dice.com",
        "env_email": "DICE_EMAIL",
        "env_password": "DICE_PASSWORD",
        "login": {
            "url": "https://www.dice.com/dashboard/login",
            "email_selector": "input[name='email'], input[type='email']",
            "password_selector": "input[type='password']",
            "submit_selector": "button:has-text('Sign In'), button[type='submit']",
            "continue_selector": "button:has-text('Continue')",
            "success_indicator": "a:has-text('Logout'), a[href*='logout'], [class*='profile-name'], button[aria-label*='Profile']",
            "popup_close": COMMON_POPUP_CLOSE + [
                "button[aria-label='Allow all']",
                ".cmp-button-accept",
                "#cmp-welcome-buttons button:first-child",
                "button:has-text('Accept All')"
            ],
            "two_step": True,
        },
        "search": {
            "url_template": "https://www.dice.com/jobs?q={keyword}&countryCode=IN&radius=30&radiusUnit=mi&page=1&pageSize=20&filters.postedDate=THREE&language=en",
            "sort_by_date": "&sort=date",
            "job_card_selector": "d-search-card, [class*='card-job'], .card, [data-cy='search-card']",
            "title_selector": "a.card-title-link, a[aria-label][href*='/job-detail/'], a[data-cy='card-title-link'], h5 a",
            "company_selector": "a[href*='/company-profile/'], [data-cy='search-result-company-name'], [class*='company']",
            "location_selector": "[class*='location'], [data-cy='search-result-location']",
            "salary_selector": "[class*='salary']",
            "skills_selector": "[class*='skill'] span",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "a:has-text('Apply Now')",
                "button:has-text('Easy Apply')",
                "a:has-text('Apply')",
                "[data-cy='apply-button']",
            ],
            "external_indicators": ["company site", "external"],
            "already_applied": ["Applied", "Continue Application"],
            "success_indicators": ["text=Fantastic!", "text=application is on its way", "text=Application submitted"],
            "form_fields": {
                "resume_upload": "input[type='file']",
            },
        },
    },

    # ── TIER 3: Freelance Platforms ────────────────────────────────────────

    "upwork": {
        "name": "Upwork",
        "type": TYPE_FREELANCE,
        "tier": 3,
        "base_url": "https://www.upwork.com",
        "env_email": "UPWORK_EMAIL",
        "env_password": "UPWORK_PASSWORD",
        "login": {
            "url": "https://www.upwork.com/ab/account-security/login",
            "email_selector": "input#login_username, input[name='login[username]']",
            "password_selector": "input#login_password, input[name='login[password]']",
            "submit_selector": "button#login_control_continue, button[type='submit']",
            "success_indicator": "[class*='nav-profile'], [class*='user-avatar']",
            "popup_close": COMMON_POPUP_CLOSE,
            "two_step": True,  # Upwork has email then password on separate pages
        },
        "search": {
            "url_template": "https://www.upwork.com/nx/search/jobs/?q={keyword}&sort=recency&per_page=20",
            "sort_by_date": "&sort=recency",
            "job_card_selector": "[data-test='job-tile-list'] section, [class*='job-tile'], article.job-tile",
            "title_selector": "a[class*='up-n-link'], h2 a, [class*='title'] a",
            "company_selector": "[class*='client-name'], [data-test='client']",
            "location_selector": "[class*='location'], [data-test='location']",
            "salary_selector": "[class*='budget'], [data-test='budget'], [class*='amount']",
            "skills_selector": "[class*='skill'] span, .up-skill-badge",
            "description_selector": "[class*='description'], [data-test='description']",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "button:has-text('Apply Now')",
                "a:has-text('Apply Now')",
                "button:has-text('Submit a Proposal')",
            ],
            "proposal_field": "textarea#cover_letter, textarea[name*='cover'], [class*='proposal'] textarea",
            "bid_field": "input[name*='rate'], input[name*='amount'], input[type='number']",
            "submit_proposal": "button:has-text('Submit'), button:has-text('Send'), button[type='submit']",
            "success_indicators": ["text=Proposal submitted", "text=submitted", "[class*='success']"],
            "connects_indicator": "[class*='connect'], [data-test='connects']",
        },
        "freelance": {
            "project_types": ["web development", "mobile app", "data science", "python", "react",
                              "full stack", "api development", "flutter", "machine learning"],
            "hourly_rate_min": 15,
            "hourly_rate_max": 40,
            "fixed_rate_multiplier": 1.2,
        },
    },



    "flexjobs": {
        "name": "FlexJobs",
        "type": TYPE_FREELANCE,
        "tier": 3,
        "base_url": "https://www.flexjobs.com",
        "env_email": "FLEXJOBS_EMAIL",
        "env_password": "FLEXJOBS_PASSWORD",
        "login": {
            "url": "https://www.flexjobs.com/login",
            "email_selector": "input[name='email'], input[type='email']",
            "password_selector": "input[name='password'], input[type='password']",
            "submit_selector": "button[type='submit'], button:has-text('Log In')",
            "success_indicator": "[class*='profile'], a[href*='dashboard']",
            "popup_close": COMMON_POPUP_CLOSE,
        },
        "search": {
            "url_template": "https://www.flexjobs.com/search?search={keyword}&location=",
            "sort_by_date": "&sort=newest",
            "job_card_selector": ".sc-job-card, [class*='job-card'], .result-item",
            "title_selector": "a.sc-job-card__title, [class*='title'] a, h3 a",
            "company_selector": ".sc-job-card__company, [class*='company']",
            "location_selector": ".sc-job-card__location, [class*='location']",
            "salary_selector": "[class*='salary']",
            "skills_selector": "",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "button:has-text('Apply')",
                "a:has-text('Apply Now')",
                "[class*='apply']",
            ],
            "external_indicators": ["external", "company site"],
            "already_applied": ["Applied"],
            "success_indicators": ["text=Applied", "[class*='success']"],
            "form_fields": {},
        },
    },

    # ── PROFILE-ONLY Platforms (Tests/Screening Required) ─────────────────



    "toptal": {
        "name": "Toptal",
        "type": TYPE_PROFILE_ONLY,
        "tier": 3,
        "base_url": "https://www.toptal.com",
        "env_email": "TOPTAL_EMAIL",
        "env_password": "TOPTAL_PASSWORD",
        "note": "Requires screening. Bot will apply to join the network.",
        "login": {
            "url": "https://www.toptal.com/users/login",
            "email_selector": "input[name='email'], input[type='email']",
            "password_selector": "input[name='password'], input[type='password']",
            "submit_selector": "button[type='submit'], button:has-text('Log In')",
            "success_indicator": "[class*='profile'], a[href*='dashboard']",
            "popup_close": COMMON_POPUP_CLOSE,
        },
        "search": {"url_template": "", "job_card_selector": ""},
        "apply": {
            "apply_button": ["a:has-text('Apply as a Freelancer')"],
            "success_indicators": [],
        },
    },

    "turing": {
        "name": "Turing",
        "type": TYPE_PROFILE_ONLY,
        "tier": 3,
        "base_url": "https://www.turing.com",
        "env_email": "TURING_EMAIL",
        "env_password": "TURING_PASSWORD",
        "note": "Requires coding tests. Bot will sign up / update profile.",
        "login": {
            "url": "https://developers.turing.com/login",
            "email_selector": "input[name='email'], input[type='email']",
            "password_selector": "input[name='password'], input[type='password']",
            "submit_selector": "button[type='submit'], button:has-text('Login')",
            "success_indicator": "[class*='profile'], a[href*='dashboard']",
            "popup_close": COMMON_POPUP_CLOSE,
        },
        "search": {
            "url_template": "https://www.turing.com/remote-developer-jobs?skills={keyword}",
            "sort_by_date": "",
            "job_card_selector": "[class*='job-card'], .job-listing",
            "title_selector": "[class*='title'] a, h3 a",
            "company_selector": "[class*='company']",
            "location_selector": "Remote",
            "salary_selector": "[class*='salary']",
            "skills_selector": "[class*='skill'] span",
            "link_attr": "href",
        },
        "apply": {
            "apply_button": [
                "button:has-text('Apply')",
                "a:has-text('Apply Now')",
            ],
            "success_indicators": ["text=Applied", "[class*='success']"],
        },
    },
}


# ══════════════════════════════════════════════════════════════════════════════
# API Functions
# ══════════════════════════════════════════════════════════════════════════════

def get_platform(name: str) -> dict:
    """Get platform config by name (case-insensitive)."""
    key = name.lower().replace(" ", "").replace("-", "").replace(".", "")
    # Also try common aliases
    aliases = {
        "nationalcareerservice": "ncs",
        "shinecom": "shine",
    }
    key = aliases.get(key, key)
    return PLATFORMS.get(key, {})


def get_all_platforms() -> dict:
    """Return all platform configs."""
    return PLATFORMS


def get_platforms_by_tier(tier: int) -> list[str]:
    """Get platform names for a specific tier."""
    return [name for name, cfg in PLATFORMS.items() if cfg.get("tier") == tier]


def get_platforms_by_type(platform_type: str) -> list[str]:
    """Get platform names for a specific type."""
    return [name for name, cfg in PLATFORMS.items() if cfg.get("type") == platform_type]


def get_job_portal_platforms() -> list[str]:
    """Get all job portal platforms (Tier 1 + 2 non-freelance)."""
    return [
        name for name, cfg in PLATFORMS.items()
        if cfg.get("type") in (TYPE_JOB_PORTAL, TYPE_STARTUP)
    ]


def get_freelance_platforms() -> list[str]:
    """Get all freelance platforms."""
    return [name for name, cfg in PLATFORMS.items() if cfg.get("type") == TYPE_FREELANCE]


def list_all_platform_names() -> list[str]:
    """Get sorted list of all platform names."""
    return sorted(PLATFORMS.keys())
