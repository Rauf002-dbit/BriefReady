import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

ALLOWED_STATUSES = {"Confirmed", "Unclear", "Missing"}

VAGUE_TERMS_CATALOG = {
    "modern": "No visual style, references, or design system specified.",
    "simple": "Unclear which features or pages are in or out of scope.",
    "clean": "Subjective aesthetic preference without examples.",
    "nice": "Subjective quality term with no concrete criteria.",
    "professional": "Subjective tone; needs brand guidelines or examples.",
    "user-friendly": "No specific UX or accessibility requirements stated.",
    "quickly": "No concrete deadline or target launch date given.",
    "asap": "Urgent, but no specific date or milestone is defined.",
    "as soon as possible": "Urgent, but no specific date or milestone is defined.",
    "soon": "No concrete deadline or target launch date given.",
    "fast": "Ambiguous: could mean delivery speed or site performance.",
    "etc": "Open-ended list; exact deliverables are not settled.",
    "and more": "Open-ended scope; exact deliverables are not settled.",
    "responsive": "Needs confirmation on target devices/breakpoints.",
}

DELIVERABLE_PATTERNS = [
    (r"\b(e-?commerce\s+(?:website|site|store|platform)|online\s+store)\b", "E-commerce website", "Deliverable"),
    (r"\b(landing\s+page)\b", "Landing page", "Deliverable"),
    (r"\b(mobile\s+app|ios\s+app|android\s+app)\b", "Mobile application", "Deliverable"),
    (r"\b(web\s*app|web\s+application|dashboard|portal)\b", "Web application / dashboard", "Deliverable"),
    (r"\b(website|web\s+site|site)\b", "Website", "Deliverable"),
    (r"\b(blog|cms|content\s+management)\b", "Blog / CMS", "Feature"),
    (r"\b(payment\s+(?:functionality|integration|gateway|processing)|stripe|paypal|checkout)\b", "Payment functionality", "Feature"),
    (r"\b(contact\s+(?:page|form)|lead\s+form)\b", "Contact page / form", "Feature"),
    (r"\b(login|sign\s*up|auth(?:entication)?|user\s+accounts?)\b", "User authentication / accounts", "Feature"),
    (r"\b(booking|appointment|scheduling|calendar)\b", "Booking / scheduling system", "Feature"),
    (r"\b(search|filtering|filter)\b", "Search / filtering", "Feature"),
    (r"\b(admin\s+panel|admin\s+dashboard)\b", "Admin panel", "Feature"),
    (r"\b(seo|analytics)\b", "SEO / analytics setup", "Feature"),
]


def _find_exact_substring(text: str, candidate: str | None) -> str | None:
    """Return the exact substring from text matching candidate (case-insensitive), or None."""
    if not candidate or not isinstance(candidate, str):
        return None
    idx = text.lower().find(candidate.lower().strip())
    if idx == -1:
        return None
    return text[idx : idx + len(candidate.strip())]


def _build_completeness(brief: dict[str, Any], findings: list[dict[str, Any]]) -> dict[str, Any]:
    confirmed_count = sum(1 for f in findings if f.get("status") == "Confirmed")
    unclear_count = sum(1 for f in findings if f.get("status") == "Unclear")
    missing_count = sum(1 for f in findings if f.get("status") == "Missing")

    sections = [
        {
            "name": "Project Overview",
            "status": "Confirmed" if brief.get("project_overview") and "To be confirmed" not in brief["project_overview"] else "Open",
        },
        {
            "name": "Deliverables & Features",
            "status": "Confirmed" if brief.get("confirmed_deliverables") or brief.get("confirmed_features") else "Open",
        },
        {
            "name": "Timeline & Constraints",
            "status": "Confirmed" if brief.get("constraints_and_timeline") and "To be confirmed" not in brief["constraints_and_timeline"] else "Open",
        },
        {
            "name": "Content & Ownership",
            "status": "Confirmed" if brief.get("content_and_responsibilities") and "To be confirmed" not in brief["content_and_responsibilities"] else "Open",
        },
    ]
    confirmed_sections = sum(1 for s in sections if s["status"] == "Confirmed")
    score_percent = round((confirmed_sections / len(sections)) * 100) if sections else 0

    return {
        "confirmed_count": confirmed_count,
        "unclear_count": unclear_count,
        "missing_count": missing_count,
        "total_sections": len(sections),
        "confirmed_sections": confirmed_sections,
        "score_percent": score_percent,
        "sections": sections,
    }


