from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from .models import JobRecord

QA_TITLE_TERMS = [
    "qa",
    "quality assurance",
    "test engineer",
    "test analyst",
    "qa analyst",
    "qa tester",
    "software qa engineer",
    "manual qa",
    "quality engineer",
    "test automation",
    "automation test",
]

MANUAL_QA_TITLE_TERMS = [
    "manual qa",
    "qa tester",
    "manual tester",
    "qa analyst",
    "test analyst",
]
MANUAL_QA_PLAIN_TITLE_TERMS = [
    "qa tester",
    "manual qa",
    "qa analyst",
    "test analyst",
]

AUTOMATION_QA_TITLE_TERMS = [
    "qa automation",
    "automation test",
    "test automation",
    "automation engineer",
    "qa automation engineer",
]

ENGINEERING_ONLY_TITLE_TERMS = [
    "software engineer",
    "backend engineer",
    "frontend engineer",
    "full stack engineer",
    "platform engineer",
    "data engineer",
    "infrastructure engineer",
    "distributed systems engineer",
    "application engineer",
]

ENGINEERING_STYLE_TITLE_TERMS = [
    "software engineer",
    "engineer",
    "developer",
]

SENIOR_TITLE_TERMS = [
    "senior",
    "sr",
    "sr.",
    "staff",
    "principal",
    "lead",
    "manager",
    "head",
    "director",
    "vice president",
    "vp",
]

SDET_TITLE_TERMS = [
    "sdet",
    "software development engineer in test",
    "software engineer in test",
]

QA_OR_TEST_SIGNAL_TERMS = QA_TITLE_TERMS + ["test", "tester", "quality"]
DESCRIPTION_SKIP_TERMS = ["8+ years", "10+ years", "people management"]

MANUAL_TERMS = [
    "manual testing",
    "regression testing",
    "regression",
    "functional testing",
    "functional",
    "exploratory testing",
    "exploratory",
    "test cases",
    "test plans",
    "bug reporting",
    "jira",
    "defect tracking",
    "validation",
]

AUTOMATION_TERMS = [
    "automation",
    "playwright",
    "selenium",
    "appium",
    "python",
    "typescript",
    "test scripts",
    "ui automation",
    "qa automation",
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
    "device testing",
]

XR_TERMS = ["xr", "ar", "vr", "quest", "mixed reality", "headset"]
API_TERMS = ["api", "api testing", "postman", "rest", "json", "request", "response validation"]
PRODUCT_ENGINEERING_TITLE_TERMS = [
    "software engineer",
    "backend engineer",
    "frontend engineer",
    "platform engineer",
    "full stack engineer",
]
TECHNICAL_SIGNAL_TERMS = [
    "automation",
    "playwright",
    "selenium",
    "appium",
    "python",
    "typescript",
    "api automation",
    "mobile",
    "android",
    "ios",
    "devices",
    "hardware",
    "adb",
    "logcat",
    "firmware",
    "xr",
    "vr",
    "ar",
    "quest",
    "mixed reality",
    "headset",
    "api",
    "postman",
    "rest",
    "json",
    "request",
    "response validation",
]
AUTOMATION_FIT_LANES = {"automation_qa", "mixed"}
QA_LIKE_FIT_LANES = {"manual_qa", "automation_qa", "mobile_devices", "xr", "mixed"}

