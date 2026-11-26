# ActivityTracker - the "reader": turns a capture into an activity line
# AND a productivity category (Productive / Neutral / Low / Distraction / Idle),
# tuned for RECRUITERS (our portals, email, job boards = productive).
#
# MOCK (default) - no AI, reads the window TITLE only, nothing leaves the PC.
# AI (optional)  - sends the screenshot to Claude. OFF unless USE_AI=1 + key.

import base64
import json
import os
import re
import urllib.request

APPS = [
    "Google Chrome", "Microsoft Edge", "Mozilla Firefox", "Brave",
    "Outlook", "Microsoft Outlook", "Microsoft Teams", "Teams",
    "Word", "Excel", "PowerPoint", "Visual Studio Code", "Code",
    "Slack", "Zoom", "Notepad", "File Explorer", "WhatsApp",
]

VERBS = [
    (r"\binbox\b|\bmail\b|\bre:\b|\bfw:\b|outlook", "reading / replying to email"),
    (r"\bjob\b|\bposting\b|\brequisition\b|job post", "working on a job post"),
    (r"\bcandidate\b|\bsubmission\b|\bprofile\b|resume", "working on a candidate"),
    (r"\bmeeting\b|\bcall\b|\bzoom\b|\bteams\b|\bmeet\b", "in a meeting / call"),
    (r"\breport\b|\bdashboard\b|analytics", "looking at reports"),
    (r"linkedin|naukri|indeed|dice|monster|job board", "sourcing on a job board"),
    (r"\bsearch\b|\bresults\b|google", "searching"),
    (r"\bdoc\b|\bword\b|\bsheet\b|\bexcel\b|powerpoint", "writing a document"),
]

# category -> (label, color). Keys used across the app.
CATS = {
    "productive":  ("Productive",      "#1a7f4b"),
    "neutral":     ("Neutral",         "#3b6fd4"),
    "low":         ("Low productivity", "#c99a2e"),
    "distraction": ("Distraction",     "#b23b3b"),
    "idle":        ("Idle / AFK",      "#8a95ad"),
}

PRODUCTIVE = r"recruit|apply|candidate|submission|job post|requisition|outlook|inbox|\bmail\b|teams|zoom|\bmeet\b|word|excel|powerpoint|\bdocs?\b|sheet|linkedin|naukri|indeed|\bdice\b|monster|\bats\b|\bcrm\b"
DISTRACTION = r"youtube|facebook|instagram|twitter|x\.com|reddit|netflix|hotstar|prime video|amazon|flipkart|shopping|\bnews\b|whatsapp|cricket|game"
NEUTRAL = r"google|search|\bbing\b|\bwiki"


def categorize(app, site, activity, active):
    if not active:
        return "idle"
    text = (" ".join([app or "", site or "", activity or ""])).lower()
    if re.search(DISTRACTION, text):
        return "distraction"
    if re.search(PRODUCTIVE, text):
        return "productive"
    if re.search(NEUTRAL, text):
        return "neutral"
    return "neutral"


def _score(cat):
    return {"productive": 5, "neutral": 3, "low": 2, "distraction": 1, "idle": 1}.get(cat, 3)


def _mock(window_title, url, active):
    title = (window_title or "").strip()
    app, page = "", title
    parts = [p.strip() for p in re.split(r"\s[-–|]\s", title) if p.strip()]
    if parts:
        app = parts[-1]
        page = " - ".join(parts[:-1]) or parts[-1]
    site = ""
    if url:
        site = re.sub(r"^https?://", "", url).split("/")[0]
    if not site:
        site = page or app or "unknown"

    activity = "working in " + (page or app or "an app")
    low = title.lower()
    for pat, label in VERBS:
        if re.search(pat, low):
            activity = label
            break

    cat = categorize(app, site, activity, active)
    if not active:
        activity = "idle / away (AFK)"
    return {"app": app or "unknown", "site": site, "activity": activity,
            "category": cat, "score": _score(cat), "source": "mock"}


def _ai(image_path, window_title, url, active):
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    model = os.environ.get("AI_MODEL", "claude-sonnet-5-5")
    if not key:
        return None
    try:
        with open(image_path, "rb") as f:
            img_b64 = base64.standard_b64encode(f.read()).decode("ascii")
        prompt = (
            "Screenshot of a recruiter's work screen. Reply in STRICT JSON with "
            "keys app, site, activity: the app in focus, the website/document, and "
            "a short activity description. Window title: " + (window_title or "")
        )
        body = {"model": model, "max_tokens": 200, "messages": [{
            "role": "user", "content": [
                {"type": "image", "source": {"type": "base64",
                    "media_type": "image/jpeg", "data": img_b64}},
                {"type": "text", "text": prompt}]}]}
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=json.dumps(body).encode("utf-8"),
            headers={"content-type": "application/json", "x-api-key": key,
                     "anthropic-version": "2023-06-01"}, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            out = json.loads(resp.read().decode("utf-8"))
        text = out["content"][0]["text"]
        data = json.loads(text[text.find("{"):text.rfind("}") + 1])
        cat = categorize(data.get("app"), data.get("site"), data.get("activity"), active)
        if not active:
            data["activity"] = "idle / away (AFK)"
        data.update({"category": cat, "score": _score(cat), "source": "ai"})
        return data
    except Exception as e:
        print("   [AI step failed, using mock]:", e)
        return None


def analyze(window_title, url, active, image_path=None):
    if os.environ.get("USE_AI") == "1" and image_path:
        res = _ai(image_path, window_title, url, active)
        if res:
            return res
    return _mock(window_title, url, active)
