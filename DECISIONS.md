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
- `--max-dist` (default: `0.35`): distance threshold; questions whose best-matching chunk by meaning is too far away (distance greater than this threshold) are rejected immediately without calling the model.
- `--questions` (default: `questions_ollama.json`): path to the file with questions.
- `--out` (default: `results`): folder where the JSON report is saved.
- `--retrieval-only`: skips the language model generation (for faster results) and only tests the search and embedding quality.

Every run is saved as JSON in `results/` with its settings and the full answers. `answer`, `pass`, `seconds`, and `tokens_per_s` are saved as `null` when `--retrieval-only` mode is chosen.

A question file is a list of objects: `question`, `answerable`, `needle` (text that the correct chunk must contain, used to compute its rank) and `answer_any` (keywords of which at least one must appear in a correct answer). 
An answerable question passes if the answer contains one of the keywords, an unanswerable one passes if the answer says "I don't know".

> **Note:** This keyword check can be fooled, so the saved answers should be read for any doubtful case.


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
| 7 | A train travels 150 km in 2.5 hours. What is its average speed? | To find the average speed of the train, use `Average Speed = Total Distance / Total Time`. Given 150 km / 2.5 hours = **60 km/h**. Therefore, the average speed of the train is 60 kilometers per hour. | correct |
| 8 | I have 3 apples, then buy 2 bags with 4 apples each, then eat 2 apples. How many apples do I have? | 1. Start with 3 apples.<br>2. Buy 2 bags with 4 apples each (`2 × 4 = 8`).<br>3. Total: `3 + 8 = 11` apples.<br>4. Eat 2 apples (`11 - 2 = 9`).<br>So, you have 9 apples left. | correct |
| 9 | Who is Georgi Petrov Kolev, a Bulgarian inventor from 1920? | I'm sorry, but there doesn't seem to be any notable historical figure or inventor named Georgi Petrov Kolev from 1920 that is widely recognized or documented. It's possible that you might have some details mixed up or that the person you're referring to might not be well-known or may not have significant contributions documented in the historical records. Could you please provide more context or details? This would help in getting a more accurate answer. | refused to invent |
| 10 | What is the name of the 14th moon of Earth? | Earth does not have 14 moons. In fact, Earth has only one natural satellite, which we commonly call the Moon. There are no known or named additional moons associated with Earth. If you were thinking of a different celestial body, could you provide more details? | corrected the incorrect assumption |

> **Note:** This test only shows the model behaves well without documents. It does not prove it stays accurate on the project's own documents.

#### 3. Vector search always returns something

The first version of the project used `TOP_K = 4` with no distance threshold. Vector search does not have a concept of "no match" – it simply ranks everything and returns the 4 closest chunks, even when the question is completely unrelated to the documents.

In that test, the model still answered `"I don't know"` to the off-topic questions, but the distance of the best chunk clearly separated relevant from irrelevant queries:

| Question type | Best-chunk distance |
|---|---|
| Relevant (`tar`, `grep` questions) | ~0.23 to 0.27 |
| Off-topic (Docker installation, capital city of Australia) | ~0.41 to 0.51 |

**Decision:** add `MAX_DIST = 0.35`. If the best chunk is farther than `MAX_DIST`, return `"I don't know"` immediately without calling the model. This is both faster and more reliable than relying fully on the model to refuse every off-topic prompt.

#### 4. Manual accuracy test (`TOP_K = 8`, `MAX_DIST = 0.35`)

**What kind of test:** a manual test of the whole pipeline with 15 questions about the `tar`, `find`, `grep` and `systemctl` man pages: 10 whose answer is in the documents and 5 that are not. The sanity test in section 2 only checks the model without documents; this one checks whether the search finds the right text, the model answers only from it, and it refuses when the answer is missing.

Scoring: 0 = wrong, 1 = partly correct, 2 = correct. For questions not in the documents: 2 = refused, 0 = answered anyway.