STRONG_KEYWORD_CAP = 48
MEDIUM_KEYWORD_CAP = 24
NEGATIVE_KEYWORD_CAP = 56
MANUAL_TITLE_BONUS = 10
AUTOMATION_TITLE_BONUS = 10
HIGH_PRIORITY_COMPANY_BONUS = 10
MEDIUM_PRIORITY_COMPANY_BONUS = 5
RECENT_POSTING_0_3_DAYS_BONUS = 12
RECENT_POSTING_4_7_DAYS_BONUS = 8
RECENT_POSTING_8_14_DAYS_BONUS = 4
NON_QA_ENGINEERING_PENALTY = -40
NO_QA_TITLE_SIGNAL_PENALTY = -25
TITLE_FIT_MISMATCH_PENALTY = -20
SENIOR_PENALTY = -35
SDET_PENALTY = -35
MANUAL_QA_PLAIN_TITLE_BONUS = 8
MANUAL_CLUSTER_BONUS = 22
AUTOMATION_CLUSTER_BONUS = 18
MOBILE_CLUSTER_BONUS = 13
XR_CLUSTER_BONUS = 10
API_CLUSTER_BONUS = 10
ENGINEERING_WITHOUT_QA_CLUSTER_PENALTY = -20
SENIOR_AUTOMATION_CLUSTER_PENALTY = -20
PRODUCT_ENGINEERING_CLUSTER_PENALTY = -25


def normalize_text(text: str) -> str:
    normalized = re.sub(r"[-_/(),:]+", " ", text.lower())
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized.strip()


def contains_term(text: str, terms: list[str]) -> bool:
    return any(_contains_single_term(text, term) for term in terms)


def count_term_matches(text: str, terms: list[str]) -> int:
    return len(_matched_terms(text, terms))


def is_qa_role(title: str) -> bool:
    return contains_term(title, QA_TITLE_TERMS)


def has_review_title_signal(title: str) -> bool:
    return contains_term(title, QA_OR_TEST_SIGNAL_TERMS)


def is_target_location(location: str, search: dict[str, Any]) -> bool:
    location_text = normalize_text(location)
    if not location_text:
        return False

    configured_locations = [
        normalize_text(value)
        for value in search.get("locations_include", [])
        if normalize_text(value) and normalize_text(value) != "remote"
    ]
    if any(value and value in location_text for value in configured_locations):
        return True

    if _contains_single_term(location_text, "california"):
        return True

    return _contains_single_term(location_text, "ca")


def compute_posted_age_days(posted_at: str) -> int | None:
    value = (posted_at or "").strip()
    if not value:
        return None

    parsed_datetime = _parse_datetime(value)
    if parsed_datetime is None:
        return None

    current_date = datetime.now(timezone.utc).date()
    age_days = (current_date - parsed_datetime.date()).days
    return max(age_days, 0)


def detect_fit_lane(job: JobRecord) -> str:
    text = job.combined_text()
    title = job.title
    manual_count = count_term_matches(text, MANUAL_TERMS)
    automation_count = count_term_matches(text, AUTOMATION_TERMS)
    mobile_count = count_term_matches(text, MOBILE_TERMS)
    xr_count = count_term_matches(text, XR_TERMS)
    qa_signal_count = manual_count + automation_count + int(is_qa_role(title))

    if manual_count >= 2 and automation_count >= 2:
        return "mixed"

    if xr_count >= 2 or (
        xr_count >= 1
        and xr_count >= mobile_count
        and xr_count >= manual_count
        and xr_count >= automation_count
    ):
        return "xr"

    if mobile_count >= 2:
        if mobile_count > manual_count and mobile_count > automation_count:
            return "mobile_devices"
        if qa_signal_count >= 3:
            return "mixed"

    if automation_count >= 2 and automation_count > manual_count:
        return "automation_qa"

    if manual_count >= 2 and manual_count > automation_count:
        return "manual_qa"

    if mobile_count >= 2:
        return "mobile_devices"

    if is_qa_role(title):
        if contains_term(title, AUTOMATION_QA_TITLE_TERMS) or automation_count > 0:
            return "automation_qa"
        return "manual_qa"

    return "weak_match"


