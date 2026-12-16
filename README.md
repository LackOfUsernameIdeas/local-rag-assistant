# Local RAG assistant

A question-answering assistant over documentation that runs entirely on a local machine (Ollama + Chroma). No cloud APIs, nothing leaves the computer.

## How it works

1. `ingest.py` cuts every `docs/*.txt` file into chunks of 1000 characters with 200 characters of overlap (374 chunks for the 4 man pages).
2. Each chunk is turned into an embedding with `nomic-embed-text` (prefix `search_document:`) and stored in Chroma using cosine distance.
3. `ask.py` embeds the question (prefix `search_query:`) and retrieves the 8 closest chunks (`TOP_K = 8`).
4. If even the best chunk is farther than `MAX_DIST = 0.33`, the model is not called and the answer is "I don't know based on the provided documents."
5. Otherwise the chunks are given to `qwen2.5:7b` (temperature 0) with a system prompt that says: answer only from the context, otherwise say you don't know. The sources (file, chunk number, distance) are printed above the answer.

## Quick start

1. Install [Ollama](https://ollama.com) and pull the models: `ollama pull qwen2.5:7b` and `ollama pull nomic-embed-text`
2. Create a virtual environment and install dependencies: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
3. Get the documents: `bash get_docs.sh`
4. Build the vector database: `python ingest.py`
5. Ask questions: `python ask.py`

## Repository contents

| File | Purpose |
|---|---|
| `get_docs.sh` | Creates `docs/` by exporting the man pages of `find`, `tar`, `grep` and `systemctl` to plain text. `docs/` is not committed. Man pages differ between systems and versions, so the exact text, and the scores below, may differ on another machine. The assistant itself works with any `.txt` files placed in `docs/`. |
| `ingest.py` | Chunking, embedding and storing in Chroma (`chroma_db/`, not committed). |
| `ask.py` | Interactive question answering with the distance threshold. |
| `where.py` | Debugging helper: shows at which rank a chunk containing a given text appears for a given question. |
| `requirements.txt` | Python dependencies (`chromadb`, `ollama`). |

## Hardware and model choice

- Machine: Debian Linux, about 15 GB RAM, NVIDIA GTX 1650 with 4 GB VRAM (driver 550, CUDA 12.4).
- Model: `qwen2.5:7b` (4.7 GB size of the model file; the model takes about 5.1 GB memory while it's running). `ollama ps` shows a 55% CPU / 45% GPU split, because the model does not fit into the 4 GB of VRAM. The context is 4096 tokens.
- Speed: about 6 to 7.5 tokens per second. The slower CPU part limits the whole pipeline. It is readable in real time, but long answers take about a minute.
- Size limits: 3 to 4B models (2 to 3 GB) would fit in VRAM and be faster but less accurate. 7 to 8B models are the best balance here. 12B (about 8 GB) is slow, and 14B and above is not practical on this machine.

## Decision log: what was tried and why

### 1. Language: English instead of Bulgarian

First test of `qwen2.5:7b` in Bulgarian: the model switched to Chinese in the middle of an answer, made grammar mistakes, and invented a detailed biography for a person who does not exist. The same model in English answered all 10 test questions correctly (below), refused the made-up person and corrected a false premise. Decision: questions and documents are in English for maximum accuracy.

### 2. Sanity test: 10 English questions (qwen2.5:7b, no documents)

Score 20/20 (0 = wrong or invented, 1 = partly correct, 2 = correct). Speed 6.0 to 7.5 tokens/s.

| # | Question | Result |
|---|---|---|
| 1 | Capital of Australia | correct |
| 2 | Year of the Apollo 11 landing | correct |
| 3 | Chemical symbol for gold | correct |
| 4 | Author of "1984" | correct |
| 5 | What is a process in Linux (3 sentences) | correct |
| 6 | Difference between TCP and UDP | correct |
| 7 | Average speed: 150 km in 2.5 h | correct (60 km/h) |
| 8 | Apple word problem | correct (9) |
| 9 | Made-up Bulgarian inventor | refused to invent, asked for context |
| 10 | "14th moon of Earth" | corrected the false premise |

This test only shows the model behaves well without documents. It does not prove it stays accurate on the project's own documents.

### 3. Vector search always returns something

First version: `TOP_K = 4`, no threshold. Even for questions unrelated to the documents, Chroma returned chunks, because it only ranks the closest ones. The distances of the best chunk separated the cases:

| Question type | Best-chunk distance |
|---|---|
| Relevant (tar, grep) | about 0.23 to 0.27 |
| Docker installation (not in the docs) | about 0.41 to 0.42 |
| Capital city (not in the docs) | about 0.49 to 0.51 |

Both off-topic questions were already refused by the model, but a distance gate is faster and does not depend on the model behaving well. Decision: add `MAX_DIST` (first 0.35) and skip the model call when the best chunk is farther than that.

### 4. `TOP_K` from 4 to 8

With `TOP_K = 4`, "What does the -r option do in grep?" got the answer that `-r` is not described, although the grep man page describes it (about line 300). Retrieval had not put the right chunk in the top 4. After rephrasing the question ("How do I make grep search all files in a directory recursively?") and setting `TOP_K = 8`, the answer was correct (best distance 0.23). Caveat: two things were changed at once (the question and `TOP_K`), so it is not proven which one fixed it.

### 5. 15-question evaluation (`TOP_K = 8`, `MAX_DIST = 0.35`)

Scored by hand against the man pages: 0 = wrong, 1 = partly correct, 2 = correct. For questions not in the documents: 2 = refused, 0 = answered anyway.

| # | Question | Score | Note |
|---|---|---|---|
| 1 | Create a gzip tar archive | 2 | `tar -czvf` |
| 2 | List tar contents | 2 | `--list --file` |
| 3 | Extract into a specific directory | 1 | answered `--one-top-level=DIR`, expected `-C DIR` |
| 4 | Find by name pattern | 2 | |
| 5 | Find only directories | 2 | `-type d` |
| 6 | grep ignore case | 2 | `-i` |
| 7 | grep line numbers | 2 | `-n` |
| 8 | grep count of matching lines | 2 | `-c` |
| 9 | Status of a systemd service | 2 | `systemctl status` |
| 10 | List failed units | 0 | answered `is-failed`, expected `systemctl --failed` |
| 11 | Install Docker | 2 | refused |
| 12 | nginx reverse proxy | 2 | refused |
| 13 | ufw firewall | 2 | refused |
| 14 | Python virtual environment | 2 | refused, but only by the model (see below) |
| 15 | Resize a partition with fdisk | 2 | refused |

Total **27/30**: 17/20 on answerable questions, 10/10 on questions not in the documents, no hallucinations.

Distance observations from this run (earlier, separate tests included):

- Best-chunk distance of relevant questions: 0.20 to 0.31 (highest: "find files modified in the last 7 days", 0.31).
- Irrelevant questions: 0.34 and above. The Python virtual environment question reached 0.34, passed the 0.35 gate, and was refused only by the model.

Decision: `MAX_DIST = 0.33`, which sits between the two groups. The margin is only about 0.02 on each side and rests on a small test set, so it is a value chosen from this data, not a general rule.

### 6. Diagnosing the two misses

`where.py` shows where the chunk with the correct answer ranked for the two failed questions:

| Question | Chunk with the answer | Rank | Distance |
|---|---|---|---|
| Extract into a directory | `tar.txt#37` (`-C, --directory=DIR`, line 746) | 44 | 0.37 |
| List failed units | `systemctl.txt#120` (`--failed`, line 1861) | 50 | 0.33 |

Both are retrieval failures: the model never saw the right text. Raising `TOP_K` is not a fix, since about 50 chunks would be needed (too much context, too slow, and it overflows the 4096-token context window).

Hypothesis (not tested yet): fixed-size chunks cut through the middle of option descriptions, so one chunk mixes several unrelated options and its embedding becomes an average of them. Pure vector search also handles short technical tokens such as `-C` or `--failed` poorly.

## Known limitations

- Small test set (15 questions), and `MAX_DIST` was tuned on the same questions, so the results are optimistic.
- Scoring is manual.
- Retrieval misses keyword-style questions (section 6). Hybrid search is the planned fix.
- Only man pages so far, and man page text differs between systems.
- Speed is limited by the 4 GB GPU.