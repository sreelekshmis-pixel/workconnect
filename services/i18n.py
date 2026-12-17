from flask import session

TRANSLATIONS = {
    "en": {
        "brand": "WorkConnect",
        "tagline": "Local Job & Skill Matching Portal",
        "nav_home": "Home",
        "nav_find_jobs": "Find Jobs",
        "nav_hire_workers": "Hire Workers",
        "nav_about": "About Us",
        "nav_contact": "Contact",
        "nav_worker_portal": "Worker Portal",
        "nav_employer_portal": "Employer Portal",
        "nav_admin_portal": "Admin",
        "nav_logout": "Logout",
        "nav_report": "Report Issue",
        "hero_title": "Find Work. Build Your Future.",
        "hero_subtitle": "Connecting skilled workers with local opportunities.",
        "hero_btn_worker": "Find Jobs (Worker Login)",
        "hero_btn_employer": "Hire Workers (Employer Login)",
        "hero_btn_browse": "Browse Nearby Jobs",
        "sec_categories": "Popular Job Categories",
        "sec_how_it_works": "How WorkConnect Works",
        "sec_featured_jobs": "Featured Nearby Jobs",
        "sec_benefits": "Why Choose WorkConnect?",
        "sec_testimonials": "Voices from Our Community",
        "match_disclaimer": "Estimated suitability score based on skills, locality proximity, availability, and experience — not a guarantee of employment.",
        "wage_disclaimer": "Attendance & wage records are tracked here for transparency; payments are settled directly between employer and worker (no online money transfer).",
        "verified_employer": "Verified Employer",
        "unverified_employer": "Unverified Employer",
        "pending_employer": "Verification Pending",
        "apply_now": "Apply Now",
        "save_favourite": "Save Job",
        "saved_favourite": "Saved",
        "per_day": "/day",
        "btn_search": "Search Jobs",
        "btn_register": "Register",
        "btn_login": "Login",
        "large_text_btn": "Large Text",
    },
    "kn": {
        "brand": "ವರ್ಕ್‌ಕನೆಕ್ಟ್ (WorkConnect)",
        "tagline": "ಸ್ಥಳೀಯ ಉದ್ಯೋಗ ಮತ್ತು ಕೌಶಲ್ಯ ಹೊಂದಾಣಿಕೆ ಪೋರ್ಟಲ್",
        "nav_home": "ಮುಖಪುಟ",
        "nav_find_jobs": "ಕೆಲಸ ಹುಡುಕಿ",
        "nav_hire_workers": "ಕಾರ್ಮಿಕರನ್ನು ನೇಮಿಸಿ",
        "nav_about": "ನಮ್ಮ ಬಗ್ಗೆ",
        "nav_contact": "ಸಂಪರ್ಕಿಸಿ",
        "nav_worker_portal": "ಕಾರ್ಮಿಕರ ಪೋರ್ಟಲ್",
        "nav_employer_portal": "ಉದ್ಯೋಗದಾತರ ಪೋರ್ಟಲ್",
        "nav_admin_portal": "ಆಡಳಿತ",
        "nav_logout": "ಲಾಗ್ ಔಟ್",
        "nav_report": "ಸಮಸ್ಯೆ ವರದಿ ಮಾಡಿ",
        "hero_title": "ಕೆಲಸ ಹುಡುಕಿ. ನಿಮ್ಮ ಭವಿಷ್ಯವನ್ನು ಕಟ್ಟಿಕೊಳ್ಳಿ.",
        "hero_subtitle": "ಕೌಶಲ್ಯಪೂರ್ಣ ಕಾರ್ಮಿಕರನ್ನು ಸ್ಥಳೀಯ ಉದ್ಯೋಗಾವಕಾಶಗಳೊಂದಿಗೆ ಸಂಪರ್ಕಿಸಲಾಗುತ್ತಿದೆ.",
        "hero_btn_worker": "ಕೆಲಸ ಹುಡುಕಿ (ಕಾರ್ಮಿಕ ಲಾಗಿನ್)",
        "hero_btn_employer": "ಕಾರ್ಮಿಕರನ್ನು ನೇಮಿಸಿ (ಉದ್ಯೋಗದಾತ ಲಾಗಿನ್)",
        "hero_btn_browse": "ಹತ್ತಿರದ ಕೆಲಸಗಳನ್ನು ನೋಡಿ",
        "sec_categories": "ಜನಪ್ರಿಯ ಉದ್ಯೋಗ ವಿಭಾಗಗಳು",
        "sec_how_it_works": "ವರ್ಕ್‌ಕನೆಕ್ಟ್ ಹೇಗೆ ಕಾರ್ಯನಿರ್ವಹಿಸುತ್ತದೆ",
        "sec_featured_jobs": "ಹತ್ತಿರದ ಪ್ರಮುಖ ಉದ್ಯೋಗಗಳು",
        "sec_benefits": "ವರ್ಕ್‌ಕನೆಕ್ಟ್ ಏಕೆ ಆಯ್ಕೆ ಮಾಡಬೇಕು?",
        "sec_testimonials": "ನಮ್ಮ ಸಮುದಾಯದ ಅಭಿಪ್ರಾಯಗಳು",
        "match_disclaimer": "ಈ ಶೇಕಡಾವಾರು ಅಂಕವು ಕೌಶಲ್ಯ, ಸ್ಥಳದ ಹತ್ತಿರ, ಲಭ್ಯತೆ ಮತ್ತು ಅನುಭವದ ಆಧಾರದ ಅಂದಾಜು ಸೂಕ್ತತೆ ಸ್ಕೋರ್ ಆಗಿದೆ — ಉದ್ಯೋಗದ ಖಾತರಿಯಲ್ಲ.",
        "wage_disclaimer": "ಹಾಜರಾತಿ ಮತ್ತು ಕೂಲಿ ದಾಖಲೆಗಳನ್ನು ಪಾರದರ್ಶಕತೆಗಾಗಿ ಇಲ್ಲಿ ದಾಖಲಿಸಲಾಗಿದೆ; ಹಣ ಪಾವತಿಯನ್ನು ಉದ್ಯೋಗದಾತ ಮತ್ತು ಕಾರ್ಮಿಕರು ನೇರವಾಗಿ ನಡೆಸುತ್ತಾರೆ.",
        "verified_employer": "ದೃಢೀಕೃತ ಉದ್ಯೋಗದಾತ",
        "unverified_employer": "ದೃಢೀಕರಿಸದ ಉದ್ಯೋಗದಾತ",
        "pending_employer": "ಪರಿಶೀಲನೆ ಬಾಕಿ ಇದೆ",
        "apply_now": "ಈಗಲೇ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ",
        "save_favourite": "ಉಳಿಸಿ",
        "saved_favourite": "ಉಳಿಸಲಾಗಿದೆ",
        "per_day": "/ದಿನ",
        "btn_search": "ಹುಡುಕಿ",
        "btn_register": "ನೋಂದಾಯಿಸಿ",
        "btn_login": "ಲಾಗಿನ್",
        "large_text_btn": "ದೊಡ್ಡ ಅಕ್ಷರ",
    },
}

