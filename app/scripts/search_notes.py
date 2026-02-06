import os
import sys
import pathlib
from dotenv import load_dotenv

from qdrant_client import QdrantClient
from fastembed import TextEmbedding

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENV_PATH = ROOT.parent / ".env"
load_dotenv(ENV_PATH)

QDRANT_URL = os.environ["QDRANT_URL"]
COLLECTION = "notes"

q = " ".join(sys.argv[1:]).strip() or "what did I write about local-first AI?"
embedder = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
qdrant = QdrantClient(url=QDRANT_URL)

qvec = list(embedder.embed([q]))[0].tolist()
res = qdrant.query_points(collection_name=COLLECTION, query=qvec, limit=5, with_payload=True)

print("\nQUERY:", q)
print("\nTOP MATCHES:")
for p in res.points:
    payload = p.payload or {}
    title = payload.get("title")
    snippet = (payload.get("text") or "")[:180].replace("\n", " ")
    print(f"- score={p.score:.4f} title={title} :: {snippet}...")
