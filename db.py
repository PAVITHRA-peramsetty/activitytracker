# ActivityTracker - database layer (online Postgres via Supabase).
# Reads the connection string from the DATABASE_URL environment variable,
# or from a local .env file (which is NEVER committed to git).

import os
import psycopg2
import psycopg2.extras


def _load_env():
    """Load KEY=VALUE lines from a local .env file (does not override real env vars)."""
    here = os.path.dirname(os.path.abspath(__file__))
    envp = os.path.join(here, ".env")
    if os.path.exists(envp):
        with open(envp, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_env()
DATABASE_URL = os.environ.get("DATABASE_URL")


class Conn:
    """Thin wrapper so the rest of the app can keep using get_db().execute('... ? ...', args)."""

    def __init__(self):
        if not DATABASE_URL:
            raise RuntimeError(
                "DATABASE_URL is not set. Put your Supabase connection string in a .env file "
                "or set the DATABASE_URL environment variable.")
        self.c = psycopg2.connect(DATABASE_URL)

    def execute(self, sql, args=()):
        cur = self.c.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql.replace("?", "%s"), tuple(args))
        return cur

    def raw_cursor(self):
        return self.c.cursor()

    def commit(self):
        self.c.commit()

    def close(self):
        self.c.close()


def get_db():
    return Conn()


def init_db():
    conn = get_db()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS captures (
            id SERIAL PRIMARY KEY,
            recruiter TEXT, team TEXT, ts TEXT, day TEXT,
            window_title TEXT, url TEXT, active INTEGER, image_file TEXT
        )""")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS insights (
            id SERIAL PRIMARY KEY,
            capture_id INTEGER, app TEXT, site TEXT,
            activity TEXT, score INTEGER, source TEXT, category TEXT
        )""")
    conn.commit()
    conn.close()
