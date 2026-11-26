ELEVATE ACTIVITY - B2 PORTAL (screenshots + AI)
===============================================

A ScreenJournal-style portal, built for RECRUITERS and running only on your PC.
It takes a screenshot of the active window every ~20s, turns it into an activity
line + a productivity category, and shows it across several screens.

TEST ON YOUR OWN SCREEN ONLY.

THE SCREENS (left sidebar)
  Overview   - team at a glance: tiles + a card per recruiter
  Activity   - one person's day: stat tiles + colored timeline (the main screen)
  Ranking    - recruiters ranked by active time
  Review     - flagged segments (distraction / long idle) for a manager to check;
               "Mark reviewed" + Download CSV
  Reports    - table: tracked / active / productivity / focus / top site + CSV
  Timesheet  - first in, last seen, active hours per person + CSV
  People     - everyone tracked (click to open their Activity)
  Settings   - how tracking + categories work

  EXPORT: Reports, Timesheet, Review and the Activity timeline each have a
  "Download CSV" button (opens in Excel).

CATEGORIES (colors)
  Productive (green)  - our portals, email, job boards, meetings, docs
  Neutral (blue)      - search, general browsing
  Low (amber)         - low-value activity
  Distraction (red)   - YouTube, social, news, shopping
  Idle / AFK (grey)   - no mouse/keyboard


QUICK DEMO (to show the team right now)
---------------------------------------
1. Double-click  START_B2_SERVER.bat    (leave the window open)
2. Double-click  SEED_DEMO.bat          (loads 5 sample recruiters) - already loaded once
3. Open  http://localhost:8001          and click around the sidebar
   The portal is full of realistic sample data for today + yesterday.


REAL CAPTURE (your own screen)
------------------------------
1. START_B2_SERVER.bat                  (leave open)
2. START_B2_CAPTURE.bat                 (leave open - takes screenshots of YOUR screen)
   First run makes capture_config.json - open it to set your name.
3. Open http://localhost:8001 -> Activity, pick your name.
   Work normally; rows appear. Sit idle -> rows show "Idle / AFK".


TURN ON THE REAL AI READER (optional, needs approval)
-----------------------------------------------------
Only with your own screen + manager/HR approval and an Anthropic API key.
Run the server from a command window instead of the .bat:
    set ANTHROPIC_API_KEY=your_key_here
    set USE_AI=1
    py server_b2.py
Then each screenshot is read by Claude (writes the activity). Small cost per shot.


FILES
-----
  START_B2_SERVER.bat   start the backend + portal
  SEED_DEMO.bat         load sample data for a demo
  START_B2_CAPTURE.bat  start capturing YOUR screen
  server_b2.py          backend + all portal screens
  dashboard_b2.html     the portal UI (the screens)
  analyzer.py           reader: activity + category (mock, or AI)
  capture_agent.py      takes screenshots on your PC
  seed_demo.py          makes the sample data
  captures/ , b2.db     created automatically (local only)

Local only. Not pushed, not deployed. No live data touched.