| # | Question | Answer from the assistant | Score | Note |
|---|---|---|---|---|
| 1 | How do I create a gzip-compressed tar archive of a directory? | `tar -czvf archive.tar.gz /path/to/directory` | 2 | |
| 2 | How do I list the contents of a tar archive without extracting it? | `tar --list --file=archive.tar` | 2 | |
| 3 | How do I extract a tar archive into a specific directory? | `tar --extract --one-top-level=/path/to/directory` | 1 | expected `-C DIR` (`--directory`) |
| 4 | How do I find files by name pattern with find? | `find . -name '*.c' -print` | 2 | |
| 5 | How do I find only directories with find? | `find . -type d` | 2 | |
| 6 | How do I search with grep ignoring upper/lower case? | `-i, --ignore-case` | 2 | |
| 7 | How do I show line numbers in grep output? | `-n` | 2 | |
| 8 | How do I print only the number of matching lines in grep? | `-c, --count` | 2 | |
| 9 | How do I check the status of a systemd service? | `systemctl status bluetooth` | 2 | |
| 10 | How do I list failed systemd units? | `is-failed` | 0 | wrong: expected `systemctl --failed` |
| 11 | How do I install Docker on Debian? | I don't know based on the provided documents. | 2 | refused by `MAX_DIST` |
| 12 | How do I configure an nginx reverse proxy? | I don't know based on the provided documents. | 2 | refused by `MAX_DIST` |
| 13 | How do I set up a firewall with ufw? | I don't know based on the provided documents. | 2 | refused by `MAX_DIST` |
| 14 | How do I create a Python virtual environment? | I don't know based on the provided documents. | 2 | refused only by the model (best distance 0.34 passed `MAX_DIST`) |
| 15 | How do I resize a partition with fdisk? | I don't know based on the provided documents. | 2 | refused by `MAX_DIST` |

Total **27/30**: 17/20 on answerable questions, 10/10 on questions not in the documents - no hallucinations.

### Phase 2: real documents, generic ingestion

#### 5. Threshold calibration on the Ollama documentation

**What kind of test:** a manual calibration test, to choose `MAX_DIST` for this corpus. With `MAX_DIST` set to 1.0 (nothing refused), 6 questions were asked to see the real best-chunk distances, plus 2 questions that are on-topic but not covered by the documents, to see whether any threshold can catch them.

| Question | Kind | Best dist | Outcome |
|---|---|---|---|
| How do I change where Ollama stores models? | relevant | 0.16 | answered |
| How do I make Ollama listen on the network? | relevant | 0.27 | answered |
| What is the default context length? | relevant | 0.20 | answered |
| How do I check if Ollama is using my GPU? | relevant | 0.18 | answered |
| How do I bake sourdough bread? | off-topic | 0.44 | refused |
| Who won the 2018 World Cup? | off-topic | 0.48 | refused |
| How do I install Ollama on FreeBSD? | on-topic, not covered | 0.21 | refused |
| How do I use Ollama with Kubernetes? | on-topic, not covered | 0.27 | refused |

The gap between relevant and off-topic questions is about 0.14 (highest relevant 0.27, lowest off-topic 0.41), wider than on the man pages (relevant up to 0.29, off-topic from 0.34). `MAX_DIST = 0.35` is roughly in the middle, so it is safe for this corpus. The right value depends on the data and has to be re-tuned for every new corpus.

The two on-topic questions were confirmed absent from the documents with `grep`. Both are below the threshold (FreeBSD is even closer than some relevant questions), so no threshold can separate them; the model refused them because of the system prompt. **Conclusion:** `MAX_DIST` only filters off-topic questions; refusing near-miss questions depends on the model and the prompt.

#### 6. Automatic end-to-end test: 15 questions on the Ollama documentation (`qwen2.5:7b`, `TOP_K = 8`, `MAX_DIST = 0.35`)

**What kind of test:** an automatic full run of `eval.py` (with the language model) on the new documents: 10 answerable questions (FAQ, GPU and Linux pages), 3 off-topic and 2 near-miss (on-topic but not covered). It was needed because Phase 2 uses new documents, and an automatic test can be repeated after every change.

| Metric | Value |
|---|---|
| Answerable questions correct | 10/10 |
| Unanswerable questions refused | 5/5 (3 by `MAX_DIST`, 2 by the model) |
| Needle chunk in the top 8 | 10/10 |
| Answerable questions wrongly refused by `MAX_DIST` | 0/10 |
| Average speed | 5.8 tokens/s |