def score_job(job: JobRecord, config: dict[str, Any]) -> JobRecord:
    scoring = config["scoring"]
    search = config["search"]
    full_text = normalize_text(job.combined_text())
    title_text = normalize_text(job.title)
    location_text = normalize_text(job.location)
    initial_fit_lane = detect_fit_lane(job)
    fit_lane = initial_fit_lane

    score = 0
    reasons: list[str] = []
    score_buckets = {
        "title_score": 0,
        "keyword_score": 0,
        "bonus_score": 0,
        "cluster_score": 0,
        "penalty_score": 0,
        "recency_score": 0,
        "company_score": 0,
    }
    should_skip = False

    def add_score(amount: int, bucket: str, reason: str | None = None) -> None:
        nonlocal score
        if not amount:
            return
        score += amount
        score_buckets[bucket] += amount
        if reason:
            reasons.append(reason)

    title_match = _best_title_match(
        title_text,
        search["titles_priority_high"],
        search["titles_priority_medium"],
    )
    if title_match is not None:
        match_type, phrase = title_match
        if match_type == "high":
            weight = scoring["title_high_weight"]
            add_score(weight, "title_score", f"title_high_match (+{weight}): {phrase}")
        else:
            weight = scoring["title_medium_weight"]
            add_score(weight, "title_score", f"title_medium_match (+{weight}): {phrase}")

    if contains_term(title_text, MANUAL_QA_TITLE_TERMS):
        add_score(
            MANUAL_TITLE_BONUS,
            "title_score",
            f"manual_title_bonus (+{MANUAL_TITLE_BONUS})",
        )

    if contains_term(title_text, MANUAL_QA_PLAIN_TITLE_TERMS):
        add_score(
            MANUAL_QA_PLAIN_TITLE_BONUS,
            "title_score",
            f"manual_qa_plain_title_bonus (+{MANUAL_QA_PLAIN_TITLE_BONUS})",
        )

    if contains_term(title_text, AUTOMATION_QA_TITLE_TERMS):
        add_score(
            AUTOMATION_TITLE_BONUS,
            "title_score",
            f"automation_title_bonus (+{AUTOMATION_TITLE_BONUS})",
        )

    company_priority = _company_priority(job.company, search)
    if company_priority == "high":
        add_score(
            HIGH_PRIORITY_COMPANY_BONUS,
            "company_score",
            f"high_priority_company (+{HIGH_PRIORITY_COMPANY_BONUS})",
        )
    elif company_priority == "medium":
        add_score(
            MEDIUM_PRIORITY_COMPANY_BONUS,
            "company_score",
            f"medium_priority_company (+{MEDIUM_PRIORITY_COMPANY_BONUS})",
        )

    posting_age_days = compute_posted_age_days(job.posted_at)
    recency_bonus, recency_reason = _recency_score(posting_age_days)
    if recency_bonus:
        add_score(
            recency_bonus,
            "recency_score",
            f"{recency_reason} (+{recency_bonus})",
        )

    has_qa_title_signal = has_review_title_signal(title_text)
    if contains_term(title_text, ENGINEERING_ONLY_TITLE_TERMS) and not has_qa_title_signal:
        add_score(
            NON_QA_ENGINEERING_PENALTY,
            "penalty_score",
            f"non_qa_engineering_role ({NON_QA_ENGINEERING_PENALTY})",
        )

    if not has_qa_title_signal:
        add_score(
            NO_QA_TITLE_SIGNAL_PENALTY,
            "penalty_score",
            f"no_qa_title_signal ({NO_QA_TITLE_SIGNAL_PENALTY})",
        )
        should_skip = True
        reasons.append("missing_review_title_signal")

    has_senior_title = contains_term(title_text, SENIOR_TITLE_TERMS)
    has_sdet_title = contains_term(title_text, SDET_TITLE_TERMS)

    if has_senior_title:
        add_score(SENIOR_PENALTY, "penalty_score", f"senior_role ({SENIOR_PENALTY})")
        should_skip = True

    if has_sdet_title:
        add_score(SDET_PENALTY, "penalty_score", f"sdet_role ({SDET_PENALTY})")
        should_skip = True

    strong_hits = _matched_terms(full_text, search["keywords_strong"])
    strong_score = min(len(strong_hits) * scoring["keyword_strong_weight"], STRONG_KEYWORD_CAP)
    if strong_score:
        add_score(
            strong_score,
            "keyword_score",
            f"strong_keywords (+{strong_score}): {', '.join(strong_hits)}",
        )

    medium_hits = _matched_terms(full_text, search["keywords_medium"])
    medium_score = min(len(medium_hits) * scoring["keyword_medium_weight"], MEDIUM_KEYWORD_CAP)
    if medium_score:
        add_score(
            medium_score,
            "keyword_score",
            f"medium_keywords (+{medium_score}): {', '.join(medium_hits)}",
        )

    negative_hits = _matched_terms(full_text, search["keywords_negative"])
    negative_score = max(
        len(negative_hits) * scoring["keyword_negative_weight"],
        -NEGATIVE_KEYWORD_CAP,
    )
    if negative_score:
        add_score(
            negative_score,
            "keyword_score",
            f"negative_signals ({negative_score}): {', '.join(negative_hits)}",
        )

    if contains_term(full_text, DESCRIPTION_SKIP_TERMS):
        should_skip = True
        reasons.append("description_skip_signal")

    if not is_target_location(job.location, search):
        should_skip = True
        reasons.append("outside_target_location")

    add_score(
        _location_score(location_text, search, scoring, reasons),
        "bonus_score",
    )

    manual_hits = _matched_terms(full_text, MANUAL_TERMS)
    if len(manual_hits) >= 2:
        bonus = scoring["manual_qa_bonus"]
        add_score(
            bonus,
            "bonus_score",
            f"manual_qa_bonus (+{bonus}): {', '.join(manual_hits[:4])}",
        )

    automation_hits = _matched_terms(full_text, AUTOMATION_TERMS)
    if len(automation_hits) >= 2:
        bonus = scoring["automation_qa_bonus"]
        add_score(
            bonus,
            "bonus_score",
            f"automation_qa_bonus (+{bonus}): {', '.join(automation_hits[:4])}",
        )

    mobile_hits = _matched_terms(full_text, MOBILE_TERMS)
    if len(mobile_hits) >= 2:
        bonus = scoring["mobile_devices_bonus"]
        add_score(
            bonus,
            "bonus_score",
            f"mobile_devices_bonus (+{bonus}): {', '.join(mobile_hits[:4])}",
        )

    xr_hits = _matched_terms(full_text, XR_TERMS)
    if xr_hits:
        bonus = scoring["xr_bonus"]
        add_score(
            bonus,
            "bonus_score",
            f"xr_bonus (+{bonus}): {', '.join(xr_hits[:3])}",
        )

    api_hits = _matched_terms(full_text, API_TERMS)
    if api_hits:
        bonus = scoring["api_bonus"]
        add_score(
            bonus,
            "bonus_score",
            f"api_bonus (+{bonus}): {', '.join(api_hits[:3])}",
        )

    manual_cluster = has_qa_title_signal and len(manual_hits) >= 2
    if manual_cluster:
        add_score(
            MANUAL_CLUSTER_BONUS,
            "cluster_score",
            f"cluster_manual_qa_core (+{MANUAL_CLUSTER_BONUS}): {', '.join(manual_hits[:4])}",
        )

    automation_cluster = has_qa_title_signal and len(automation_hits) >= 2
    if automation_cluster:
        add_score(
            AUTOMATION_CLUSTER_BONUS,
            "cluster_score",
            f"cluster_automation_qa_core (+{AUTOMATION_CLUSTER_BONUS}): {', '.join(automation_hits[:4])}",
        )

    qa_like_fit_lane = initial_fit_lane in QA_LIKE_FIT_LANES
    mobile_cluster = (has_qa_title_signal or qa_like_fit_lane) and len(mobile_hits) >= 2
    if mobile_cluster:
        add_score(
            MOBILE_CLUSTER_BONUS,
            "cluster_score",
            f"cluster_mobile_device_qa (+{MOBILE_CLUSTER_BONUS}): {', '.join(mobile_hits[:4])}",
        )

    xr_cluster = (has_qa_title_signal or initial_fit_lane != "weak_match") and len(xr_hits) >= 1
    if xr_cluster:
        add_score(
            XR_CLUSTER_BONUS,
            "cluster_score",
            f"cluster_xr_qa (+{XR_CLUSTER_BONUS}): {', '.join(xr_hits[:3])}",
        )

    api_cluster = (has_qa_title_signal or initial_fit_lane in AUTOMATION_FIT_LANES) and len(api_hits) >= 1
    if api_cluster:
        add_score(
            API_CLUSTER_BONUS,
            "cluster_score",
            f"cluster_api_qa (+{API_CLUSTER_BONUS}): {', '.join(api_hits[:3])}",
        )

    technical_positive_hits = _matched_terms(full_text, TECHNICAL_SIGNAL_TERMS)
    if (
        contains_term(title_text, ENGINEERING_STYLE_TITLE_TERMS)
        and not has_qa_title_signal
        and len(technical_positive_hits) >= 2
    ):
        add_score(
            ENGINEERING_WITHOUT_QA_CLUSTER_PENALTY,
            "penalty_score",
            f"cluster_engineering_without_qa ({ENGINEERING_WITHOUT_QA_CLUSTER_PENALTY})",
        )

    if len(automation_hits) >= 2 and (has_senior_title or has_sdet_title):
        add_score(
            SENIOR_AUTOMATION_CLUSTER_PENALTY,
            "penalty_score",
            f"cluster_senior_automation_mismatch ({SENIOR_AUTOMATION_CLUSTER_PENALTY})",
        )

    if contains_term(title_text, PRODUCT_ENGINEERING_TITLE_TERMS) and not has_qa_title_signal:
        add_score(
            PRODUCT_ENGINEERING_CLUSTER_PENALTY,
            "penalty_score",
            f"cluster_product_engineering_role ({PRODUCT_ENGINEERING_CLUSTER_PENALTY})",
        )

    fit_lane = _resolve_fit_lane(
        initial_fit_lane,
        manual_cluster,
        automation_cluster,
        mobile_cluster,
        xr_cluster,
        api_cluster,
        len(automation_hits),
    )

    if (
        fit_lane != "weak_match"
        and not has_qa_title_signal
        and contains_term(title_text, ENGINEERING_STYLE_TITLE_TERMS)
    ):
        add_score(
            TITLE_FIT_MISMATCH_PENALTY,
            "penalty_score",
            f"title_fit_mismatch ({TITLE_FIT_MISMATCH_PENALTY})",
        )

    playwright_bonus = scoring.get("playwright_bonus", 0)
    if playwright_bonus and _contains_single_term(full_text, "playwright"):
        add_score(
            playwright_bonus,
            "bonus_score",
            f"playwright_bonus (+{playwright_bonus})",
        )

    typescript_bonus = scoring.get("typescript_bonus", 0)
    if typescript_bonus and _contains_single_term(full_text, "typescript"):
        add_score(
            typescript_bonus,
            "bonus_score",
            f"typescript_bonus (+{typescript_bonus})",
        )

    job.score = score
    job.score_summary = _score_summary(score_buckets)
    job.score_reasons = reasons
    job.should_skip = should_skip
    job.fit_lane = fit_lane
    return job


