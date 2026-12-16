import os, glob
import chromadb
import ollama

DOCS_DIR = "docs"
DB_DIR = "chroma_db"
EMBED_MODEL = "nomic-embed-text"
CHUNK_SIZE = 1000
OVERLAP = 200

def chunk_text(text):
    chunks = []
    start = 0
    while start < len(text):
        chunk = text[start:start + CHUNK_SIZE].strip()
        if chunk:
            chunks.append(chunk)
        start += CHUNK_SIZE - OVERLAP
    return chunks

client = chromadb.PersistentClient(path=DB_DIR)
try:
    client.delete_collection("docs")
except Exception:
    pass
collection = client.create_collection("docs", metadata={"hnsw:space": "cosine"})

ids, texts, metas = [], [], []
for path in sorted(glob.glob(os.path.join(DOCS_DIR, "*.txt"))):
    name = os.path.basename(path)
    with open(path, encoding="utf-8", errors="ignore") as f:
        text = f.read()
    for i, chunk in enumerate(chunk_text(text)):
        ids.append(f"{name}-{i}")
        texts.append(chunk)
        metas.append({"source": name, "chunk": i})

print(f"Total chunks: {len(texts)}")

BATCH = 32
for i in range(0, len(texts), BATCH):
    batch = texts[i:i + BATCH]
    resp = ollama.embed(
        model=EMBED_MODEL,
        input=["search_document: " + t for t in batch],
    )
    collection.add(
        ids=ids[i:i + BATCH],
        documents=batch,
        embeddings=resp["embeddings"],
        metadatas=metas[i:i + BATCH],
    )
    print(f"{min(i + BATCH, len(texts))}/{len(texts)}")

print("Done.")
