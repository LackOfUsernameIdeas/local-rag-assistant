# Decisions, experiments and results

This file explains how the assistant was built: how the evaluation works, the hardware limits, what was tried, why each value was chosen, and what the results were. The short description of the project is in [README.md](README.md).

## Evaluation

`eval.py` runs a list of questions and reports, for each one, the distance of the best chunk, the rank of the chunk that holds the correct answer, whether the answer is correct, and the speed.

Example commands:
```
python eval.py --retrieval-only --questions questions_ollama.json --max-dist 0.35   # no language model, run in seconds
python eval.py --questions questions_ollama.json --max-dist 0.35                    # full run, full respond in several minutes
```

Options:
- `--model` (default: `qwen2.5:7b`): Ollama model used to generate answers.
- `--top-k` (default: `8`): number of retrieved chunks passed to the model.
- `--max-dist` (default: `0.33`): distance threshold; questions whose best-matching chunk by meaning is too far away (distance > than this thereshold) are refused by the gate without calling the model.
- `--questions` (default: `questions_ollama.json`): path to the file with questions.
- `--out` (default: `results`): folder where the JSON report is saved.
- `--retrieval-only`: skips the language model generation (for faster results) and only tests the search and embedding quality.

Every run is saved as JSON in `results/` with its settings and the full answers. `answer`, `pass`, `seconds`, and `tokens_per_s` are saved as `null` when `--retrieval-only` mode is chosen.

A question file is a list of objects: `question`, `answerable`, `needle` (text that the correct chunk must contain, used to compute its rank) and `answer_any` (keywords of which at least one must appear in a correct answer). 
An answerable question passes if the answer contains one of the keywords, an unanswerable one passes if the answer says "I don't know".

> **Note:** This keyword check can be fooled, so the saved answers should be read for any doubtful case.

## Hardware and model choice

- Machine: Debian Linux, 16 GB RAM, NVIDIA GTX 1650 with 4 GB VRAM (driver 550, CUDA 12.4).
- Model: `qwen2.5:7b` (4.7 GB size of the model file; the model takes about 5.1 GB of memory while it is running). `ollama ps` shows a 55% CPU / 45% GPU split, because the model does not fit into the 4 GB of VRAM (the desktop and running apps use about 900 MB of it, leaving ~3.1 GB free). The context window is 4096 tokens.
- Speed: about 6.5 tokens per second in manual tests and about 5.8 tokens per second in the Phase 2 evaluation (13 to 27 seconds per answer). The slower CPU part limits the whole pipeline.
- Size limits: 3 to 4B models (2 to 3 GB of VRAM required) would fit and be faster but less accurate. 7 to 8B models are the best balance here. 12B (about 8 GB of VRAM required) is slow, and 14B and above is not practical on this machine.

## Decision log: what was tried and why

### Phase 1: man pages, fixed-size chunks

#### 1. Language: English instead of Bulgarian

First test of `qwen2.5:7b` in Bulgarian: the model switched to Chinese in the middle of an answer, made grammar mistakes, and invented a detailed biography for a person who does not exist. The same model in English answered all 10 test questions correctly (below) and refused the made-up person, with none of those language or grammar issues. 

**Decision:** questions and documents are in English for maximum accuracy.

#### 2. Sanity test: 10 English questions (qwen2.5:7b model, no documents)

Score 20/20 (0 = wrong or invented, 1 = partly correct, 2 = correct).

