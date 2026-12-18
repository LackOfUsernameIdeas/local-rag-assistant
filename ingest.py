import os
import re

import chromadb
import ollama

DOCS_DIR = "docs"
DB_DIR = "chroma_db"
EMBED_MODEL = "nomic-embed-text"
MAX_LEN = 1000
OVERLAP = 200  # used only for paragraphs longer than MAX_LEN
TEXT_EXT = {".txt", ".md", ".mdx", ".rst", ".log", ".csv", ".json", ".yaml", ".yml",
            ".py", ".js", ".ts", ".java", ".c", ".h", ".sh", ".html"}


def load_text(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return [(f.read(), 0)]


def load_pdf(path):
    from pypdf import PdfReader
    pages = []
    for n, page in enumerate(PdfReader(path).pages, 1):
        pages.append((page.extract_text() or "", n))
    return pages


def load_docx(path):
    import docx
    d = docx.Document(path)
    parts = []
    for p in d.paragraphs:
        text = p.text.strip()
        if not text:
            continue
        if p.style.name.startswith("Heading"):   # mark Word headings so chunk_text starts a new chunk there
            text = "# " + text
        parts.append(text)
    return [("\n\n".join(parts), 0)]


def load_file(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in TEXT_EXT:
        return load_text(path)
    if ext == ".pdf":
        return load_pdf(path)
    if ext == ".docx":
        return load_docx(path)
    return None


def chunk_text(text):
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        if p.startswith("#") and cur:          # a Markdown heading starts a new chunk
            chunks.append(cur)
            cur = ""
        if len(p) > MAX_LEN:                   # very long paragraph: sliding window
            if cur:
                chunks.append(cur)
                cur = ""
            for s in range(0, len(p), MAX_LEN - OVERLAP):
                piece = p[s:s + MAX_LEN].strip()
                if piece:
                    chunks.append(piece)
        elif len(cur) + len(p) + 2 <= MAX_LEN:
            cur = f"{cur}\n\n{p}" if cur else p
        else:
            chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)
    return chunks


client = chromadb.PersistentClient(path=DB_DIR)
try:
    client.delete_collection("docs")
except Exception:
    pass
collection = client.create_collection(
    "docs", configuration={"hnsw": {"space": "cosine", "ef_search": 200}}
)

ids, texts, metas, skipped = [], [], [], []
for root, _, files in os.walk(DOCS_DIR):
    for fname in sorted(files):
        path = os.path.join(root, fname)
        rel = os.path.relpath(path, DOCS_DIR)
        try:
            segments = load_file(path)
        except Exception as e:
            skipped.append(f"{rel} ({type(e).__name__}: {e})")
            continue
        if segments is None:
            skipped.append(f"{rel} (unsupported type)")
            continue
        count = 0
        for text, page in segments:
            for chunk in chunk_text(text):
                ids.append(f"{rel}-{count}")
                texts.append(chunk)
                metas.append({"source": rel, "chunk": count, "page": page})
                count += 1
        if count == 0:
            skipped.append(f"{rel} (no text found; scanned PDF?)")
        else:
            print(f"{rel}: {count} chunks")

print(f"Total chunks: {len(texts)}")
from collections import Counter
unsupported = Counter(os.path.splitext(x.split(" (")[0])[1] or "(no extension)"
                      for x in skipped if "unsupported type" in x)
if unsupported:
    print("Unsupported files skipped, by type:", dict(unsupported))
for x in skipped:
    if "unsupported type" not in x:
        print("Skipped:", x)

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
