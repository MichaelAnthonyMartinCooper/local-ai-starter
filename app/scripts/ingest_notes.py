import os
import uuid
import pathlib
import hashlib

import psycopg
from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from fastembed import TextEmbedding

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENV_PATH = ROOT.parent / ".env"
load_dotenv(ENV_PATH)

POSTGRES_DSN = os.environ["POSTGRES_DSN"]
QDRANT_URL = os.environ["QDRANT_URL"]

NOTES_DIR = ROOT / "data" / "notes"
COLLECTION = "notes"

embedder = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
DIM = embedder.embedding_size
qdrant = QdrantClient(url=QDRANT_URL)

# Ensure collection exists
existing = [c.name for c in qdrant.get_collections().collections]
if COLLECTION not in existing:
    qdrant.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=DIM, distance=Distance.COSINE),
    )

def stable_id_for_path(p: pathlib.Path) -> str:
    # Deterministic UUID based on absolute path (stable across runs)
    return str(uuid.uuid5(uuid.NAMESPACE_URL, str(p.resolve())))

files = sorted(NOTES_DIR.glob("*.txt"))
if not files:
    print(f"No .txt files found in {NOTES_DIR}")
    raise SystemExit(0)

docs = []
for fp in files:
    text = fp.read_text(encoding="utf-8", errors="ignore").strip()
    if text:
        docs.append((fp, text))

texts = [t for _, t in docs]
vectors = list(embedder.embed(texts))

points = []
rows = []
for (fp, text), vec in zip(docs, vectors):
    note_id = stable_id_for_path(fp)
    title = fp.stem
    rows.append((note_id, str(fp), title, text))
    points.append(
        PointStruct(
            id=note_id,
            vector=vec.tolist(),
            payload={
                "id": note_id,
                "title": title,
                "source_path": str(fp),
                "text": text[:1500],
            },
        )
    )

# Upsert into Postgres (stable id means no duplicates)
with psycopg.connect(POSTGRES_DSN) as conn:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
              id TEXT PRIMARY KEY,
              created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
              source_path TEXT NOT NULL,
              title TEXT NOT NULL,
              content TEXT NOT NULL
            );
            """
        )
        cur.executemany(
            """
            INSERT INTO notes (id, source_path, title, content)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
              source_path = EXCLUDED.source_path,
              title = EXCLUDED.title,
              content = EXCLUDED.content;
            """,
            rows,
        )
    conn.commit()

# Upsert into Qdrant (stable id means overwrite, no duplicates)
qdrant.upsert(collection_name=COLLECTION, points=points)

print(f"OK: ingested {len(points)} notes into Postgres + Qdrant (stable IDs, no dupes)")
