import os
import psycopg
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
dsn = os.environ["POSTGRES_DSN"]

schema_sql = """
CREATE TABLE IF NOT EXISTS messages (
  id BIGSERIAL PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  session_id TEXT NOT NULL,
  role TEXT NOT NULL,
  content TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_session_id
ON messages(session_id);
"""

with psycopg.connect(dsn) as conn:
    with conn.cursor() as cur:
        cur.execute(schema_sql)
    conn.commit()

print("OK: Postgres schema ready")