def heuristic_analyze(text: str) -> dict[str, Any]:
    """Deterministic rule-based analyzer that never invents client facts."""
    findings: list[dict[str, Any]] = []
    vague_terms: list[dict[str, str]] = []
    seen_items: set[str] = set()
    fid = 1

    # 1. Extract explicit deliverables & features
    for pattern, label, category in DELIVERABLE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match and label not in seen_items:
            # Avoid adding generic "Website" if "E-commerce website" was already matched
            if label == "Website" and "E-commerce website" in seen_items:
                continue
            seen_items.add(label)
            findings.append({
                "id": f"f-{fid}",
                "category": category,
                "item": label,
                "status": "Confirmed",
                "evidence": match.group(0),
                "reason": f'Explicitly requested as "{match.group(0)}".',
            })
            fid += 1

    # 2. Detect vague terms
    lower_text = text.lower()
    for term, why in VAGUE_TERMS_CATALOG.items():
        match = re.search(rf"\b{re.escape(term)}\b", lower_text)
        if match:
            exact = text[match.start() : match.end()]
            vague_terms.append({
                "term": exact,
                "why_unclear": why,
            })
            findings.append({
                "id": f"f-{fid}",
                "category": "Timeline" if term in {"quickly", "asap", "as soon as possible", "soon"} else "Constraint",
                "item": f'"{exact}" requirement',
                "status": "Unclear",
                "evidence": exact,
                "reason": why,
            })
            fid += 1

    # 3. Check for explicit deadline / date
    date_match = re.search(
        r"\b(\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}|\d+\s+(?:days?|weeks?|months?))\b",
        text,
        re.IGNORECASE,
    )
    has_timeline = date_match is not None
    if has_timeline:
        findings.append({
            "id": f"f-{fid}",
            "category": "Timeline",
            "item": "Target timeline / deadline",
            "status": "Confirmed",
            "evidence": date_match.group(0),
            "reason": f'Timeline stated as "{date_match.group(0)}".',
        })
        fid += 1
    elif not any(f["category"] == "Timeline" for f in findings):
        findings.append({
            "id": f"f-{fid}",
            "category": "Timeline",
            "item": "Target deadline / launch date",
            "status": "Missing",
            "evidence": None,
            "reason": "No launch date or timeframe is stated in the request.",
        })
        fid += 1

    # 4. Check for page count
    pages_match = re.search(r"\b(\d+)\s+pages?\b", text, re.IGNORECASE)
    if pages_match:
        findings.append({
            "id": f"f-{fid}",
            "category": "Deliverable",
            "item": f"Page count ({pages_match.group(0)})",
            "status": "Confirmed",
            "evidence": pages_match.group(0),
            "reason": f'Page count specified as "{pages_match.group(0)}".',
        })
        fid += 1
    else:
        findings.append({
            "id": f"f-{fid}",
            "category": "Deliverable",
            "item": "Number of pages / screens",
            "status": "Missing",
            "evidence": None,
            "reason": "No page count or screen list is specified.",
        })
        fid += 1

    # 5. Check for content ownership
    content_match = re.search(
        r"\b(we will provide|i will provide|client provides|you will write|copywriting|provide\s+(?:text|images|content|assets))\b",
        text,
        re.IGNORECASE,
    )
    if content_match:
        findings.append({
            "id": f"f-{fid}",
            "category": "Responsibility",
            "item": "Content & assets responsibility",
            "status": "Confirmed",
            "evidence": content_match.group(0),
            "reason": f'Content responsibility mentioned: "{content_match.group(0)}".',
        })
        fid += 1
    else:
        findings.append({
            "id": f"f-{fid}",
            "category": "Responsibility",
            "item": "Content & assets responsibility",
            "status": "Missing",
            "evidence": None,
            "reason": "Nobody is named to provide text, images, or brand assets.",
        })
        fid += 1

    # 6. Check for budget
    budget_match = re.search(r"(\$\s?\d[\d,]*|\b\d[\d,]*\s*(?:usd|eur|gbp|inr|rs)\b|\bbudget\b)", text, re.IGNORECASE)
    if not budget_match:
        findings.append({
            "id": f"f-{fid}",
            "category": "Constraint",
            "item": "Budget / cost range",
            "status": "Missing",
            "evidence": None,
            "reason": "No budget or pricing expectation is mentioned.",
        })
        fid += 1

    # Build Brief
    confirmed_deliverables = [f["item"] for f in findings if f["status"] == "Confirmed" and f["category"] == "Deliverable"]
    confirmed_features = [f["item"] for f in findings if f["status"] == "Confirmed" and f["category"] == "Feature"]
    open_decisions = [f"{f['item']} ({f['status']})" for f in findings if f["status"] in {"Unclear", "Missing"}]

    brief = {
        "project_overview": ", ".join(confirmed_deliverables) if confirmed_deliverables else "To be confirmed — no explicit project type stated.",
        "confirmed_deliverables": confirmed_deliverables,
        "confirmed_features": confirmed_features,
        "constraints_and_timeline": date_match.group(0) if date_match else "To be confirmed — no concrete deadline stated.",
        "content_and_responsibilities": content_match.group(0) if content_match else "To be confirmed — content and asset ownership not assigned.",
        "open_decisions": open_decisions,
    }

    # Build Checklist
    checklist = []
    cid = 1
    for item in confirmed_deliverables + confirmed_features:
        checklist.append({"id": f"c-{cid}", "text": item, "status": "Confirmed", "checked": False})
        cid += 1
    for f in findings:
        if f["status"] in {"Unclear", "Missing"}:
            checklist.append({"id": f"c-{cid}", "text": f"{f['item']} — To be confirmed", "status": "To be confirmed", "checked": False})
            cid += 1

    # Build Prioritised Questions (Scope, Cost & Budget, Timing & Deadline first)
    questions: list[dict[str, str]] = []
    qid = 1
    if not pages_match:
        questions.append({
            "id": f"q-{qid}",
            "priority": "High",
            "category": "Scope",
            "question": "Which specific pages or screens do you need included in this project?",
        })
        qid += 1
    if not budget_match:
        questions.append({
            "id": f"q-{qid}",
            "priority": "High",
            "category": "Cost & Budget",
            "question": "What is your target budget range for this project?",
        })
        qid += 1
    if not has_timeline:
        questions.append({
            "id": f"q-{qid}",
            "priority": "High",
            "category": "Timing & Deadline",
            "question": "What is your target date for the first draft and final launch?",
        })
        qid += 1
    if not content_match:
        questions.append({
            "id": f"q-{qid}",
            "priority": "Medium",
            "category": "Content & Ownership",
            "question": "Who will provide the text, images, logo, and product/service details?",
        })
        qid += 1
    if any(v["term"].lower() in {"modern", "simple", "clean", "nice", "professional"} for v in vague_terms):
        questions.append({
            "id": f"q-{qid}",
            "priority": "Medium",
            "category": "Design & Details",
            "question": "Do you have 2–3 example websites or a style guide that show the look you want?",
        })
        qid += 1

    completeness = _build_completeness(brief, findings)

    return {
        "analysis_mode": "heuristic",
        "original": text,
        "findings": findings,
        "vague_terms": vague_terms,
        "brief": brief,
        "checklist": checklist,
        "questions": questions,
        "completeness": completeness,
    }