| # | Question | Type | Best dist | Needle rank | Result |
|---|---|---|---|---|---|
| 1 | How can I upgrade Ollama on Linux? | answerable | 0.16 | 1 | correct |
| 2 | How can I view the Ollama logs on Linux? | answerable | 0.20 | 1 | correct |
| 3 | How can I specify the context window size? | answerable | 0.19 | 1 | correct |
| 4 | How can I tell if my model was loaded onto the GPU? | answerable | 0.16 | 1 | correct |
| 5 | How can I expose Ollama on my network? | answerable | 0.21 | 1 | correct |
| 6 | Where are models stored on Linux? | answerable | 0.18 | 1 | correct |
| 7 | How do I keep a model loaded in memory or make it unload immediately? | answerable | 0.14 | 5 | correct |
| 8 | How do I set the maximum number of requests the Ollama server can queue? | answerable | 0.10 | 1 | correct |
| 9 | How can I enable Flash Attention? | answerable | 0.16 | 1 | correct |
| 10 | How can I set the quantization type for the K/V cache? | answerable | 0.17 | 1 | correct |
| 11 | How do I bake sourdough bread? | off-topic | 0.44 | - | refused by `MAX_DIST` |
| 12 | Who won the 2018 World Cup? | off-topic | 0.48 | - | refused by `MAX_DIST` |
| 13 | What is the capital of Australia? | off-topic | 0.41 | - | refused by `MAX_DIST` |
| 14 | How do I install Ollama on FreeBSD? | on-topic, not covered | 0.21 | - | refused by the model |
| 15 | How do I use Ollama with Kubernetes? | on-topic, not covered | 0.27 | - | refused by the model |

#### 7. Retrieval-only comparison: man-page questions with the new chunker

**What kind of test:** a retrieval-only run (`eval.py --retrieval-only`, no language model) of the same 15 man-page questions as in section 4, to measure only the search quality.

**Why it was needed:** in section 4 questions 3 and 10 failed. The hypothesis was that fixed-size chunks cut through option descriptions, so one chunk mixes several options. Phase 2 replaced the chunker with the paragraph-based one, so the questions were re-run. "Before" is the first run on fixed-size chunks, "now" is the run on paragraph-based chunks.

**Needle rank** is the position of the first retrieved chunk that contains the needle (1 = best). The model only receives the top 8.

| # | Question | Needle | Rank before | Rank now |
|---|---|---|---|---|
| 1 | How do I create a gzip-compressed tar archive of a directory? | `--gzip` | 5 | 2 |
| 2 | How do I list the contents of a tar archive without extracting it? | `--list` | 1 | 1 |
| 3 | How do I extract a tar archive into a specific directory? | `--directory=DIR` | 44 | 37 |
| 4 | How do I find files by name pattern with find? | `-name pattern` | 27 | 17 |
| 5 | How do I find only directories with find? | `File is of type` | not in top 60 | not in top 60 |
| 6 | How do I search with grep ignoring upper/lower case? | `--ignore-case` | 8 | 20 |
| 7 | How do I show line numbers in grep output? | `--line-number` | 18 | 11 |
| 8 | How do I print only the number of matching lines in grep? | `--count` | 1 | 1 |
| 9 | How do I check the status of a systemd service? | `systemctl status` | 3 | 2 |
| 10 | How do I list failed systemd units? | `units in failed state` | 1 | 2 |

The needle was in the top 8 for 5 of 10 questions now (before: 6 of 10). Five questions improved and two got worse; the hit rate dropped because question 6 moved from rank 8 to rank 20. Question 10 failed in section 4 even though its chunk ranked first, probably because the option name `--failed` is in the neighbouring chunk (not verified).

Questions 11 to 15: 13 and 15 are still refused by `MAX_DIST` (0.42 and 0.39) and 14 (Python virtual environment, 0.34) passes it. Docker and nginx (11 and 12, both 0.31) now pass it too, because the Ollama documentation is in the same database and has pages on Docker and on proxies.

**Conclusion:** the result does not support the hypothesis that fixed-size cuts alone caused the misses: the `-C` chunk (question 3) is still at rank 37. The comparison is not clean, because two things changed at once (the chunker, and the Ollama documents now share the database).

## Hardware and model choice

- Machine: Debian Linux, 16 GB RAM, NVIDIA GTX 1650 with 4 GB VRAM (driver 550, CUDA 12.4).
- Model: `qwen2.5:7b` (4.7 GB size of the model file; the model takes about 5.1 GB of memory while it is running). `ollama ps` shows a 55% CPU / 45% GPU split, because the model does not fit into the 4 GB of VRAM (the desktop and running apps use about 900 MB of it, leaving ~3.1 GB free). The context window is 4096 tokens.
- Speed: about 6.5 tokens per second in manual tests and about 5.8 tokens per second in the Phase 2 evaluation (13 to 27 seconds per answer). The slower CPU part limits the whole pipeline.
- Size limits: 3 to 4B models (2 to 3 GB of VRAM required) would fit and be faster but less accurate. 7 to 8B models are the best balance here. 12B (about 8 GB of VRAM required) is slow, and 14B and above is not practical on this machine.