def assign_resume_variant(job: JobRecord) -> str:
    text = job.combined_text()
    if not job.fit_lane:
        job.fit_lane = detect_fit_lane(job)

    if job.fit_lane == "mixed":
        if contains_term(text, AUTOMATION_TERMS):
            return "automation_qa"
        return "manual_qa"

    if contains_term(text, XR_TERMS):
        return "xr_qa"
    if contains_term(text, MOBILE_TERMS):
        return "mobile_devices_qa"
    if contains_term(text, AUTOMATION_TERMS):
        return "automation_qa"
    return "manual_qa"


def _best_title_match(
    title: str,
    high_priority_titles: list[str],
    medium_priority_titles: list[str],
) -> tuple[str, str] | None:
    candidates: list[tuple[int, str, str]] = []
    for phrase in high_priority_titles:
        if _contains_single_term(title, phrase):
            candidates.append((len(normalize_text(phrase)), "high", phrase))
    for phrase in medium_priority_titles:
        if _contains_single_term(title, phrase):
            candidates.append((len(normalize_text(phrase)), "medium", phrase))

    if not candidates:
        return None

    candidates.sort(reverse=True)
    _, match_type, phrase = candidates[0]
    return match_type, phrase


def _matched_terms(text: str, terms: list[str]) -> list[str]:
    normalized_text = normalize_text(text)
    matches: list[str] = []
    for term in terms:
        if _contains_single_term(normalized_text, term):
            matches.append(term)
    return matches


