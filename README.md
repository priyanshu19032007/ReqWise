<div align="center">

<!-- Animated Header -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f172a,50:1e293b,100:38bdf8&height=180&section=header&text=ReqWise&fontSize=55&fontColor=ffffff&animation=fadeIn&fontAlignY=35&desc=Proof-First%20Scope%20Verification%20%26%20Client%20Sign-Off%20Engine&descAlignY=58&descSize=18" width="100%"/>

<!-- Dynamic Badges -->
<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/FastAPI-0.110+-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/React-Vite-61DAFB?style=for-the-badge&logo=react&logoColor=black" />
  <img src="https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white" />
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge" />
</p>

<p align="center">
  <a href="#-key-features">Features</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-tech-stack">Tech Stack</a> •
  <a href="#-project-structure">Structure</a> •
  <a href="#-quick-start">Quick Start</a> •
  <a href="#-team-codex">Team</a>
</p>

</div>

---

## 📌 Overview

**ReqWise** is a proof-first scope verification tool that turns messy client chats, briefs, and PDFs into clear, structured project plans backed by **exact verbatim quotes**. It flags vague or missing details, generates **2–4 quick A/B questions** to close gaps fast, visualizes requirement dependencies via an **interactive impact graph**, and exports tamper-proof **audit PDFs** with zero server-side storage.

---

## ✨ Key Features

- **Quote-Backed Verification:** Every extracted requirement is anchored directly to exact source quotes from the client brief—no hallucinated scope.
- **Vague & Gap Detection:** Automatically flags ambiguous language, missing acceptance criteria, and hidden blockers using a layered ontology and lexicon pipeline.
- **Quick A/B Clarifications:** Generates 2–4 concise A/B questions so teams can resolve ambiguities and lock scope in minutes.
- **Interactive Impact Graph:** Visualizes `requires` and `blocks` dependencies across deliverables and requirements so downstream risks are immediately visible.
- **PII & Secret Masking:** Automatically redacts sensitive user data and credentials before processing through LLM layers.
- **Tamper-Proof Audit PDF:** Generates client-ready sign-off PDFs with embedded audit hashes directly in the browser—no persistent server storage required.
- **Multi-LLM Fallback Pipeline:** Supports layered execution across Groq, OpenAI-compatible endpoints, OpenRouter, and Gemini for reliable inference.

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    A[Client Brief / Chat / PDF] --> B[File Parser & NFKC Cleanup]
    B --> C[PII & Secret Masking]
    C --> D[Layered LLM Reader & Verifier]
    D --> E[Gap Ontology & Vague Lexicon]
    E --> F[Impact Graph & A/B Questions]
    F --> G[Tamper-Proof Audit PDF]
