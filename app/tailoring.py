from __future__ import annotations

import re

from .models import JobRecord

MANUAL_TERMS = [
    "manual testing",
    "regression testing",
    "functional testing",
    "exploratory testing",
    "test cases",
    "test plans",
    "bug reporting",
    "jira",
]
AUTOMATION_TERMS = [
    "automation",
    "playwright",
    "selenium",
    "appium",
    "python",
    "typescript",
    "test scripts",
    "api automation",
]
MOBILE_TERMS = [
    "mobile",
    "android",
    "ios",
    "devices",
    "device",
    "hardware",
    "adb",
    "logcat",
    "firmware",
]
XR_TERMS = ["xr", "ar", "vr", "quest", "mixed reality", "headset"]
API_TERMS = ["api", "postman", "rest", "json", "request", "response validation"]

TEMPLATE_BANKS = {
    "manual": [
        "Strong background in functional, regression, and exploratory testing across user-facing workflows.",
        "Experienced in writing clear bug reports, reproducing issues, and validating fixes with structured test coverage.",
        "Comfortable working with test cases, QA checklists, and day-to-day defect tracking in collaborative teams.",
    ],
    "automation": [
        "Practical exposure to QA automation using tools such as Playwright, Selenium, Appium, Python, or TypeScript-based scripting.",
        "Able to balance automation support with strong manual validation for high-risk and user-critical scenarios.",
        "Familiar with maintaining reliable automated coverage for UI and API-focused workflows.",
    ],
    "mobile": [
        "Experience validating mobile and device-centered workflows across real-world usage scenarios and edge cases.",
        "Comfortable troubleshooting issues through logs, reproducible steps, and close observation of device behavior.",
        "Strong QA focus on stability, usability, and hardware-software interaction.",
    ],
    "xr": [
        "Interested in testing immersive and emerging-device experiences with strong attention to usability, stability, and issue reproduction.",
        "Comfortable validating interaction quality across device, environment, and workflow variations.",
        "Strong quality mindset for XR/AR/VR scenarios where reliability and user experience are tightly connected.",
    ],
    "api": [
        "Familiar with API validation using Postman, request inspection, and response verification.",
        "Able to test integrated workflows through both UI validation and API-level checks.",
        "Comfortable identifying data consistency and integration issues during end-to-end testing.",
    ],
}

INTRO_PARAGRAPHS = {
    "manual_qa": (
        "I'm interested in this role because it aligns strongly with my background in manual QA, "
        "functional/regression testing, bug reporting, and quality-focused validation of user-facing workflows."
    ),
    "automation_qa": (
        "I'm interested in this role because it combines practical QA execution with entry-to-mid level automation, "
        "including tools and workflows related to test scripting, API validation, and modern QA tooling."
    ),
    "mobile_devices_qa": (
        "I'm interested in this role because it matches my focus on QA for mobile and device-centered products, "
        "including validation, defect investigation, and reliable coverage of real-world usage scenarios."
    ),
    "xr_qa": (
        "I'm interested in this role because it aligns with my interest in XR and emerging-device quality, "
        "where careful validation, usability testing, and issue reproduction are critical."
    ),
}

GROUP_PRIORITY = ["manual", "automation", "mobile", "xr", "api"]


def generate_tailored_bullets(job: JobRecord) -> list[str]:
    group_scores = _group_scores(job)
    if job.fit_lane == "mixed":
        selected_groups = _mixed_group_selection(group_scores)
    else:
        selected_groups = [group for group, score in group_scores if score > 0][:3]

    if not selected_groups:
        selected_groups = [_group_from_resume_variant(job.resume_variant)]

    bullets: list[str] = []
    for group in selected_groups:
        bullets.append(TEMPLATE_BANKS[group][0])
        if len(bullets) == 3:
            return bullets

    for group in selected_groups:
        for template in TEMPLATE_BANKS[group][1:]:
            if template not in bullets:
                bullets.append(template)
            if len(bullets) == 3:
                return bullets

    fallback_group = _group_from_resume_variant(job.resume_variant)
    for template in TEMPLATE_BANKS[fallback_group]:
        if template not in bullets:
            bullets.append(template)
        if len(bullets) == 3:
            break

    return bullets


def generate_intro_paragraph(job: JobRecord) -> str:
    return INTRO_PARAGRAPHS.get(job.resume_variant, INTRO_PARAGRAPHS["manual_qa"])


def _group_scores(job: JobRecord) -> list[tuple[str, int]]:
    text = job.combined_text().lower()
    scores = {
        "manual": _count_terms(text, MANUAL_TERMS),
        "automation": _count_terms(text, AUTOMATION_TERMS),
        "mobile": _count_terms(text, MOBILE_TERMS),
        "xr": _count_terms(text, XR_TERMS),
        "api": _count_terms(text, API_TERMS),
    }

    variant_group = _group_from_resume_variant(job.resume_variant)
    scores[variant_group] += 2

    return sorted(
        scores.items(),
        key=lambda item: (item[1], -GROUP_PRIORITY.index(item[0])),
        reverse=True,
    )


def _group_from_resume_variant(resume_variant: str) -> str:
    return {
        "manual_qa": "manual",
        "automation_qa": "automation",
        "mobile_devices_qa": "mobile",
        "xr_qa": "xr",
    }.get(resume_variant, "manual")


def _count_terms(text: str, terms: list[str]) -> int:
    return sum(1 for term in terms if _contains_term(text, term))


def _contains_term(text: str, term: str) -> bool:
    if " " in term or "+" in term:
        return term in text
    return re.search(rf"\b{re.escape(term)}\b", text) is not None


def _mixed_group_selection(group_scores: list[tuple[str, int]]) -> list[str]:
    score_map = dict(group_scores)
    selected_groups = ["manual", "automation"]

    if score_map.get("mobile", 0) > 0:
        selected_groups.append("mobile")
    elif score_map.get("api", 0) > 0:
        selected_groups.append("api")

    for group, score in group_scores:
        if score > 0 and group not in selected_groups:
            selected_groups.append(group)
        if len(selected_groups) == 3:
            break

    return selected_groups[:3]