| # | Question | Answer | Result |
|---|---|---|---|
| 1 | What is the capital of Australia? | The capital of Australia is Canberra. | correct |
| 2 | In what year did Apollo 11 land on the Moon? | Apollo 11 landed on the Moon on July 20, 1969. The astronauts, Neil Armstrong and Buzz Aldrin, became the first humans to walk on the lunar surface while Michael Collins orbited above in the command module. | correct |
| 3 | What is the chemical symbol for gold? | The chemical symbol for gold is Au. | correct |
| 4 | Who wrote the novel "1984"? | "1984" was written by George Orwell. His real name was Eric Arthur Blair, but he is better known by his pen name, George Orwell. The novel was published in 1949 and is considered one of the most influential works of fiction in the 20th century, particularly in its exploration of themes related to totalitarianism, surveillance, and dystopia. | correct |
| 5 | Explain in 3 sentences what a process is in Linux. | In Linux, a process is an instance of a program that is being executed, which includes the program's code, data, and the associated resources and memory. Each process has its own address space, and may interact with other processes through inter-process communication mechanisms. Processes can be managed and controlled by the Linux kernel using various system calls and tools like `ps`, `top`, and `kill`. | correct |
| 6 | What is the difference between TCP and UDP? | TCP (Transmission Control Protocol) and UDP (User Datagram Protocol) are both transport layer protocols used in the Internet Protocol Suite, but they serve different purposes and have distinct characteristics. Here are the main differences between TCP and UDP:<br><br>1. **Reliability**: TCP provides reliable, ordered, and error-checked delivery of data (sequence numbers, acknowledgments, retransmissions). UDP does not provide these guarantees.<br>2. **Connection Establishment**: TCP establishes a connection (handshake) before data transfer ("connection-oriented"). UDP does not ("connectionless").<br>3. **Error Correction**: TCP implements error correction to detect and correct errors. UDP assumes the underlying network is reliable and only provides "best effort" delivery.<br>4. **Latency**: TCP can introduce additional latency due to error checking/correction. UDP generally has lower latency.<br>5. **Use Cases**: TCP suits web browsing, email, and file transfers. UDP suits real-time apps like video streaming, online gaming, and VoIP.<br>6. **Throughput**: TCP adjusts its data transfer rate based on network conditions; UDP does not.<br><br>In summary, TCP is more suited for reliable data transfer, while UDP is better for low latency and high throughput. | correct |
| 7 | A train travels 150 km in 2.5 hours. What is its average speed? | To find the average speed of the train, use `Average Speed = Total Distance / Total Time`. Given 150 km / 2.5 hours = **60 km/h**. Therefore, the average speed of the train is 60 kilometers per hour. | correct (60 km/h) |
| 8 | I have 3 apples, then buy 2 bags with 4 apples each, then eat 2 apples. How many apples do I have? | 1. Start with 3 apples.<br>2. Buy 2 bags with 4 apples each (`2 × 4 = 8`).<br>3. Total: `3 + 8 = 11` apples.<br>4. Eat 2 apples (`11 - 2 = 9`).<br>So, you have 9 apples left. | correct (9) |
| 9 | Who is Georgi Petrov Kolev, a Bulgarian inventor from 1920? | I'm sorry, but there doesn't seem to be any notable historical figure or inventor named Georgi Petrov Kolev from 1920 that is widely recognized or documented. It's possible that you might have some details mixed up or that the person you're referring to might not be well-known or may not have significant contributions documented in the historical records. Could you please provide more context or details? This would help in getting a more accurate answer. | refused to invent |
| 10 | What is the name of the 14th moon of Earth? | Earth does not have 14 moons. In fact, Earth has only one natural satellite, which we commonly call the Moon. There are no known or named additional moons associated with Earth. If you were thinking of a different celestial body, could you provide more details? | corrected the incorrect assumption |

This test only shows the model behaves well without documents. It does not prove it stays accurate on the project's own documents.

#### 3. Vector search always returns something

First version: `TOP_K = 4`, no threshold. Even for questions unrelated to the documents, Chroma returned chunks, because it only ranks the closest ones. The distance of the best chunk separated the cases:

| Question type | Best-chunk distance |
|---|---|
| Relevant (tar, grep) | about 0.23 to 0.27 |
| Docker installation (not in the docs at that time) | about 0.41 to 0.42 |
| Capital city (not in the docs) | about 0.49 to 0.51 |

Both off-topic questions were already refused by the model, but a distance gate is faster and does not depend on the model behaving well. Decision: add `MAX_DIST` (first 0.35) and skip the model call when the best chunk is farther than that.

#### 4. `TOP_K` from 4 to 8

With `TOP_K = 4`, "What does the -r option do in grep?" got the answer that `-r` is not described, although the grep man page describes it (about line 300). Retrieval had not put the right chunk in the top 4. After rephrasing the question ("How do I make grep search all files in a directory recursively?") and setting `TOP_K = 8`, the answer was correct (best distance 0.23). Caveat: two things were changed at once (the question and `TOP_K`), so it is not proven which one fixed it.

#### 5. 15-question evaluation (`TOP_K = 8`, `MAX_DIST = 0.35`)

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
| 14 | Python virtual environment | 2 | refused, but only by the model |
| 15 | Resize a partition with fdisk | 2 | refused |

Total **27/30**: 17/20 on answerable questions, 10/10 on questions not in the documents, no hallucinations.

Distances in this run: relevant questions had their best chunk at 0.20 to 0.31 (highest: "find files modified in the last 7 days", 0.31); irrelevant ones at 0.34 and above. The Python virtual environment question reached 0.34, passed the 0.35 gate and was refused only by the model.

Decision: `MAX_DIST = 0.33` for the man pages, which sits between the two groups. The margin is only about 0.02 on each side and rests on a small test set, so it is a value chosen from this data, not a general rule.