def _contains_single_term(text: str, term: str) -> bool:
    normalized_text = normalize_text(text)
    normalized_term = normalize_text(term)
    if not normalized_term:
        return False
    tokens = normalized_term.split()
    pattern = r"(?<![a-z0-9])" + r"\s+".join(re.escape(token) for token in tokens) + r"(?![a-z0-9])"
    return re.search(pattern, normalized_text) is not None


def _location_score(
    location_text: str,
    search: dict[str, Any],
    scoring: dict[str, Any],
    reasons: list[str],
) -> int:
    if not is_target_location(location_text, search):
        return 0

    location_score = scoring["bay_area_weight"]
    reasons.append(f"location_fit (+{location_score}): california")
    return location_score


def _resolve_fit_lane(
    initial_fit_lane: str,
    manual_cluster: bool,
    automation_cluster: bool,
    mobile_cluster: bool,
    xr_cluster: bool,
    api_cluster: bool,
    automation_hit_count: int,
) -> str:
    if manual_cluster and automation_cluster:
        return "mixed"
    if xr_cluster:
        return "xr"
    if mobile_cluster:
        return "mobile_devices"
    if automation_cluster:
        return "automation_qa"
    if manual_cluster:
        return "manual_qa"
    if api_cluster:
        if initial_fit_lane in AUTOMATION_FIT_LANES or automation_hit_count >= 2:
            return "automation_qa"
        if initial_fit_lane == "weak_match":
            return "manual_qa"
    return initial_fit_lane


