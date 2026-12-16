import sys, chromadb, ollama

q, needle = sys.argv[1], sys.argv[2]
col = chromadb.PersistentClient(path="chroma_db").get_collection("docs")
emb = ollama.embed(model="nomic-embed-text", input="search_query: " + q)["embeddings"][0]
res = col.query(query_embeddings=[emb], n_results=60)

for rank, (i, d, doc) in enumerate(zip(res["ids"][0], res["distances"][0], res["documents"][0]), 1):
    if needle in doc:
        k = doc.find(needle)
        snippet = doc[max(0, k - 40):k + 80].replace("\n", " ")
        print(f"rank {rank}: {i} dist {d:.2f} | ...{snippet}...")
