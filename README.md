<div align="center">

<!-- Animated ReqWise ✅ Typing Header -->
<a href="https://github.com/priyanshu19032007/ReqWise">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=700&size=40&duration=2500&pause=1000&color=38BDF8&center=true&vCenter=true&width=600&height=70&lines=ReqWise+%E2%9C%85;Proof-First+Scope+Verification+%E2%9C%85" alt="ReqWise Animated Header" />
</a>

*Turning messy client chats, briefs, and PDFs into quote-backed project plans, dependency graphs, and tamper-proof audit sign-offs.*

<br/>

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-Vite-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![Tailwind](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)
![Zero Storage](https://img.shields.io/badge/Privacy-Zero_Server_Storage-10B981?style=for-the-badge&logo=shield&logoColor=white)

<br/>

[Key Features](#-key-features) •
[Architecture](#-system-architecture) •
[Workflow](#-workflow) •
[Feasibility & Scalability](#-feasibility-viability--scalability) •
[Impact](#-real-world-impact) •
[Quick Start](#-quick-start) •
[Team](#-team-codex)

</div>

---

## 📌 Problem Statement

> [!CAUTION]
> **Why projects fail before coding even starts:** Freelancers, agencies, and student teams lose hours to vague client briefs (*"make it fast"*, *"modern UI"*, *"similar to Uber"*). Unverified assumptions lead to **scope creep**, **missed deadlines**, and **billing disputes**.

---

## ✨ Key Features

> [!TIP]
> **Core Differentiator:** Every single requirement in ReqWise is **proof-first**—anchored to exact verbatim quotes from the client brief so nothing is hallucinated or assumed.

| Feature | What It Does | Why It Matters |
| :--- | :--- | :--- |
| ![Quote](https://img.shields.io/badge/01-QUOTE--BACKED-2563EB?style=flat-square) | Anchors every extracted requirement to **exact source quotes** | Helps eliminate hallucinated or unverified scope |
| ![Gap](https://img.shields.io/badge/02-GAP_DETECTION-D97706?style=flat-square) | Flags vague terms, missing acceptance criteria & hidden blockers via a layered ontology | Catches risky requirements before dev starts |
| ![AB](https://img.shields.io/badge/03-A/B_QUESTIONS-7C3AED?style=flat-square) | Generates **2–4 crisp A/B clarification questions** to close ambiguities fast | Cuts back-and-forth client emails significantly |
| ![Graph](https://img.shields.io/badge/04-IMPACT_GRAPH-0891B2?style=flat-square) | Interactive dependency graph showing `requires` and `blocks` chains | Reveals downstream blockers at a glance |
| ![PII](https://img.shields.io/badge/05-PII_MASKING-DC2626?style=flat-square) | Redacts sensitive user data & credentials before LLM processing | Keeps client briefs safe & compliant |
| ![PDF](https://img.shields.io/badge/06-AUDIT_PDF-059669?style=flat-square) | Generates **tamper-proof sign-off PDFs** with embedded hashes in-browser | Instant client approval with zero server storage |

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    A["📄 Client Brief / Chat / PDF"] --> B["🧹 NFKC Cleanup & Parser"]
    B --> C["🛡️ PII & Secret Masking"]
    C --> D["🧠 Layered LLM Pipeline\n(Groq → OpenAI → OpenRouter → Gemini)"]
    D --> E["📏 Gap Ontology & Vague Lexicon"]
    E --> F["🕸️ Impact Graph & A/B Questions"]
    F --> G["🔐 Client-Side Audit PDF + Hash"]
```

---

## 🔄 Workflow

```mermaid
sequenceDiagram
    actor User as 👤 Team / Client
    participant UI as 💻 ReqWise Frontend (React)
    participant API as ⚙️ FastAPI Backend
    participant LLM as 🧠 Multi-LLM Pipeline
    participant PDF as 🔐 In-Browser PDF Engine

    User->>UI: 1. Upload / paste brief, chat, or PDF
    UI->>API: 2. Send sanitized payload
    API->>API: 3. NFKC cleanup + PII & secret masking
    API->>LLM: 4. Layered extraction (Groq → OpenAI → OpenRouter → Gemini)
    LLM-->>API: 5. Quote-backed requirements + gaps + A/B questions
    API-->>UI: 6. Structured scope JSON + dependency graph
    User->>UI: 7. Answer 2–4 quick A/B questions & inspect Impact Graph
    UI->>PDF: 8. Generate SHA-hashed tamper-proof Audit PDF
    PDF-->>User: 9. Download client sign-off (Zero server storage)
```

| Step | Stage | Action |
| :--- | :--- | :--- |
| ![S1](https://img.shields.io/badge/STEP_1-INPUT-334155?style=flat-square) | **Ingest Brief** | Paste messy WhatsApp/email chats or upload a project brief PDF. |
| ![S2](https://img.shields.io/badge/STEP_2-PRIVACY-DC2626?style=flat-square) | **Clean & Mask** | Normalizes text (NFKC) and masks PII/credentials before AI processing. |
| ![S3](https://img.shields.io/badge/STEP_3-VERIFY-2563EB?style=flat-square) | **Extract & Cite** | Multi-LLM fallback extracts requirements tied to exact verbatim quotes. |
| ![S4](https://img.shields.io/badge/STEP_4-CLARIFY-7C3AED?style=flat-square) | **Resolve Gaps** | Flags vague language and serves **2–4 quick A/B questions** to lock scope. |
| ![S5](https://img.shields.io/badge/STEP_5-VISUALIZE-0891B2?style=flat-square) | **Inspect Graph** | Explore `requires` and `blocks` dependencies in the interactive Impact Graph. |
| ![S6](https://img.shields.io/badge/STEP_6-SIGN--OFF-059669?style=flat-square) | **Export Audit PDF** | Download a tamper-proof, hash-verified sign-off PDF directly in-browser. |

---

## 📈 Feasibility, Viability & Scalability

> [!IMPORTANT]
> **Built for real-world deployment**—lightweight, modular, and resilient against single-provider LLM outages.

### ![Feasibility](https://img.shields.io/badge/FEASIBILITY-HIGH-10B981?style=flat-square)
- **Proven Stack:** Built on FastAPI + React + Vite—fast to develop, maintain, and deploy on standard free/low-cost tiers (Render/Vercel).
- **Zero-Storage Privacy:** All Audit PDF generation and hashing happen client-side—no database overhead or sensitive brief retention.
- **Automated Testing:** Backed by offline `pytest` regression suites and GitHub Actions CI (`backend-ci.yml`).

### ![Viability](https://img.shields.io/badge/VIABILITY-STRONG-3B82F6?style=flat-square)
- **Low Operating Cost:** Layered LLM routing prioritizes fast, low-cost inference (e.g., Groq) with fallback providers only when needed.
- **Immediate Adoption:** Works with existing client workflows—paste WhatsApp chats, emails, or PDFs directly with minimal onboarding friction.

### ![Scalability](https://img.shields.io/badge/SCALABILITY-MODULAR-8B5CF6?style=flat-square)
- **Stateless Backend:** Horizontal scaling is straightforward because no user documents are stored on disk.
- **Multi-Provider Resilience:** Automatic fallback across Groq, OpenAI-compatible APIs, OpenRouter, and Gemini helps prevent downtime from rate limits.
- **Extensible Rules Engine:** Domain-specific gap ontologies and lexicons (FinTech, EdTech, SaaS, Govt tenders) can be plugged in without rewriting core logic.

---

## 🌍 Real-World Impact

> [!NOTE]
> **Who benefits immediately:**

- ![Devs](https://img.shields.io/badge/FREELANCERS_%26_AGENCIES-0F172A?style=flat-square) Helps prevent unpaid scope creep and speeds up client sign-offs.
- ![Students](https://img.shields.io/badge/HACKATHON_%26_STUDENT_TEAMS-1D4ED8?style=flat-square) Turns vague problem statements into structured, buildable specs in minutes.
- ![Enterprise](https://img.shields.io/badge/PRODUCT_%26_QA_TEAMS-047857?style=flat-square) Catches missing acceptance criteria and dependency blockers early in the sprint.
- ![Privacy](https://img.shields.io/badge/DATA_PRIVACY-B91C1C?style=flat-square) Built-in PII masking + zero server storage protects confidential client briefs.

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React, Vite, Tailwind CSS, Interactive Impact Graph, Client-side PDF & SHA Hashing |
| **Backend** | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| **AI Pipeline** | Groq, OpenAI-compatible API, OpenRouter, Gemini |
| **DevOps & QA** | Pytest, GitHub Actions CI, Strict `.env` Isolation |

---

## 🚀 Quick Start

```bash
# 1. Clone repo
git clone [https://github.com/priyanshu19032007/ReqWise.git](https://github.com/priyanshu19032007/ReqWise.git)
cd ReqWise

# 2. Setup Backend
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env            # Add your API keys inside backend/.env
uvicorn app.main:app --reload

# 3. Setup Frontend (new terminal)
cd ../ReqWise-main
npm install
npm run dev
```

> [!WARNING]
> **Security Reminder:** Do not commit `backend/.env` or real API keys. Add `GROQ_API_KEY`, `EXTRA_OPENAI_API_KEY`, `OPENROUTER_API_KEY`, and `GEMINI_API_KEY` directly in your hosting platform's **Environment Variables** settings.

---

## 👥 Team CodeX

Built for the **We Code Coders Hackathon**:

| Member | Role | Focus Area |
| :--- | :--- | :--- |
| **Priyanshu Barapatre** ([GitHub](https://github.com/priyanshu19032007)) | **Backend Designer** | FastAPI pipeline, layered LLM verification & API architecture |
| **Saksham** | **Frontend Designer** | UI/UX, React workspace & responsive dashboard design |
| **Shreyal** | **Graph Lead** | Interactive Impact Graph & dependency visualization |
| **Bhagyashree** | **Testing Lead** | Automated test suites, edge cases & QA verification |

---

<div align="center">
  <sub>If ReqWise helped you lock scope faster, drop a ⭐ on this repo!</sub>
</div>
