import chromadb
import ollama

DB_DIR = "chroma_db"
EMBED_MODEL = "nomic-embed-text"
CHAT_MODEL = "qwen2.5:7b"
TOP_K = 8
MAX_DIST = 0.33

client = chromadb.PersistentClient(path=DB_DIR)
collection = client.get_collection("docs")

SYSTEM = (
    "You are a precise assistant. Answer the question using ONLY the context provided. "
    "If the context does not contain the answer, reply exactly: "
    "\"I don't know based on the provided documents.\" "
    "Do not use outside knowledge. Be concise."
)

def ask(question):
    q_emb = ollama.embed(model=EMBED_MODEL, input="search_query: " + question)["embeddings"][0]
    res = collection.query(query_embeddings=[q_emb], n_results=TOP_K)
    docs = res["documents"][0]
    metas = res["metadatas"][0]
    dists = res["distances"][0]

    # Confidence threshold check: abort only if ALL chunks fail (1 good match is sufficient; the LLM ignores weak ones)
    if min(dists) > MAX_DIST:
        print("\nSources: none close enough")
        print("\nAnswer: I don't know based on the provided documents.\n")
        return

    context = "\n\n---\n\n".join(
        f"[{m['source']}]\n{d}" for d, m in zip(docs, metas)
    )
    user_msg = f"Context:\n{context}\n\nQuestion: {question}"

    print("\nSources:", ", ".join(f"{m['source']}#{m['chunk']} (dist {d:.2f})" for m, d in zip(metas, dists)))
    print("\nAnswer: ", end="", flush=True)
    stream = ollama.chat(
        model=CHAT_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_msg},
        ],
        options={"temperature": 0},
        stream=True,
    )
    for part in stream:
        print(part["message"]["content"], end="", flush=True)
    print("\n")

while True:
    q = input("Question (empty to quit): ").strip()
    if not q:
        break
    ask(q)