def _call_gemini(text: str, api_key: str) -> dict[str, Any]:
    """Call Gemini REST API for structured brief analysis."""
    prompt = f"""You are BriefReady, an assistant that turns an informal client project request into a structured, evidence-linked project brief.
STRICT RULES:
1. NEVER invent or assume details the client did not state.
2. Every Confirmed or Unclear finding MUST include an "evidence" field containing an EXACT verbatim substring from the original request.
3. Missing findings MUST have "evidence": null.
4. Allowed status values: "Confirmed", "Unclear", "Missing".
5. Prioritise questions by importance: Scope, Cost & Budget, Timing & Deadline first, then Content & Ownership, Design & Details.

Return ONLY valid JSON matching this schema:
{{
  "findings": [
    {{"id": "f-1", "category": "Deliverable|Feature|Constraint|Timeline|Responsibility|Other", "item": "string", "status": "Confirmed|Unclear|Missing", "evidence": "exact quote or null", "reason": "string"}}
  ],
  "vague_terms": [
    {{"term": "exact quote", "why_unclear": "string"}}
  ],
  "brief": {{
    "project_overview": "string (or To be confirmed)",
    "confirmed_deliverables": ["string"],
    "confirmed_features": ["string"],
    "constraints_and_timeline": "string (or To be confirmed)",
    "content_and_responsibilities": "string (or To be confirmed)",
    "open_decisions": ["string"]
  }},
  "checklist": [
    {{"id": "c-1", "text": "string", "status": "Confirmed|To be confirmed", "checked": false}}
  ],
  "questions": [
    {{"id": "q-1", "priority": "High|Medium|Low", "category": "Scope|Cost & Budget|Timing & Deadline|Content & Ownership|Design & Details", "question": "string"}}
  ]
}}

Client Request:
\"\"\"{text}\"\"\""""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
    parsed = json.loads(raw_text)

    # Post-LLM validation: enforce allowed statuses & verify evidence quotes exist in original text
    validated_findings = []
    for i, f in enumerate(parsed.get("findings", []), start=1):
        status = f.get("status")
        if status not in ALLOWED_STATUSES:
            status = "Unclear"
        evidence = _find_exact_substring(text, f.get("evidence")) if status != "Missing" else None
        if status == "Confirmed" and not evidence:
            status = "Unclear"
        validated_findings.append({
            "id": f.get("id", f"f-{i}"),
            "category": f.get("category", "Other"),
            "item": f.get("item", "Unspecified item"),
            "status": status,
            "evidence": evidence,
            "reason": f.get("reason", ""),
        })

    brief = parsed.get("brief", {})
    completeness = _build_completeness(brief, validated_findings)

    return {
        "analysis_mode": "ai",
        "original": text,
        "findings": validated_findings,
        "vague_terms": parsed.get("vague_terms", []),
        "brief": brief,
        "checklist": parsed.get("checklist", []),
        "questions": parsed.get("questions", []),
        "completeness": completeness,
    }


def analyze_request(text: str) -> dict[str, Any]:
    """Analyze a client project request using AI if configured, else deterministic fallback."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            return _call_gemini(text, api_key)
        except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError):
            pass
    return heuristic_analyze(text)
