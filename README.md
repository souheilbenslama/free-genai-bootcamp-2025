# GenAI German Learning Platform — Free GenAI Bootcamp 2025

Hands-on work from the Free GenAI Bootcamp 2025: building the pieces of a **GenAI-powered platform for learning German**, from architecture and prompt engineering to LLM apps, local model serving and a tested Go backend.

The goal was not one polished product but to try every layer of a GenAI system: business requirements, prompt design, hosted and self-hosted LLMs, service orchestration, retrieval, and the classic backend that the AI features plug into.

![GenAI architecture](genai-architecting/genai-architecture.png)

## What's inside

| Folder | What I built | Stack | Status |
|---|---|---|---|
| [`genai-architecting/`](genai-architecting/) | Business, functional and non-functional requirements and the target architecture for a self-hosted GenAI learning platform (300 students, on-prem LLM server) | Architecture diagram | ✅ Done |
| [`genai-architecting/vocab-sentence-instructor/`](genai-architecting/vocab-sentence-instructor/) | Web app: enter a topic in English, get a structured German vocabulary list (word parts, translations), exportable as JSON | React, TypeScript, Gemini 2.0 Flash | ✅ Working |
| [`sentence-constructor/`](sentence-constructor/) | A "German teacher" system prompt that guides an A1 learner to build a sentence with hints instead of giving the answer, compared across models | Prompt engineering, DeepSeek-V3, Meta AI | ✅ Done |
| [`lang-portal/backend-go/`](lang-portal/backend-go/) | REST backend for the learning portal: words, groups, study sessions, dashboard stats. Written spec-first, then implemented with an AI coding agent and covered by tests | Go, Gin, SQLite, Mage, Ginkgo/Gomega | 🟡 Core endpoints done, part of the spec still open |
| [`lang-portal/frontend-technical-specs.md`](lang-portal/frontend-technical-specs.md) | Technical spec of the portal frontend | — | 📝 Spec only |
| [`opea-comps/`](opea-comps/) | Self-hosted LLM with Ollama in Docker, and an OPEA "mega-service" that orchestrates an embedding service and an LLM service behind an OpenAI-style chat endpoint | Docker, Ollama, OPEA, FastAPI | 🟡 Prototype |
| [`language-learning-assistant/`](language-learning-assistant/) | Streamlit assistant built in stages: (1) chat with an LLM tutor, (2) YouTube lesson transcript download + stats, (3) structured dialogue extraction, (4) RAG over lessons, (5) interactive practice | Python, Streamlit, Mistral API, ChromaDB | 🟡 Stages 1–2 working; retrieval module (`backend/rag.py`) ready but not yet wired into the UI; stages 3 and 5 not built |

## How I worked

- **Spec first, then code.** For the Go backend I wrote the technical spec and API contracts before any code, then implemented it with an AI coding agent (Windsurf) and reviewed every change.
- **Tests as the guardrail for AI-written code.** Ginkgo/Gomega unit tests on handlers and routes, end-to-end API tests, and a coverage report (`lang-portal/backend-go/coverage.html`).
- **Model-agnostic.** The same use cases were tried on hosted models (Gemini, Mistral, DeepSeek, Meta AI) and on a self-hosted model (Ollama), to compare quality, latency and cost trade-offs.

## What I would do differently

1. **Finish one use case end to end** (RAG over German lesson transcripts) instead of opening six parts in parallel: a finished, used product teaches more than six prototypes.
2. **Put evaluation and observability in from day one**: a small golden set of questions to score answers, and traces of every LLM call. Without them, changing a model or a prompt was decided by intuition.

## Next steps

- Wire the RAG stage into the Streamlit UI: index saved transcripts with `backend/rag.py`, retrieve, and answer with sources.
- Add structured dialogue extraction from transcripts.
- Finish the remaining backend endpoints from the spec (study activities, study-session history, reset).
- Add an evaluation script and LLM call tracing.

## Run it

Each folder has its own instructions:

- Go backend: [`lang-portal/backend-go/README.md`](lang-portal/backend-go/README.md) (`mage install && mage db:init && mage dev:run`)
- Vocab app: [`genai-architecting/vocab-sentence-instructor/app/README.md`](genai-architecting/vocab-sentence-instructor/app/README.md) (needs `REACT_APP_GEMINI_API_KEY`)
- Streamlit assistant: `pip install -r language-learning-assistant/requirements.txt`, set `MISTRAL_API_KEY`, then `streamlit run language-learning-assistant/frontend/main.py`; index and query transcripts with `python language-learning-assistant/backend/rag.py "your question"`
- Ollama: `docker compose up` in `opea-comps/ollama/`
