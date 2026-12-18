import argparse
import json
import os
import time
from datetime import datetime

import chromadb
import ollama

DB_DIR = "chroma_db"
EMBED_MODEL = "nomic-embed-text"
DEFAULT_MODEL = "qwen2.5:7b"
DEFAULT_TOP_K = 8
DEFAULT_MAX_DIST = 0.35
PROBE = 60  # chunks retrieved per question, to measure the rank of the correct chunk
NO_ANSWER = "I don't know based on the provided documents."

SYSTEM = (
    "You are a precise assistant. Answer the question using ONLY the context provided. "
    "If the context does not contain the answer, reply exactly: "
    "\"I don't know based on the provided documents.\" "
    "Do not use outside knowledge. Be concise."
)


def norm(text):
    return " ".join(text.split())


def retrieve(col, question, n):
    emb = ollama.embed(model=EMBED_MODEL, input="search_query: " + question)["embeddings"][0]
    res = col.query(query_embeddings=[emb], n_results=n)
    return [
        {"id": i, "text": d, "source": m["source"], "chunk": m["chunk"], "dist": dist}
        for i, d, m, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0])
    ]


def generate(question, chunks, model):
    context = "\n\n---\n\n".join(f"[{c['source']}]\n{c['text']}" for c in chunks)
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
    ]
    t0 = time.time()
    resp = ollama.chat(model=model, messages=messages, options={"temperature": 0})
    elapsed = time.time() - t0
    text = resp["message"]["content"].strip()
    tokens = getattr(resp, "eval_count", None)
    duration = getattr(resp, "eval_duration", None)
    tps = tokens / (duration / 1e9) if tokens and duration else None
    return text, elapsed, tps


def needle_rank(chunks, needle):
    n = norm(needle)
    for rank, c in enumerate(chunks, 1):
        if n in norm(c["text"]):
            return rank
    return None


def check_needles(col, questions):
    docs = [norm(d) for d in col.get(include=["documents"])["documents"]]
    for q in questions:
        needle = q.get("needle")
        if needle and not any(norm(needle) in d for d in docs):
            print(f"WARNING: question {q['id']}: needle {needle!r} not found in any chunk "
                  f"(check the needle in questions.json)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    ap.add_argument("--max-dist", type=float, default=DEFAULT_MAX_DIST)
    ap.add_argument("--questions", default="questions_ollama.json")
    ap.add_argument("--out", default="results")
    ap.add_argument("--retrieval-only", action="store_true",
                    help="skip the language model: only measure retrieval and the distance gate (fast)")
    args = ap.parse_args()

    with open(args.questions, encoding="utf-8") as f:
        questions = json.load(f)
    col = chromadb.PersistentClient(path=DB_DIR).get_collection("docs")
    n_probe = min(PROBE, col.count())
    check_needles(col, questions)

    mode = "retrieval-only" if args.retrieval_only else args.model
    print(f"\nEval: {mode}, top_k={args.top_k}, max_dist={args.max_dist}, {len(questions)} questions\n")
    print(f"{'#':>2}  {'ans':<5} {'result':<7} {'best':>5} {'rank':>5}  answer")

    rows = []
    for q in questions:
        ranked = retrieve(col, q["question"], n_probe)
        ctx = ranked[:args.top_k]
        best = ranked[0]["dist"] if ranked else None
        rank = needle_rank(ranked, q["needle"]) if q.get("needle") else None
        gated = not ctx or min(c["dist"] for c in ctx) > args.max_dist

        answer, elapsed, tps, ok = None, None, None, None
        if gated:
            answer = NO_ANSWER
        elif not args.retrieval_only:
            answer, elapsed, tps = generate(q["question"], ctx, args.model)

        if answer is not None:
            if q["answerable"]:
                ok = any(k in answer for k in q.get("answer_any", []))
            else:
                ok = "i don't know" in answer.lower()

        rows.append({
            "id": q["id"], "question": q["question"], "answerable": q["answerable"],
            "best_dist": best, "needle_rank": rank, "gated": gated, "pass": ok,
            "answer": answer, "seconds": elapsed, "tokens_per_s": tps,
            "sources": [f"{c['source']}#{c['chunk']} ({c['dist']:.2f})" for c in ctx],
        })

        result = "-" if ok is None else ("ok" if ok else "FAIL")
        if gated:
            result += "*"
        shown = "(not generated)" if answer is None else " ".join(answer.split())[:70]
        rank_txt = "-" if rank is None else str(rank)
        print(f"{q['id']:>2}  {'yes' if q['answerable'] else 'no':<5} {result:<7} {best:>5.2f} {rank_txt:>5}  {shown}")

    ans = [r for r in rows if r["answerable"]]
    un = [r for r in rows if not r["answerable"]]
    with_needle = [r for r in ans if any(q.get("needle") and q["id"] == r["id"] for q in questions)]
    hits = sum(1 for r in with_needle if r["needle_rank"] is not None and r["needle_rank"] <= args.top_k)
    speeds = [r["tokens_per_s"] for r in rows if r["tokens_per_s"]]

    summary = {
        "answerable_correct": None if args.retrieval_only else f"{sum(bool(r['pass']) for r in ans)}/{len(ans)}",
        "unanswerable_refused": None if args.retrieval_only else f"{sum(bool(r['pass']) for r in un)}/{len(un)}",
        "retrieval_hit_at_k": f"{hits}/{len(with_needle)}",
        "answerable_wrongly_gated": f"{sum(r['gated'] for r in ans)}/{len(ans)}",
        "unanswerable_gated": f"{sum(r['gated'] for r in un)}/{len(un)}",
        "avg_tokens_per_s": round(sum(speeds) / len(speeds), 2) if speeds else None,
    }

    print("\n* = refused by the distance gate (the model was not called)\n")
    print("| Metric | Value |\n|---|---|")
    print(f"| Model | {mode} |\n| top_k | {args.top_k} |\n| max_dist | {args.max_dist} |")
    for k, v in summary.items():
        if v is not None:
            print(f"| {k} | {v} |")

    os.makedirs(args.out, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(args.out, f"{stamp}_{mode.replace(':', '-')}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"model": mode, "top_k": args.top_k, "max_dist": args.max_dist,
                   "summary": summary, "rows": rows}, f, indent=2, ensure_ascii=False)
    print(f"\nSaved: {path}")


if __name__ == "__main__":
    main()
