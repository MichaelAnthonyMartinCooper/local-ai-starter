import os
import sys
import json
import pathlib
from dotenv import load_dotenv

from qdrant_client import QdrantClient
from fastembed import TextEmbedding
import httpx

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENV_PATH = ROOT.parent / ".env"
load_dotenv(ENV_PATH)

QDRANT_URL = os.environ["QDRANT_URL"]
COLLECTION = "notes"

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")

TOP_K = int(os.environ.get("TOP_K", "5"))

q = " ".join(sys.argv[1:]).strip()
if not q:
    print("Usage: python scripts/rag_chat.py \"your question\"")
    raise SystemExit(2)

# 1) retrieve
embedder = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
qdrant = QdrantClient(url=QDRANT_URL)

qvec = list(embedder.embed([q]))[0].tolist()
res = qdrant.query_points(
    collection_name=COLLECTION,
    query=qvec,
    limit=TOP_K,
    with_payload=True,
)

chunks = []
for i, p in enumerate(res.points, start=1):
    payload = p.payload or {}
    title = payload.get("title", "unknown")
    source_path = payload.get("source_path", "unknown")
    text = payload.get("text", "")
    chunks.append(
        {
            "rank": i,
            "score": float(p.score),
            "title": title,
            "source_path": source_path,
            "text": text,
        }
    )

context_lines = []
for c in chunks:
    context_lines.append(
        f"[{c['rank']}] {c['title']} ({c['source_path']}) score={c['score']:.4f}\n{c['text']}\n"
    )
context = "\n".join(context_lines).strip()

# 2) prompt
system = (
    "You are a local-first assistant. Use ONLY the provided context. "
    "If the context is insufficient, say what is missing and ask a specific follow-up question. "
    "Cite sources using [1], [2], etc."
)

user = f"QUESTION:\n{q}\n\nCONTEXT:\n{context}\n\nAnswer with citations."

# 3) call ollama
payload = {
    "model": OLLAMA_MODEL,
    "messages": [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ],
    "stream": True,
}

with httpx.Client(timeout=httpx.Timeout(600.0, connect=30.0, read=600.0, write=30.0)) as client:
    with client.stream("POST", f"{OLLAMA_URL}/api/chat", json=payload) as r:
        r.raise_for_status()
        parts = []
        for line in r.iter_lines():
            if not line:
                continue
            obj = httpx.Response(200, content=line).json()
            msg = obj.get("message", {}).get("content")
            if msg:
                parts.append(msg)
        answer = "".join(parts)

print("\nQUESTION:", q)
print("\nSOURCES:")
for c in chunks:
    print(f"- [{c['rank']}] {c['title']} :: {c['source_path']} (score={c['score']:.4f})")

print("\nANSWER:\n")
print(answer)
