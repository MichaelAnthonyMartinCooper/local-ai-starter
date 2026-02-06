import os
import uuid
import hashlib
import psycopg
from dotenv import load_dotenv

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from fastembed import TextEmbedding

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

POSTGRES_DSN = os.environ["POSTGRES_DSN"]
QDRANT_URL = os.environ["QDRANT_URL"]

COLLECTION = "memories"

# ✅ deterministic session id (same every run)
session_id = "demo"

# Local embedding model (CPU, no torch)
embedder = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
DIM = embedder.embedding_size

qdrant = QdrantClient(url=QDRANT_URL)

# Create collection if missing
existing = [c.name for c in qdrant.get_collections().collections]
if COLLECTION not in existing:
    qdrant.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=DIM, distance=Distance.COSINE),
    )

items = [
    ("user", "My name is The Architect and I like building local-first AI systems."),
    ("assistant", "Got it. Local-first, reproducible infra, and fast iteration."),
    ("user", "I want memory: search my notes by meaning, not keywords."),
]

# ✅ wipe demo rows in Postgres each run
with psycopg.connect(POSTGRES_DSN) as conn:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM messages WHERE session_id = %s", (session_id,))
        for role, content in items:
            cur.execute(
                "INSERT INTO messages (session_id, role, content) VALUES (%s, %s, %s)",
                (session_id, role, content),
            )
    conn.commit()

# ✅ wipe + rebuild Qdrant collection each run (simplest, cleanest for a starter kit)
qdrant.delete_collection(collection_name=COLLECTION)
qdrant.create_collection(
    collection_name=COLLECTION,
    vectors_config=VectorParams(size=DIM, distance=Distance.COSINE),
)

# Store vectors
texts = [t for _, t in items]
vectors = list(embedder.embed(texts))

def stable_point_id(role: str, text: str) -> str:
    # stable UUID from content (no duplicates across runs)
    h = hashlib.sha256(f"{session_id}|{role}|{text}".encode("utf-8")).hexdigest()
    return str(uuid.UUID(h[:32]))

points = []
for (role, text), vec in zip(items, vectors):
    points.append(
        PointStruct(
            id=stable_point_id(role, text),
            vector=vec.tolist(),
            payload={"session_id": session_id, "role": role, "text": text},
        )
    )

qdrant.upsert(collection_name=COLLECTION, points=points)

# Query (use the working method for your install)
query = "How do I build an AI that remembers my notes?"
qvec = list(embedder.embed([query]))[0].tolist()

res = qdrant.query_points(
    collection_name=COLLECTION,
    query=qvec,
    limit=10,
    with_payload=True,
)
hits = res.points

# ✅ de-dupe by text in case anything weird happens
seen = set()
unique_hits = []
for h in hits:
    text = (h.payload or {}).get("text")
    if text and text not in seen:
        seen.add(text)
        unique_hits.append(h)
    if len(unique_hits) >= 3:
        break

print("\nSESSION:", session_id)
print("QUERY:", query)
print("\nTOP MATCHES:")
for h in unique_hits:
    p = h.payload or {}
    print(f"- score={h.score:.4f} role={p.get('role')} text={p.get('text')}")
