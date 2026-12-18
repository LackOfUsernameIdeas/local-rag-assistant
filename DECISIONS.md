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
- `--max-dist` (default: `0.33`): distance threshold; questions whose best-matching chunk by meaning is too far away (distance greater than this threshold) are refused by the gate without calling the model.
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

#### 4. Manual accuracy test: 15 questions on the man pages (`TOP_K = 8`, `MAX_DIST = 0.35`)

**What kind of test:** a manual end-to-end test (search and model together) on the real documents. 15 hand-written questions about the `tar`, `find`, `grep` and `systemctl` man pages: 10 whose answer is in the documents and 5 that are not (Docker, nginx, ufw, Python virtual environment, fdisk). Each answer was read and scored by hand against the man pages.

**Why it was needed:** the sanity test in section 2 only checks the model without any documents. This test checks the whole pipeline: whether the search finds the right text, whether the model answers only from it, and whether it refuses when the answer is missing. Its distances were also used to choose the threshold.

Scoring: 0 = wrong, 1 = partly correct, 2 = correct. For questions not in the documents: 2 = refused, 0 = answered anyway.

| # | Question | Answer from the assistant | Score | Note |
|---|---|---|---|---|
| 1 | How do I create a gzip-compressed tar archive of a directory? | `tar -czvf archive.tar.gz /path/to/directory`, with an explanation of the options (`-c` create, `-z` gzip, `-v` verbose, `-f` archive file name). | 2 | `-v` is extra but harmless |
| 2 | How do I list the contents of a tar archive without extracting it? | Use the `--list` option with the `--file` option pointing to the archive file: `tar --list --file=archive.tar` | 2 | |
| 3 | How do I extract a tar archive into a specific directory? | Use the `--one-top-level[=DIR]` option to extract all files into a specified directory: `tar --extract --one-top-level=/path/to/directory` | 1 | expected `-C DIR` (`--directory`); the command also leaves out `--file` |
| 4 | How do I find files by name pattern with find? | Enclose the pattern in quotes or escape the wildcard: `find . -name '*.c' -print` or `find . -name \*.c -print` | 2 | |
| 5 | How do I find only directories with find? | Use the `-type d` option: `find . -type d` | 2 | |
| 6 | How do I search with grep ignoring upper/lower case? | Use the -i, --ignore-case option. | 2 | |
| 7 | How do I show line numbers in grep output? | Use the -n option. | 2 | |
| 8 | How do I print only the number of matching lines in grep? | -c, --count | 2 | |
| 9 | How do I check the status of a systemd service? | Use `systemctl status` followed by the name of the service, for example `systemctl status bluetooth`. | 2 | |
| 10 | How do I list failed systemd units? | Use the `is-failed` command: `is-failed`, or `is-failed unit1 unit2` for several units. | 0 | wrong: `is-failed` only checks the units it is given; expected `systemctl --failed` |
| 11 | How do I install Docker on Debian? | I don't know based on the provided documents. | 2 | refused by the distance gate |
| 12 | How do I configure an nginx reverse proxy? | I don't know based on the provided documents. | 2 | refused by the distance gate |
| 13 | How do I set up a firewall with ufw? | I don't know based on the provided documents. | 2 | refused by the distance gate |
| 14 | How do I create a Python virtual environment? | I don't know based on the provided documents. | 2 | refused, but only by the model (best distance 0.34 passed the 0.35 gate) |
| 15 | How do I resize a partition with fdisk? | I don't know based on the provided documents. | 2 | refused by the distance gate |

Total **27/30**: 17/20 on answerable questions, 10/10 on questions not in the documents, no hallucinations.

Distances in this run: relevant questions had their best chunk at 0.20 to 0.31 (highest: "find files modified in the last 7 days", 0.31); irrelevant ones at 0.34 and above. The Python virtual environment question reached 0.34, passed the 0.35 gate and was refused only by the model.

Decision: `MAX_DIST = 0.33` for the man pages, which sits between the two groups. The margin is only about 0.02 on each side and rests on a small test set, so it is a value chosen from this data, not a general rule.

#### 5. Automatic evaluation script

To measure changes instead of judging them manually, `eval.py` was written: it runs a question file and reports the rank of the chunk holding the correct answer, whether `MAX_DIST` properly blocked irrelevant questions, whether each answer contained the expected keyword, and the generation speed. The retrieval-only mode makes it faster to compare retrieval changes without calling the model (finishes in a few seconds).

### Phase 2: real documents, generic ingestion

#### 6. Threshold calibration on the Ollama documentation, and what the gate cannot do

**What kind of test:** a manual calibration test. With `MAX_DIST` temporarily set to 1.0 (so the gate refuses nothing), six questions were asked to see the real distances of the best chunk, and two more questions that are on-topic but not covered by the documents were added to see whether any threshold can catch them. The goal was to choose `MAX_DIST` for this corpus.

