# Local RAG assistant

Ask questions about your own documents and get answers taken from them, fully offline. It runs on your machine with [Ollama](https://ollama.com) (language model and embeddings) and Chroma (vector database). Nothing is sent to the cloud, and if the documents do not contain the answer, it says so.

A learning project, tested on Linux man pages and on the Ollama documentation.

## How it works

1. `ingest.py` reads every supported file in `docs/`, splits it into chunks of about 1000 characters and stores them in Chroma together with their embeddings (`nomic-embed-text`).
2. `ask.py` turns your question into an embedding and finds the 8 closest chunks.
3. If even the closest chunk is farther than 0.35, it answers "I don't know based on the provided documents." without calling the model.
4. Otherwise the chunks go to `qwen2.5:7b` with the instruction to answer only from them. The sources (file, chunk, distance) are printed above the answer.

## Quick start

1. Install Ollama and pull the models: `ollama pull qwen2.5:7b` and `ollama pull nomic-embed-text`
2. Create a virtual environment and install the dependencies:
   `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
3. Put your documents into `docs/` (subfolders are fine). Two ready-made options:
   - man pages: `bash get_docs.sh`
   - the Ollama documentation:
     ```
     git clone --depth 1 https://github.com/ollama/ollama /tmp/ollama
     mkdir -p docs/ollama
     cp -r /tmp/ollama/docs/. docs/ollama/
     rm -f docs/ollama/docs.json
     ```
4. Build the database: `python ingest.py`
5. Ask questions: `python ask.py`

If you move the project folder, delete `.venv` and create it again, because a virtual environment remembers its path.

## Supported files

Plain text and code (`.txt`, `.md`, `.mdx`, `.rst`, `.log`, `.csv`, `.json`, `.yaml`, `.yml`, `.py`, `.js`, `.ts`, `.java`, `.c`, `.h`, `.sh`, `.html`), `.pdf` with a text layer, and `.docx` (paragraphs only). Images and scanned PDFs are not supported (no OCR).

## Files

| File | Purpose |
|---|---|
| `ingest.py` | Builds the database from `docs/` |
| `ask.py` | The assistant |
| `requirements.txt` | Python packages |
| `get_docs.sh` | Creates `docs/` from the man pages of `find`, `tar`, `grep` and `systemctl` |
| `eval.py`, `questions_*.json`, `results/` | Optional automatic test and its saved results |

`docs/`, `chroma_db/` and `.venv/` are created on your machine and are not committed.

## Results in short

- Ollama documentation (15 questions): all 10 answerable questions answered correctly and all 5 unanswerable ones refused. Speed about 5.8 tokens/s on a GTX 1650 with 4 GB of VRAM.
- Man pages (15 questions, scored by hand): 27/30, no invented answers.
- Limits: small test sets, a keyword-based automatic check, and a distance threshold that only filters off-topic questions. Questions close to the topic but not covered rely on the model refusing.

How the evaluation works, what was tried, why each value was chosen, and the full results are in [DECISIONS.md](DECISIONS.md).