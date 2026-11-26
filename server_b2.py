# ActivityTracker - backend (screenshots + AI + full portal).
# Runs on port 8001. Local only. Images saved in ./captures. Nothing goes to the
# internet unless YOU turn on the AI step (USE_AI=1 + a key).

import base64
import json
import os
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import analyzer
from db import get_db, init_db

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "b2.db")
CAP_DIR = os.path.join(HERE, "captures")
DASHBOARD = os.path.join(HERE, "dashboard_b2.html")
MYACT = os.path.join(HERE, "myactivity.html")
# Locally: 127.0.0.1:8001. On a cloud host (Render sets $PORT): bind 0.0.0.0:$PORT.
PORT = int(os.environ.get("PORT", 8001))
HOST = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"

MAX_GAP = 240      # if two captures are >4 min apart, count only this much time
LAST_DUR = 30      # the final capture of a block counts as this many seconds


def _parse(ts):
    return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        print("  ", self.command, self.path.split("?")[0])

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self._cors(); self.send_header("Content-Length", str(len(b))); self.end_headers()
        self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()

    def do_GET(self):
        p = urlparse(self.path)
        q = parse_qs(p.query)
        if p.path in ("/", "/index.html"):
            return self._file(DASHBOARD, "text/html; charset=utf-8")
        if p.path in ("/me", "/myactivity", "/me.html"):
            return self._file(MYACT, "text/html; charset=utf-8")
        if p.path == "/api/health":
            return self._json({"ok": True, "ai": os.environ.get("USE_AI") == "1",
                               "cats": analyzer.CATS})
        if p.path == "/api/people":
            return self._people()
        if p.path == "/api/day_stats":
            return self._day_stats(q)
        if p.path == "/api/timeline":
            return self._timeline(q)
        if p.path == "/api/review":
            return self._review(q)
        if p.path.startswith("/captures/"):
            fp = os.path.join(CAP_DIR, os.path.basename(p.path))
            if os.path.isfile(fp):
                return self._file(fp, "image/jpeg")
        self._json({"error": "not found"}, 404)

    def do_POST(self):
        if urlparse(self.path).path != "/api/capture":
            return self._json({"error": "not found"}, 404)
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception as e:
            return self._json({"error": "bad json: %s" % e}, 400)

        recruiter = (data.get("recruiter") or "Me").strip()
        team = (data.get("team") or "default").strip()
        title = (data.get("window_title") or "").strip()
        url = (data.get("url") or "").strip()
        active = 1 if data.get("active", True) else 0
        now = datetime.now()

        image_file = ""
        if data.get("image_b64"):
            image_file = now.strftime("%Y%m%d_%H%M%S_") + str(abs(hash(title)) % 9999) + ".jpg"
            try:
                with open(os.path.join(CAP_DIR, image_file), "wb") as f:
                    f.write(base64.b64decode(data["image_b64"]))
            except Exception as e:
                print("   image save failed:", e); image_file = ""

        img_path = os.path.join(CAP_DIR, image_file) if image_file else None
        ins = analyzer.analyze(title, url, bool(active), img_path)
        self._insert(recruiter, team, now.strftime("%Y-%m-%d %H:%M:%S"),
                     now.strftime("%Y-%m-%d"), title, url, active, image_file, ins)
        self._json({"ok": True, "insight": ins})

    def _insert(self, recruiter, team, ts, day, title, url, active, image_file, ins):
        conn = get_db()
        cur = conn.execute(
            "INSERT INTO captures (recruiter,team,ts,day,window_title,url,active,image_file)"
            " VALUES (?,?,?,?,?,?,?,?) RETURNING id",
            (recruiter, team, ts, day, title, url, active, image_file))
        cid = cur.fetchone()["id"]
        conn.execute(
            "INSERT INTO insights (capture_id,app,site,activity,score,source,category)"
            " VALUES (?,?,?,?,?,?,?)",
            (cid, ins.get("app"), ins.get("site"), ins.get("activity"),
             ins.get("score"), ins.get("source"), ins.get("category")))
        conn.commit(); conn.close()

    # ---- read endpoints -------------------------------------------------
    def _people(self):
        conn = get_db()
        ppl = [r["recruiter"] for r in conn.execute(
            "SELECT DISTINCT recruiter FROM captures ORDER BY recruiter")]
        conn.close()
        self._json({"people": ppl})

    def _rows_for(self, day, recruiter=None):
        conn = get_db()
        sql = ("SELECT c.recruiter,c.ts,c.active,c.image_file,c.window_title,"
               "i.app,i.site,i.activity,i.score,i.source,i.category "
               "FROM captures c JOIN insights i ON i.capture_id=c.id WHERE c.day=?")
        args = [day]
        if recruiter:
            sql += " AND c.recruiter=?"; args.append(recruiter)
        sql += " ORDER BY c.recruiter,c.ts"
        rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
        days = [r["day"] for r in conn.execute(
            "SELECT DISTINCT day FROM captures ORDER BY day DESC")]
        conn.close()
        return rows, days

    def _stats_one(self, caps):
        """caps = time-sorted list for one person on one day."""
        tracked = active = 0
        by_cat = {}; by_app = {}; by_site = {}
        switches = 0; prev_app = None
        for i, c in enumerate(caps):
            if i + 1 < len(caps):
                dur = (_parse(caps[i + 1]["ts"]) - _parse(c["ts"])).total_seconds()
                dur = min(max(dur, 0), MAX_GAP)
            else:
                dur = LAST_DUR
            tracked += dur
            cat = c.get("category") or "neutral"
            by_cat[cat] = by_cat.get(cat, 0) + dur
            if c["active"]:
                active += dur
                app = c.get("app") or "?"
                by_app[app] = by_app.get(app, 0) + dur
                site = c.get("site") or "?"
                by_site[site] = by_site.get(site, 0) + dur
                if app != prev_app:
                    switches += 1; prev_app = app
        weights = {"productive": 1.0, "neutral": 0.6, "low": 0.3, "distraction": 0.0, "idle": 0.0}
        wsum = sum(weights.get(k, 0.5) * v for k, v in by_cat.items())
        prod = round(100 * wsum / tracked) if tracked else 0
        top_app = max(by_app, key=by_app.get) if by_app else "-"
        top_site = max(by_site, key=by_site.get) if by_site else "-"
        focus = round(100 * by_site.get(top_site, 0) / active) if active else 0
        return {
            "tracked_sec": int(tracked), "active_sec": int(active),
            "idle_sec": int(by_cat.get("idle", 0)),
            "productivity": prod, "focus": focus, "switches": switches,
            "top_app": top_app, "top_site": top_site,
            "by_cat": {k: int(v) for k, v in by_cat.items()},
            "first": caps[0]["ts"][11:16] if caps else "-",
            "last": caps[-1]["ts"][11:16] if caps else "-",
        }

    def _day_stats(self, q):
        day = (q.get("day", [None])[0]) or datetime.now().strftime("%Y-%m-%d")
        rows, days = self._rows_for(day)
        people = {}
        for r in rows:
            people.setdefault(r["recruiter"], []).append(r)
        stats = []
        for name, caps in people.items():
            s = self._stats_one(caps); s["recruiter"] = name; stats.append(s)
        stats.sort(key=lambda s: s["active_sec"], reverse=True)
        self._json({"day": day, "days": days, "stats": stats})

    def _make_blocks(self, rows):
        """merge consecutive captures with the same app+activity into blocks."""
        blocks = []
        for r in rows:
            b = blocks[-1] if blocks else None
            if (b and b["recruiter"] == r["recruiter"] and b["app"] == r["app"]
                    and b["activity"] == r["activity"] and b["active"] == r["active"]):
                b["end"] = r["ts"]; b["count"] += 1
                if not b.get("image_file") and r["image_file"]:
                    b["image_file"] = r["image_file"]
            else:
                blocks.append({
                    "recruiter": r["recruiter"], "start": r["ts"], "end": r["ts"],
                    "count": 1, "app": r["app"], "site": r["site"],
                    "activity": r["activity"], "active": r["active"],
                    "category": r["category"], "score": r["score"],
                    "source": r["source"], "image_file": r["image_file"],
                })
        for b in blocks:
            dur = (_parse(b["end"]) - _parse(b["start"])).total_seconds() + LAST_DUR
            b["dur_sec"] = int(dur)
        return blocks

    def _timeline(self, q):
        day = (q.get("day", [None])[0]) or datetime.now().strftime("%Y-%m-%d")
        rec = q.get("recruiter", [None])[0]
        rows, days = self._rows_for(day, rec)
        blocks = self._make_blocks(rows)
        blocks.reverse()
        stats = self._stats_one(rows) if rows else None
        people = sorted({r["recruiter"] for r in self._rows_for(day)[0]})
        self._json({"day": day, "days": days, "recruiter": rec,
                    "people": people, "blocks": blocks, "stats": stats})

    def _review(self, q):
        """Flagged segments a manager should look at: distraction, long idle, low."""
        day = (q.get("day", [None])[0]) or datetime.now().strftime("%Y-%m-%d")
        rows, days = self._rows_for(day)
        people = {}
        for r in rows:
            people.setdefault(r["recruiter"], []).append(r)
        flags = []
        dist_total = idle_total = 0
        for name, caps in people.items():
            for b in self._make_blocks(caps):
                cat = b["category"]
                if cat == "distraction":
                    dist_total += b["dur_sec"]
                if cat == "idle":
                    idle_total += b["dur_sec"]
                sev = 0
                if cat == "distraction":
                    sev = 3
                elif cat == "low":
                    sev = 2
                elif cat == "idle" and b["dur_sec"] >= 900:   # idle 15m+
                    sev = 1
                if sev:
                    b["severity"] = sev
                    flags.append(b)
        flags.sort(key=lambda b: (b["severity"], b["dur_sec"]), reverse=True)
        self._json({"day": day, "days": days, "flags": flags,
                    "dist_total": int(dist_total), "idle_total": int(idle_total),
                    "people_count": len(people)})

    def _file(self, path, ctype):
        try:
            with open(path, "rb") as f:
                b = f.read()
        except FileNotFoundError:
            b = b"not found"; ctype = "text/plain"
        self.send_response(200); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers()
        self.wfile.write(b)


def main():
    os.makedirs(CAP_DIR, exist_ok=True)
    init_db()
    ai = os.environ.get("USE_AI") == "1"
    print("=" * 60)
    print("  ActivityTracker - portal backend")
    print("  Portal:  http://%s:%d" % (HOST, PORT))
    print("  AI step: %s" % ("ON" if ai else "OFF (mock, nothing leaves this PC)"))
    print("  Keep this window open. Ctrl+C to stop.")
    print("=" * 60)
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()


if __name__ == "__main__":
    main()