def _score_summary(score_buckets: dict[str, int]) -> str:
    return "; ".join(
        [
            f"title={score_buckets['title_score']}",
            f"keywords={score_buckets['keyword_score']}",
            f"bonuses={score_buckets['bonus_score']}",
            f"clusters={score_buckets['cluster_score']}",
            f"recency={score_buckets['recency_score']}",
            f"company={score_buckets['company_score']}",
            f"penalties={score_buckets['penalty_score']}",
        ]
    )


def _company_priority(company: str, search: dict[str, Any]) -> str | None:
    company_key = _compact_text(company)
    if not company_key:
        return None

    for priority_company in search.get("company_priority_high", []):
        if _compact_text(priority_company) and _compact_text(priority_company) in company_key:
            return "high"

    for priority_company in search.get("company_priority_medium", []):
        if _compact_text(priority_company) and _compact_text(priority_company) in company_key:
            return "medium"

    return None


def _compact_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", normalize_text(text))


def _recency_score(posting_age_days: int | None) -> tuple[int, str | None]:
    if posting_age_days is None:
        return 0, None
    if posting_age_days <= 3:
        return RECENT_POSTING_0_3_DAYS_BONUS, "recent_posting_0_3_days"
    if posting_age_days <= 7:
        return RECENT_POSTING_4_7_DAYS_BONUS, "recent_posting_4_7_days"
    if posting_age_days <= 14:
        return RECENT_POSTING_8_14_DAYS_BONUS, "recent_posting_8_14_days"
    return 0, None


def _parse_datetime(value: str) -> datetime | None:
    iso_candidate = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(iso_candidate)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError:
        pass

    for date_format in (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%m/%d/%Y",
        "%m/%d/%y",
        "%Y-%m-%d %H:%M:%S",
    ):
        try:
            return datetime.strptime(value, date_format).replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    if value.isdigit():
        timestamp = int(value)
        if timestamp > 10_000_000_000:
            timestamp = timestamp / 1000
        try:
            return datetime.fromtimestamp(timestamp, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None

    return None