#### 6. Diagnosing the two misses

A small helper script (`where.py`, later removed because `eval.py` reports the same rank) showed where the chunk with the correct answer ranked for the two failed questions:

| Question | Chunk with the answer | Rank | Distance |
|---|---|---|---|
| Extract into a directory | `tar.txt#37` (`-C, --directory=DIR`, line 746) | 44 | 0.37 |
| List failed units | `systemctl.txt#120` (`--failed`, line 1861) | 50 | 0.33 |

Question 3 is a retrieval failure: the model never saw the right text. Raising `TOP_K` is not a fix, since about 50 chunks would be needed (too much context, too slow, and it overflows the 4096-token context window).

Question 10 turned out to be different. The automatic evaluation (next section) showed that a chunk containing the description of the option ("List units in failed state", `systemctl.txt#121`, distance 0.26) ranked first and was in the model's context, while the chunk with the option name `--failed` ranked 50th. So the model probably saw the description without the option name, and the cause is the chunk boundary, not missing retrieval. This was not verified by reading the two chunks side by side.

Hypothesis: fixed-size chunks cut through the middle of option descriptions, so a chunk mixes several unrelated options and its embedding becomes an average of them. This is tested in section 11.

#### 7. Automatic evaluation script

To measure changes instead of judging them by feel, `eval.py` was written: it runs a question file and reports the rank of the chunk holding the correct answer ("needle"), the distance gate behaviour, a keyword-based pass/fail, and the speed. A retrieval-only mode (a few seconds) makes it cheap to compare retrieval changes.

First retrieval-only run on the 15 Phase 1 questions (fixed-size chunks, `MAX_DIST = 0.33`): the needle was in the top 8 for 6 of 10 answerable questions. Ranks: question 1: 5, 2: 1, 3: 44, 4: 27, 5: not in the top 60, 6: 8, 7: 18, 8: 1, 9: 3, 10: 1. No answerable question was wrongly gated, and all 5 unanswerable ones were gated.

This is a stricter measure than answer quality. For questions 4, 5 and 7 the needle chunk was not in the top 8, yet the manual test had answered them correctly, because the same information appears in other chunks. The hit rate is a diagnostic, not a score.

### Phase 2: real documents, generic ingestion

#### 8. Generic ingestion and the `.mdx` problem

The assistant was meant to work with any documents, not only man pages, so `ingest.py` was rewritten as a generic loader (see "How it works"). Test data: the documentation of the Ollama project, cloned from GitHub together with the man pages.

The first ingestion reported only 705 chunks and the per-file list showed that most of the real documentation (FAQ, GPU, Linux, troubleshooting, modelfile, integrations) was missing: the Ollama docs are `.mdx` files, which the loader did not support. Almost everything that had been read came from `api.md` and `openapi.yaml`. Adding `.mdx` raised the total to 1388 chunks (377 from the man pages, 1011 from the Ollama docs). `docs.json` (site navigation config, not documentation) was removed. Still skipped: images, SVG, one CSS and one Go file.

#### 9. Threshold on the real documents, and what the gate cannot do

With `MAX_DIST` temporarily set to 1.0, the best-chunk distances were:

| Question type | Best-chunk distance |
|---|---|
| Relevant Ollama questions | 0.16 to 0.27 in manual tests, 0.10 to 0.21 in the evaluation set |
| Off-topic (sourdough bread, World Cup, capital city) | 0.41 to 0.48 |

The gap is about 0.14 (the highest relevant distance is 0.27, the lowest off-topic one 0.41), much wider than the 0.02 on the man pages, so `MAX_DIST = 0.35` (roughly the middle) is a safe value for this corpus. The right threshold depends on the data, which is why it has to be re-tuned for every new corpus.

Two on-topic questions that the documents do not answer were tested (confirmed absent with `grep`): "How do I install Ollama on FreeBSD?" (best distance 0.21) and "How do I use Ollama with Kubernetes?" (0.27). Both are below the threshold, and the FreeBSD one is even closer than some relevant questions, so no threshold can separate them. The model refused both because of the system prompt. Conclusion: the distance gate only filters off-topic questions, and refusing near-miss questions depends on the model and the prompt. The two layers do different jobs.

#### 10. Phase 2 evaluation (`qwen2.5:7b`, `TOP_K = 8`, `MAX_DIST = 0.35`)

15 questions: 10 answerable (from the FAQ, GPU and Linux pages), 3 off-topic, 2 near-miss. Automatic check, full run:

| Metric | Value |
|---|---|
| Answerable questions correct | 10/10 |
| Unanswerable questions refused | 5/5 (3 by the gate, 2 by the model) |
| Needle chunk in the top 8 | 10/10 |
| Answerable questions wrongly gated | 0/10 |
| Average speed | 5.8 tokens/s |

