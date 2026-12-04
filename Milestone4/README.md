# FranchiseOps AI · Milestone 4

**Docker · 200+ taught questions · Copilot tuning · Presentation**

Infosys Springboard Virtual Internship 7.0 · Batch 4 · Franchise track

FranchiseOps AI is a multi-agent operations platform for a restaurant franchise network. It runs seven autonomous agents (outlets, inventory, staff, marketing, audit, customer feedback and anomaly detection), raises tickets and approvals, simulates "what if" scenarios, and has an AI Copilot that answers questions from live data, a knowledge base and taught answers.

In Milestone 4 the whole application is packaged in **Docker**. One `docker compose up` starts the web app, the agent worker, the SQLite database and the RAG knowledge base. The AI mode adapts to the hardware: **FULL**, **LITE** or **OFF**.

---

## Contents

1. [Quick start (Windows)](#1-quick-start-windows)
2. [Hardware modes: FULL, LITE, OFF](#2-hardware-modes-full-lite-off)
3. [Folder structure](#3-folder-structure)
4. [Configuration (.env)](#4-configuration-env)
5. [Requirements](#5-requirements)
6. [Architecture](#6-architecture)
7. [Task 2: 200+ taught questions](#7-task-2-200-taught-questions)
8. [Task 3: Copilot tuning](#8-task-3-copilot-tuning)
9. [Screenshots](#9-screenshots)
10. [Useful commands](#10-useful-commands)
11. [Troubleshooting](#11-troubleshooting)
12. [Team and mentor](#12-team-and-mentor)

---

## 1. Quick start (Windows)

**Prerequisites:** Windows 10/11 with [Docker Desktop](https://www.docker.com/products/docker-desktop/) (it enables WSL2). Open Docker Desktop and wait until it shows *Engine running*.

Open PowerShell **inside the `Milestone4` folder** and run:

```powershell
copy .env.example .env        # first time only; edit it if you want a different admin password
docker compose up --build     # first build takes about 8 minutes, later starts take seconds
```

Open **http://localhost:8000** and sign in.

| Role | E-mail | Password |
|---|---|---|
| Admin | `admin@infosys.com` | `Admin@123` |
| Franchise Owner | `owner@infosys.com` | `Demo@1234` |
| Store Manager | `manager@infosys.com` | `Demo@1234` |
| Staff | `staff@infosys.com` | `Demo@1234` |
| Customer | `customer@infosys.com` | `Demo@1234` |

Demo accounts only exist when `DEMO_MODE=1` (the default). Each role sees only its own pages; opening a page outside the role returns **403**.

**Stop** with `Ctrl+C` or `docker compose stop`. **Start again** with `docker compose up` (no rebuild needed).

All data (users, tickets, taught questions, Copilot chats) lives in the Docker volume `app_data`, so it survives restarts, rebuilds and reboots. Only `docker compose down -v` deletes it.

---

## 2. Hardware modes: FULL, LITE, OFF

| Mode | Target computer | What runs |
|---|---|---|
| **FULL** | NVIDIA GPU with 12 GB+ VRAM (T4, RTX 3060 12 GB, RTX 4070+) | Qwen2.5 language model and NLLB-200 translation on the GPU in 16-bit |
| **LITE** | NVIDIA GPU with 4–8 GB, or CPU only with 16 GB RAM | 3B model quantized to 4-bit (bitsandbytes NF4 on GPU, GGUF Q4 with llama-cpp-python on CPU). Translation in 4-bit, or off on CPU |
| **OFF** | No GPU and less than 16 GB RAM, or a CPU too slow for a 3B model | Both AI models disabled. Copilot answers from SQL, the RAG knowledge base (BM25) and taught answers. Starts in seconds and never hangs |

### How the mode is chosen

`entrypoint.sh` runs before the server starts:

1. It reads `AI_MODE` (`auto`, `full`, `lite` or `off`).
2. For `auto`, it checks `nvidia-smi` and the RAM:
   - GPU with at least 12 GB → **FULL**
   - GPU with 4–12 GB → **LITE**
   - no GPU but at least 16 GB RAM → **LITE**
   - otherwise → **OFF**
3. If the image was built without the AI packages, it falls back to **OFF**.
4. It prints a banner with the chosen mode and starts the server.

`gpu.py` checks the hardware again when it loads the models and steps down (FULL → LITE → OFF) if a model does not fit, so the app never crashes on a small card.

### Commands per mode

| Command | Mode |
|---|---|
| `docker compose up --build` | **OFF** (default; used for this submission on an Intel Evo i5 laptop, no NVIDIA GPU) |
| `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build` | **auto** → FULL or LITE on an NVIDIA machine |
| Set `AI_MODE_GPU=full` or `AI_MODE_GPU=lite` in `.env`, then the GPU command | Force FULL or LITE |

The GPU command needs an NVIDIA driver and Docker GPU support (Docker Desktop with WSL2 on Windows, or the NVIDIA Container Toolkit on Linux). It builds a larger image with `requirements-ai.txt` and caches downloaded models in the `hf_cache` volume. For LITE on CPU (GGUF), add `llama-cpp-python` to `requirements-ai.txt`.

---

## 3. Folder structure

```
Milestone4/
├── Dockerfile               # python:3.11-slim image; AI packages only when INSTALL_AI=1
├── docker-compose.yml       # default: AI mode OFF, port 8000, app_data volume, health check
├── docker-compose.gpu.yml   # NVIDIA override: AI packages, GPU reservation, model cache
├── entrypoint.sh            # resolves FULL / LITE / OFF, prints the banner, starts the server
├── .env.example             # every setting, no secrets (copy to .env)
├── requirements.txt         # runtime for OFF mode (no torch)
├── requirements-ai.txt      # extra packages for FULL / LITE
├── .dockerignore  .gitignore  .gitattributes
├── taught_questions.csv     # the 200+ taught questions (Task 2)
├── <presentation>.pptx / .pdf   # 8-slide presentation (Task 4)
├── README.md                # this file
├── screenshots/             # images used below
├── kb/                      # optional RAG builder output, mounted read-only at /kb
└── app/
    ├── server.py            # FastAPI app, API routes, starts the agent worker
    ├── worker.py            # background agent cycles
    ├── live_engine.py       # multi-agent orchestration (LangGraph)
    ├── intent_router.py  qa.py  copilot_pro.py  analyst.py   # Copilot: SQL engine, routing, answers
    ├── rag.py  kb_pack.py   # knowledge base (FAISS + BM25 in FULL/LITE, BM25 in OFF)
    ├── llm_engine.py  gpu.py  lang_pack.py                    # models, AI modes, translation
    ├── authx.py  live_rbac.py  hardening.py  privacy.py       # login, roles, security
    ├── twin.py  twin2.py  mc.py  mc_sims.py                   # Digital Twin and Monte Carlo simulators
    ├── views_*.py  blocks.py                                  # pages
    ├── copilot_suite.py  copilot_eval.py  spot_check.py  benchmark_modes.py  selftest.py   # tuning and tests
    └── static/              # UI (HTML, CSS, JS) with bundled libraries, so nothing loads from a CDN
```

No `.db` files, secrets or `.git` folders are committed (`.gitignore` and `.dockerignore` exclude them).

---

## 4. Configuration (.env)

Copy `.env.example` to `.env`. Every line is optional.

| Variable | Default | Purpose |
|---|---|---|
| `AI_MODE` | `off` | Mode for `docker-compose.yml`: `off`, `auto`, `lite`, `full` |
| `AI_MODE_GPU` | `auto` | Mode for `docker-compose.gpu.yml` |
| `PORT` | `8000` | Port on your computer |
| `DEMO_MODE` | `1` | `1` = demo accounts on the sign-in page. `0` = only the admin |
| `ADMIN_EMAIL_ID` / `ADMIN_PASSWORD` | `admin@infosys.com` / `Admin@123` | Admin login |
| `JWT_SECRET_KEY` | generated | Left empty, a random key is created once and kept in the data volume |
| `EMAIL_ID` / `EMAIL_PASSWORD` | – | Gmail app password for OTP, reports and the daily digest |
| `SLACK_WEBHOOK_URL` / `TEAMS_WEBHOOK_URL` | – | Alerts |
| `HF_TOKEN` / `LLM_MODEL` | – / `Qwen/Qwen2.5-3B-Instruct` | GPU modes only |

`.env` is in `.gitignore`. Never commit it.

---

## 5. Requirements

**`requirements.txt`** (installed in every image; enough for OFF mode):

```
fastapi  uvicorn[standard]  python-multipart  pyjwt  httpx  requests
pandas  numpy  scipy  scikit-learn  matplotlib
reportlab  pdfplumber  vaderSentiment  langdetect  langgraph  tabulate
```

**`requirements-ai.txt`** (installed only by `docker-compose.gpu.yml`):

```
torch  transformers  accelerate  bitsandbytes  sentence-transformers
sentencepiece  huggingface_hub  hf_transfer
```

Exact version ranges are in the files. Keeping torch out of the default image makes it much smaller and lets OFF mode start in seconds.

---

## 6. Architecture

```mermaid
flowchart LR
    U[Browser<br/>5 roles] -->|HTTPS + JWT| S[FastAPI server<br/>server.py]
    S --> DB[(SQLite<br/>/data volume)]
    S --> W[Agent worker<br/>worker.py]
    W --> A[7 agents<br/>outlet · inventory · staff · marketing<br/>audit · feedback · anomaly]
    A --> DB
    S --> C[AI Copilot]
    C --> Q[1 · SQL engine<br/>intent router, typo tolerance, follow-ups]
    C --> T[2 · Taught answers<br/>200+ questions]
    C --> R[3 · RAG knowledge base<br/>FAISS + BM25]
    C --> L[4 · LLM Qwen2.5<br/>FULL / LITE only]
    S --> SIM[Simulators<br/>Digital Twin · Monte Carlo]
```

**How the Copilot answers a question:**

1. **SQL engine:** exact answers from live data, with typo tolerance ("outelts"), follow-ups ("and in Mumbai?") and charts.
2. **Taught answers:** questions taught through Admin → Teach Copilot, matched even when rephrased.
3. **RAG knowledge base:** policies and SOPs, answered with numbered sources.
4. **Agents:** the latest agent findings for "why" questions (for example, "Why is OUT-007 flagged?").
5. **Language model** (FULL/LITE only): writes open answers from the evidence above. In OFF mode this step is skipped.
6. **"I don't know":** if nothing matches, the Copilot says so instead of guessing, and the question goes to the Teach Copilot backlog.

---

## 7. Task 2: 200+ taught questions

The Copilot was taught **331 questions** it could not answer before (goal: 200). See [screenshot 4](#9-screenshots).

How they were fed in:

1. **Find gaps:** Admin → Teach Copilot → *Find unanswered questions*. This runs a list of questions through the real Copilot and puts the unanswered ones in the backlog. Unanswered questions from the AI Copilot chat also land there.
2. **Teach:** for each one, write the correct answer (with numbers or the policy) and keywords, either one at a time in the form or in bulk with **import CSV**.
3. **Ask again:** the Copilot now answers it, including rephrased versions, and shows *Source: taught answer, added by … on …*.

All taught questions are in **`taught_questions.csv`** (columns: `question, answer`, plus optional keywords). To load them into a fresh Docker install: Admin → Teach Copilot → import CSV.

Knowledge-base articles were added through the RAG builder. Its output can be placed in `kb/` (mounted at `/kb`) and is loaded when the app starts.

---

## 8. Task 3: Copilot tuning

What was tuned:

- **Intent routing:** questions go to the right engine (SQL, taught, knowledge base, agents) before any model is used.
- **SQL query mapping:** more question patterns mapped to exact read-only queries (rankings, filters by city, low stock, attrition, revenue vs chain average).
- **Synonyms and typos:** column synonyms (revenue/turnover, satisfaction/CSAT, salary/pay/wage, overtime) and word synonyms for taught answers (cut/lower/decrease → reduce, duties → responsibilities). Misspelled words are corrected against the vocabulary of the app's tables, columns, places and names ("outelts" → "outlets").
- **Taught answers:** 331 taught questions, matched by meaning and keywords.

Answer rate from **Admin → Copilot insights** (OFF mode, Docker):

| Metric | Before tuning | After tuning |
|---|---|---|
| Answer rate | **__ %** | **81.8 %** |
| Answered exactly (SQL) | __ % | 42 % |
| Unanswered | __ % | 17 % (2 questions, both now in the backlog) |
| Weak-match answers | __ | 0 |
| Avg exact answer time | – | 522 ms |

> **Fill in the "Before tuning" column** with the numbers from your Milestone 3 / pre-tuning Copilot insights screenshot.

Tuning scripts (run inside the container):

```powershell
docker compose cp taught_questions.csv app:/data/
docker compose exec app python copilot_suite.py /data/taught_questions.csv /data/eval   # full scorecard
docker compose exec app python spot_check.py      # quick spot checks
docker compose exec app python selftest.py http://127.0.0.1:8000 admin@infosys.com Admin@123   # opens every page
```

`benchmark_modes.py` is run once per mode against the Docker app to compare speed and answer rate across FULL, LITE and OFF.

---

## 9. Screenshots

### 1 · `docker compose up` launching the app (AI mode OFF)

The banner shows the resolved mode, the hardware and the URL; Uvicorn reports *Application startup complete*.

![docker compose up](screenshots/01_docker_compose_up.png)

### 2 · Admin → System check and GPU & models (active hardware mode and AI status)

25 checks, 0 critical. The header shows **NO GPU · LLM disabled · NLLB disabled**.

![System check](screenshots/02_system_check_off.png)

All four models (LLM, NLLB, embedder, reranker) are **disabled** on purpose in OFF mode.

![GPU and models](screenshots/03_gpu_models_off.png)

### 3 · Teach Copilot with the counter at 331 / 200

![Teach Copilot](screenshots/04_teach_copilot_counter.png)

### 4 · Copilot answering complex queries with citations

"Why is OUT-007 flagged?" combines SQL with all seven agents' findings: health score, weakest areas, revenue against the chain average, and open tickets.

![Copilot complex query](screenshots/05_copilot_complex_query.png)

A knowledge question answered with a numbered source citation (taken from the GPU run of the same app on Colab).

![Copilot citation](screenshots/06_copilot_citation.png)

### 5 · Copilot insights: answer rate after tuning

![Copilot insights](screenshots/07_copilot_insights.png)

---

## 10. Useful commands

| Task | Command |
|---|---|
| Start (shows the live log) | `docker compose up` |
| Start in the background | `docker compose up -d` |
| Follow the log | `docker compose logs -f` |
| Stop | `docker compose stop` |
| Rebuild after code changes | `docker compose up --build` |
| Back up the database | `docker compose stop` then `docker compose cp app:/data/franchise_database.db .\backup.db` |
| Open a shell in the container | `docker compose exec app sh` |
| Wipe all data (careful) | `docker compose down -v` |

---

## 11. Troubleshooting

| Problem | Fix |
|---|---|
| `docker` is not recognized / cannot connect to the engine | Open Docker Desktop and wait for *Engine running* |
| Port 8000 already in use | Set `PORT=8080` in `.env` and open http://localhost:8080 |
| `entrypoint.sh: no such file` | Line endings changed on Windows. The Dockerfile already strips them; rebuild with `docker compose up --build` |
| Taught counter shows 0 after a fresh install | Admin → Teach Copilot → import `taught_questions.csv` |
| GPU command says no GPU | Install the NVIDIA driver, turn on WSL2 GPU support in Docker Desktop, and run `nvidia-smi` to check |
| Laptop slow during the demo | Use OFF mode (default) and close other heavy apps |

---

## 12. Team and mentor

**Program:** Infosys Springboard Virtual Internship 7.0 · Agentic AI track · Batch 4 · Franchise

**Mentor:** Mohamedsipli M (Infosys Springboard)

| Name | Role / contribution | GitHub |
|---|---|---|
| Varsha Spoorthi Shree Narravula | Docker packaging, AI modes, Copilot tuning, UI | `@<github-id>` |
| `<Team member 2>` | `<contribution>` | `@<github-id>` |
| `<Team member 3>` | `<contribution>` | `@<github-id>` |
| `<Team member 4>` | `<contribution>` | `@<github-id>` |

Repository: `infosys-franchise-ai` · Directory: `Milestone4/`