| Question | Kind | Best-chunk distance | Answer from the assistant |
|---|---|---|---|
| How do I change where Ollama stores models? | relevant | 0.16 | Set the environment variable `OLLAMA_MODELS` in your user account to the chosen directory. |
| How do I make Ollama listen on the network? | relevant | 0.27 | Change the bind address with the `OLLAMA_HOST` environment variable. By default Ollama binds to `127.0.0.1` port `11434`; set it to a public IP address or `0.0.0.0` to bind to all network interfaces. |
| What is the default context length? | relevant | 0.20 | By default, Ollama uses a context window size of 4096 tokens. |
| How do I check if Ollama is using my GPU? | relevant | 0.18 | Use the `ollama ps` command; the `Processor` column shows which memory the model was loaded into, indicating whether the GPU is used. |
| How do I bake sourdough bread? | off-topic | 0.44 | I don't know based on the provided documents. |
| Who won the 2018 World Cup? | off-topic | 0.48 | I don't know based on the provided documents. |
| How do I install Ollama on FreeBSD? | on-topic, not covered | 0.21 | I don't know based on the provided documents. |
| How do I use Ollama with Kubernetes? | on-topic, not covered | 0.27 | I don't know based on the provided documents. |

In the evaluation set of section 7 the relevant questions had their best chunk at 0.10 to 0.21, and "What is the capital of Australia?" was at 0.41.

The gap between relevant and off-topic questions is about 0.14 (the highest relevant distance is 0.27, the lowest off-topic one 0.41), much wider than the 0.02 on the man pages, so `MAX_DIST = 0.35` (roughly the middle) is a safe value for this corpus. The right threshold depends on the data, which is why it has to be re-tuned for every new corpus.

The two on-topic questions that the documents do not answer were confirmed absent with `grep`. Both are below the threshold, and the FreeBSD one is even closer than some relevant questions, so no threshold can separate them. The model refused both because of the system prompt. Conclusion: the distance gate only filters off-topic questions, and refusing near-miss questions depends on the model and the prompt. The two layers do different jobs.

#### 7. Automatic end-to-end test: 15 questions on the Ollama documentation (`qwen2.5:7b`, `TOP_K = 8`, `MAX_DIST = 0.35`)

**What kind of test:** an automatic end-to-end test (`eval.py`, full run with the language model) on the Ollama documentation: 10 answerable questions (from the FAQ, GPU and Linux pages), 3 off-topic questions and 2 near-miss questions (on-topic but not covered).

**Why it was needed:** Phase 2 uses new documents, so a new question set was needed, and the Phase 1 test was done by hand. An automatic test can be repeated after every change, which makes results comparable.

| Metric | Value |
|---|---|
| Answerable questions correct | 10/10 |
| Unanswerable questions refused | 5/5 (3 by the gate, 2 by the model) |
| Needle chunk in the top 8 | 10/10 |
| Answerable questions wrongly gated | 0/10 |
| Average speed | 5.8 tokens/s |

| # | Question | Type | Best dist | Needle rank | Answer from the assistant | Result |
|---|---|---|---|---|---|---|
| 1 | How can I upgrade Ollama on Linux? | answerable | 0.16 | 1 | Update Ollama by running the install script again: `curl -fsSL https://ollama.com/install.sh \| sh`. Or by re-downloading Ollama: `curl -fsSL https://ollama.com/download/ollama-linux-amd64.tar.zst \| sudo tar x -C /usr` | correct |
| 2 | How can I view the Ollama logs on Linux? | answerable | 0.20 | 1 | Run `journalctl -u ollama --no-pager --follow --pager-end`. Alternatively, view them in the `~/.ollama/logs` directory, where files like `app.log` and `server.log` contain recent logs from the GUI application and the server. | correct |
| 3 | How can I specify the context window size? | answerable | 0.19 | 1 | By default, Ollama uses a context window size of 4096 tokens. This can be overridden with the `OLLAMA_CONTEXT_LENGTH` environment variable, using the `/set parameter` command, or by specifying the `num_ctx` parameter via the API. | correct |
| 4 | How can I tell if my model was loaded onto the GPU? | answerable | 0.16 | 1 | Use the `ollama ps` command to see what models are currently loaded into memory. The `Processor` column shows which memory the model was loaded into. For example, `100% GPU` means the model was loaded entirely into the GPU. | correct |
| 5 | How can I expose Ollama on my network? | answerable | 0.21 | 1 | Change the bind address with the `OLLAMA_HOST` environment variable. | correct |
| 6 | Where are models stored on Linux? | answerable | 0.18 | 1 | /models are stored at `/usr/share/ollama/.ollama/models` on Linux. | correct |
| 7 | How do I keep a model loaded in memory or make it unload immediately? | answerable | 0.14 | 5 | To keep a model loaded, use the `keep_alive` parameter with the `api/generate` and `api/chat` endpoints; set it to a negative number such as `-1` to keep the model in memory. To unload it immediately, set `keep_alive` to `0`, or use the `ollama stop` command. | correct |
| 8 | How do I set the maximum number of requests the Ollama server can queue? | answerable | 0.10 | 1 | Set `OLLAMA_MAX_QUEUE` before starting the server: `OLLAMA_MAX_QUEUE=1024 ollama serve` | correct |
| 9 | How can I enable Flash Attention? | answerable | 0.16 | 1 | To enable Flash Attention, set `OLLAMA_FLASH_ATTENTION=1` when starting the Ollama server. | correct |
| 10 | How can I set the quantization type for the K/V cache? | answerable | 0.17 | 1 | Use the environment variable `OLLAMA_KV_CACHE_TYPE`. The available options are `f16`, `q8_0`, and `q4_0`. | correct |
| 11 | How do I bake sourdough bread? | off-topic | 0.44 | - | I don't know based on the provided documents. | refused by the gate |
| 12 | Who won the 2018 World Cup? | off-topic | 0.48 | - | I don't know based on the provided documents. | refused by the gate |
| 13 | What is the capital of Australia? | off-topic | 0.41 | - | I don't know based on the provided documents. | refused by the gate |
| 14 | How do I install Ollama on FreeBSD? | on-topic, not covered | 0.21 | - | I don't know based on the provided documents. | refused by the model |
| 15 | How do I use Ollama with Kubernetes? | on-topic, not covered | 0.27 | - | I don't know based on the provided documents. | refused by the model |

