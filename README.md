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