SKILL_LABELS_KN = {
    "Mason": "ಮೇಸನ್ (ಗಾರೆ ಕೆಲಸಗಾರ)",
    "Painter": "ಪೇಂಟರ್ (ಬಣ್ಣ ಬಳಿಯುವವರು)",
    "Electrician": "ಎಲೆಕ್ಟ್ರಿಷಿಯನ್ (ವಿದ್ಯುತ್ ಕೆಲಸಗಾರ)",
    "Plumber": "ಪ್ಲಂಬರ್ (ಕೊಳಾಯಿ ಕೆಲಸಗಾರ)",
    "Carpenter": "ಬಡಗಿ (ಕಾರ್ಪೆಂಟರ್)",
    "Construction helper": "ನಿರ್ಮಾಣ ಸಹಾಯಕ",
    "Welder": "ವೆಲ್ಡರ್",
    "Cleaning worker": "ಸ್ವಚ್ಛತಾ ಕಾರ್ಮಿಕ",
    "Other daily-wage jobs": "ಇತರೆ ದಿನಗೂಲಿ ಕೆಲಸಗಳು",
}


def get_lang():
    lang = session.get("lang", "en")
    return lang if lang in ("en", "kn") else "en"


def t(key):
    lang = get_lang()
    return TRANSLATIONS.get(lang, TRANSLATIONS["en"]).get(key, TRANSLATIONS["en"].get(key, key))


def skill_label(skill):
    if get_lang() == "kn":
        return SKILL_LABELS_KN.get(skill, skill)
    return skill