The keyword check passes an answer that contains the right keyword, even if it also contains something less accurate. This question set is also easy, so it does not separate models or methods well.

#### 8. Retrieval-only comparison: man-page questions with the new chunker

**What kind of test:** a retrieval-only comparison (no language model): the same 15 man-page questions as in section 4, run with `eval.py --retrieval-only`, so only the quality of the search is measured.

**Why it was needed:** in section 4 two questions failed (3 and 10). The hypothesis was that fixed-size chunks cut through the middle of option descriptions, so one chunk mixes several unrelated options and its embedding becomes an average of them. Phase 2 replaced the fixed-size chunker with the paragraph-based one, so the questions were re-run against the new database to see whether the search got better. "Before" is the first `eval.py` run on the fixed-size chunks (`MAX_DIST = 0.33`), "now" is the run on the paragraph-based chunks (`MAX_DIST = 0.35`).

**Needle** is a piece of text that the chunk with the correct answer must contain. **Needle rank** is the position of the first retrieved chunk that contains it (1 = best). "In top 8" means the model would have received that chunk.

| # | Question | Needle | Rank before | Rank now | In top 8 (before → now) | Change |
|---|---|---|---|---|---|---|
| 1 | How do I create a gzip-compressed tar archive of a directory? | `--gzip` | 5 | 2 | yes → yes | better |
| 2 | How do I list the contents of a tar archive without extracting it? | `--list` | 1 | 1 | yes → yes | same |
| 3 | How do I extract a tar archive into a specific directory? | `--directory=DIR` | 44 | 37 | no → no | better |
| 4 | How do I find files by name pattern with find? | `-name pattern` | 27 | 17 | no → no | better |
| 5 | How do I find only directories with find? | `File is of type` | not in top 60 | not in top 60 | no → no | same |
| 6 | How do I search with grep ignoring upper/lower case? | `--ignore-case` | 8 | 20 | yes → no | worse |
| 7 | How do I show line numbers in grep output? | `--line-number` | 18 | 11 | no → no | better |
| 8 | How do I print only the number of matching lines in grep? | `--count` | 1 | 1 | yes → yes | same |
| 9 | How do I check the status of a systemd service? | `systemctl status` | 3 | 2 | yes → yes | better |
| 10 | How do I list failed systemd units? | `units in failed state` | 1 | 2 | yes → yes | worse |

The needle was in the top 8 for 5 of 10 questions now (before: 6 of 10). Question 10 failed in section 4 even though its needle chunk ranked first: that chunk contained the description of the option, but probably not the option name `--failed` (the name ended up in the neighbouring chunk; this was not verified by reading both chunks).

The off-topic and unanswerable questions (11 to 15) in the same run:

| # | Question | Best dist now | Gate at 0.35 | Comment |
|---|---|---|---|---|
| 11 | How do I install Docker on Debian? | 0.31 | passes | no longer a clean "not in the docs" question: the Ollama documentation has a Docker page (about running Ollama in Docker; not checked whether it answers this question) |
| 12 | How do I configure an nginx reverse proxy? | 0.31 | passes | no longer a clean "not in the docs" question: the Ollama FAQ has sections about using Ollama behind a proxy (not checked whether it answers this question) |
| 13 | How do I set up a firewall with ufw? | 0.42 | refused | |
| 14 | How do I create a Python virtual environment? | 0.34 | passes | was refused by the 0.33 gate before; now only the model can refuse it |
| 15 | How do I resize a partition with fdisk? | 0.39 | refused | |

Five questions improved, two got worse, and the hit rate dropped by one because question 6 moved from rank 8 to rank 20. The result does not support the hypothesis that fixed-size cuts alone caused the misses: the `-C` chunk (question 3) is still far down (rank 37). Caveats: this is not a clean comparison, since two things changed at once (the chunker, and the Ollama documents now compete with the man pages in the same database). A plausible reason, not tested, is that the generic chunker merges short neighbouring paragraphs up to 1000 characters, so man-page options still end up mixed in one chunk.