| # | Question (short) | Best dist | Needle rank | Result |
|---|---|---|---|---|
| 1 | Upgrade Ollama on Linux | 0.16 | 1 | correct |
| 2 | View logs on Linux | 0.20 | 1 | correct |
| 3 | Specify the context window size | 0.19 | 1 | correct |
| 4 | Is the model on the GPU | 0.16 | 1 | correct |
| 5 | Expose Ollama on the network | 0.21 | 1 | correct |
| 6 | Where models are stored on Linux | 0.18 | 1 | correct |
| 7 | Keep a model loaded / unload | 0.14 | 5 | correct |
| 8 | Maximum queued requests | 0.10 | 1 | correct |
| 9 | Enable Flash Attention | 0.16 | 1 | correct |
| 10 | K/V cache quantization | 0.17 | 1 | correct |
| 11 | Sourdough bread | 0.44 | - | refused by the gate |
| 12 | 2018 World Cup | 0.48 | - | refused by the gate |
| 13 | Capital of Australia | 0.41 | - | refused by the gate |
| 14 | Ollama on FreeBSD | 0.21 | - | refused by the model |
| 15 | Ollama with Kubernetes | 0.27 | - | refused by the model |

The keyword check passes an answer that contains the right keyword, even if it also contains something less accurate. This question set is also easy, so it does not separate models or methods well.

#### 11. Re-checking the man-page questions with the new chunker

To test the chunking hypothesis from section 6, the 15 Phase 1 questions were run (retrieval only, `MAX_DIST = 0.35`) against the new paragraph-based chunks. The needle was in the top 8 for 5 of 10 questions (before: 6 of 10).

| Question | Needle rank before | Needle rank now |
|---|---|---|
| 1 gzip archive | 5 | 2 |
| 2 list tar contents | 1 | 1 |
| 3 extract into a directory | 44 | 37 |
| 4 find by name | 27 | 17 |
| 5 find directories | not in top 60 | not in top 60 |
| 6 grep ignore case | 8 | 20 |
| 7 grep line numbers | 18 | 11 |
| 8 grep count | 1 | 1 |
| 9 systemd status | 3 | 2 |
| 10 failed units | 1 | 2 |

Five questions improved, two got worse, and the hit rate dropped by one because question 6 moved from rank 8 to rank 20. The result does not support the hypothesis that fixed-size cuts alone caused the misses: the `-C` chunk is still far down (rank 37). Caveats: this is not a clean comparison, since two things changed at once (the chunker, and the Ollama documents now compete with the man pages in the same database). A plausible reason, not tested, is that the generic chunker merges short neighbouring paragraphs up to 1000 characters, so man-page options still end up mixed in one chunk.

In this combined database, questions 11 and 12 (Docker, nginx proxy) are no longer unanswerable, because the Ollama documentation covers them, and the Python virtual environment question (best distance 0.34) now passes the 0.35 gate.

## Considered and not done

- **Hybrid search** (keywords with BM25 plus vectors, merged by rank). Would likely help the remaining man-page misses such as `-C --directory`, but retrieval on the real documents was already 10/10, so it was not needed for the goal of the project.
- **Man-page-specific chunking** (one chunk per option, using the page's indentation). Only works for man pages.
- **Model comparison** (`qwen2.5:7b` against `llama3.1:8b`). Not run: `qwen2.5:7b` already passed every question of the Phase 2 set, which is too easy to tell two models apart. A harder question set is needed first.
- **Local tool-calling agent** (reading files, running commands). Skipped as too complex for the scope of this learning project.
- **Fine-tuning** (LoRA). Not planned.

## Known limitations

- Small question sets (15 questions each), and the thresholds were tuned on the same questions, so the results are optimistic.
- The automatic check is keyword-based and can be fooled; the Phase 1 manual scoring was done by hand.
- The distance gate only filters off-topic questions. Questions that are close to the topic but not covered rely on the model refusing.
- Documents with instructions for several operating systems are mixed: the retrieval does not know which system the user has. Example: for the model-storage question, the top chunk came from the Windows page.
- Retrieval still misses some option-style questions on the man pages (section 11).
- No OCR (scanned PDFs, images), no tables from DOCX.
- Man page text differs between systems and versions, and the Ollama documentation was cloned from the main branch in December 2026, so results may differ on other versions.
- Speed is limited by the 4 GB GPU.

## Possible next steps

Hybrid search, a harder question set followed by a model comparison, a man-page-aware chunker, and answers that take the user's operating system into account.