# ActivityTracker - load DEMO data so the portal looks full for a presentation.
# Creates a believable work day for several recruiters. Local only.
# Run:  py seed_demo.py       (seeds today + yesterday, replaces demo rows)

import os
import random
from datetime import datetime, timedelta

from psycopg2.extras import execute_values
import db

HERE = os.path.dirname(os.path.abspath(__file__))

# activity templates: key -> (window_title, app, site, activity, category, active)
T = {
    "job":    ("Job Posts - Recruit Portal - Google Chrome", "Google Chrome", "recruit.example.com", "working on a job post", "productive", 1),
    "cand":   ("Candidate Profile - Recruit Portal - Google Chrome", "Google Chrome", "recruit.example.com", "working on a candidate", "productive", 1),
    "apply":  ("Applications - Apply Portal - Google Chrome", "Google Chrome", "apply.example.com", "reviewing applications", "productive", 1),
    "email":  ("Inbox - Outlook", "Outlook", "outlook.office.com", "reading / replying to email", "productive", 1),
    "board":  ("LinkedIn Recruiter - Google Chrome", "Google Chrome", "linkedin.com", "sourcing on a job board", "productive", 1),
    "meet":   ("Daily Standup - Microsoft Teams", "Microsoft Teams", "teams", "in a meeting / call", "productive", 1),
    "doc":    ("Submission notes - Word", "Word", "word", "writing a document", "productive", 1),
    "search": ("recruiter boolean search - Google Chrome", "Google Chrome", "google.com", "searching", "neutral", 1),
    "news":   ("Times of India - Google Chrome", "Google Chrome", "news", "reading news", "neutral", 1),
    "yt":     ("YouTube - Google Chrome", "Google Chrome", "youtube.com", "watching YouTube", "distraction", 1),
    "social": ("Instagram - Google Chrome", "Google Chrome", "instagram.com", "social media", "distraction", 1),
    "idle":   ("", "", "", "idle / away (AFK)", "idle", 0),
}
SCORE = {"productive": 5, "neutral": 3, "low": 2, "distraction": 1, "idle": 1}

# per-recruiter weighting of how they spend the day
PROFILES = {
    "Vamsi":    ["job","job","cand","email","board","meet","doc","search","idle"],
    "Priya":    ["cand","email","email","board","meet","meet","job","search","news","idle"],
    "Arjun":    ["board","search","email","job","yt","social","news","idle","idle","cand"],
    "Pavithra": ["apply","cand","job","email","doc","search","board","meet","idle"],
    "Kavya":    ["email","board","cand","job","search","news","meet","idle","yt"],
}


def build_minutes(profile_keys, day, rng):
    """Return list of per-minute rows for one person/day (09:30 -> ~17:30)."""
    start = datetime.strptime(day, "%Y-%m-%d") + timedelta(hours=9, minutes=rng.randint(0, 40))
    end = datetime.strptime(day, "%Y-%m-%d") + timedelta(hours=17, minutes=rng.randint(0, 50))
    rows = []
    t = start
    # force a lunch idle block near 13:00
    lunch_at = datetime.strptime(day, "%Y-%m-%d") + timedelta(hours=13, minutes=rng.randint(0, 30))
    lunch_done = False
    while t < end:
        if not lunch_done and t >= lunch_at:
            block_key, block_len = "idle", rng.randint(25, 45)
            lunch_done = True
        else:
            block_key = rng.choice(profile_keys)
            block_len = rng.randint(6, 28)
        for _ in range(block_len):
            if t >= end:
                break
            rows.append((block_key, t.strftime("%Y-%m-%d %H:%M:%S")))
            t += timedelta(minutes=1)
    return rows


def main():
    db.init_db()
    conn = db.get_db()

    today = datetime.now().strftime("%Y-%m-%d")
    yest = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    days = [yest, today]
    names = list(PROFILES.keys())

    # clear previous demo rows for these people/days (leaves any real agent data alone)
    conn.execute(
        "DELETE FROM insights WHERE capture_id IN "
        "(SELECT id FROM captures WHERE day = ANY(?) AND recruiter = ANY(?))",
        (days, names))
    conn.execute(
        "DELETE FROM captures WHERE day = ANY(?) AND recruiter = ANY(?)",
        (days, names))

    # build all rows in memory, then bulk-insert (fast over the network)
    cap_rows = []   # (recruiter, team, ts, day, window_title, url, active, image_file)
    ins_rows = []   # (app, site, activity, score, source, category) - aligned with cap_rows
    for name, keys in PROFILES.items():
        for day in days:
            rng = random.Random(hash((name, day)) & 0xffffffff)
            for key, ts in build_minutes(keys, day, rng):
                title, app, site, activity, cat, active = T[key]
                cap_rows.append((name, "Demo", ts, day, title, "", active, ""))
                ins_rows.append((app, site, activity, SCORE[cat], "demo", cat))

    cur = conn.raw_cursor()
    ids = [r[0] for r in execute_values(
        cur,
        "INSERT INTO captures(recruiter,team,ts,day,window_title,url,active,image_file)"
        " VALUES %s RETURNING id",
        cap_rows, fetch=True)]
    ins_full = [(cid,) + ins for cid, ins in zip(ids, ins_rows)]
    execute_values(
        cur,
        "INSERT INTO insights(capture_id,app,site,activity,score,source,category) VALUES %s",
        ins_full)
    conn.commit(); conn.close()
    print("Seeded %d demo captures for %d people over %s and %s." % (len(cap_rows), len(names), yest, today))
    print("Open http://localhost:8001 to see the portal.")


if __name__ == "__main__":
    main()
