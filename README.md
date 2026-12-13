# 5 PM Decision — AI-Powered Decision Intelligence

**Turn scattered business information into clear, evidence-backed decisions.**

WorkElate is an AI-powered decision intelligence platform designed to help teams understand complex business situations, identify risks, trace decisions back to their supporting evidence, and determine the right next action.

Instead of simply summarising emails, documents, tasks and approvals, WorkElate brings relevant information together into a time-aware decision workspace.

---

## The Problem

Business-critical decisions are often scattered across emails, agreements, documents, conversations, approvals and task-management systems.

This creates challenges for decision-makers:

- Important information is distributed across multiple sources.
- Different versions of agreements and commercial terms can cause confusion.
- Approval status and ownership are not always clear.
- Critical deadlines can be missed.
- Teams struggle to understand why a particular decision was reached.
- Repeated follow-ups can create unnecessary noise.

WorkElate addresses these challenges by connecting business context, evidence, timelines and decision reasoning in one place.

---

## Key Features

### 1. Decision Intelligence Engine
A deterministic engine that analyses business records and generates structured decision outputs based on available evidence, policies, approvals and timelines.

### 2. Dynamic Timeline
Explore business decisions at different points in time. The timeline supports predefined demo checkpoints and dynamically generated checkpoints based on relevant task and event timestamps.

### 3. Evidence Explorer
Explore the underlying records supporting a decision, including relevant documents, emails, approvals and task information.

### 4. Decision Trace
Understand how the system reached a particular conclusion through structured reasoning steps and supporting evidence.

### 5. What Changed?
Compare consecutive decision snapshots to understand what changed, which new information became available and how the decision was affected.

### 6. Chief AI — Gemini-Powered Assistant
An AI explanation layer powered by Google Gemini 2.5 Flash.

Users can ask questions about the current business situation and receive contextual explanations with supporting evidence references and suggested next actions.

**AI architecture principle:** The deterministic decision engine remains the source of truth. Gemini explains the engine's output; it does not independently determine financial values, approvals or evidence.

### 7. Reminder Safety and Idempotency
The system supports reminder preparation and duplicate-prevention logic. Replaying the same scenario should not generate duplicate reminder records.

The hackathon workflow prepares reminders and drafts only. It does not send emails or external communications.

---

## Architecture

```mermaid
flowchart TD
    A["Business Data<br/>Emails · Documents · Tasks · Approvals"] --> B["FastAPI Backend"]
    B --> C["Deterministic Decision Engine"]
    C --> D["Decision Intelligence Layer"]
    D --> E["Timeline · Evidence · Decision Trace"]
    D --> F["AI Context Builder"]
    F --> G["Gemini 2.5 Flash"]
    E --> H["React Frontend"]
    G --> H
    H --> I["Decision Workspace"]
```

### Architecture Principles

- Deterministic business logic for reliable decision-making.
- Evidence-backed outputs for transparency and traceability.
- Time-aware evaluation to prevent future information from influencing past decisions.
- Gemini as an optional explanation layer.
- Backend-controlled context rather than trusting frontend-supplied financial or approval information.
- Safe handling of reminders and external communications.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| AI | Google Gemini 2.5 Flash |
| API | REST |
| Data Processing | Python-based deterministic decision engine |
| Development | Git, GitHub |

---

## Project Structure

```text
workelate/
│
├── w_backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── intelligence.py
│   │   ├── timeline.py
│   │   └── ...
│   ├── .env.example
│   └── ...
│
├── w_frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── ...
│
├── Renewal/
│   ├── data/
│   ├── check.py
│   └── ...
│
├── .gitignore
└── README.md
```

---

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js and npm
- Git
- Google Gemini API key (optional, for AI explanations)

### 1. Clone the Repository

```bash
git clone https://github.com/midbench/workelate-decision-intelligence.git

cd workelate-decision-intelligence
```

### 2. Backend Setup

```bash
cd w_backend

python3 -m venv .venv

source .venv/bin/activate
```

Install the backend dependencies using the dependency file included in the backend directory.

Configure environment variables:

```bash
cp .env.example .env
```

Add your Gemini API key to `w_backend/.env`:

```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.5-flash
```

Never commit your actual API key.

Start the backend:

```bash
PYTHONPATH=. uvicorn app.main:app --reload --port 8000
```

Backend API:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

### 3. Frontend Setup

Open another terminal:

```bash
cd w_frontend

npm install
```

Configure the frontend environment according to the provided environment example:

```env
VITE_API_BASE_URL=/api
VITE_USE_MOCK_API=false
```

Start the development server:

```bash
npm run dev
```

Open the local URL displayed by Vite in your terminal.

---

## AI Assistant

Chief AI uses the current decision context generated by the backend.

Its workflow:

1. The deterministic engine evaluates the available business records.
2. The AI context builder prepares relevant decision information.
3. Gemini receives the contextual information and user question.
4. Chief AI generates an explanation and suggested next action.
5. Supporting evidence references are returned alongside the answer.

The AI layer is optional. Core decision evaluation does not depend on Gemini being available.

---

## Design Philosophy

WorkElate is built around five principles:

**Accuracy** — Decisions should be grounded in available business records.

**Transparency** — Every important conclusion should be explainable.

**Time Awareness** — Decisions must reflect what was known at the relevant point in time.

**Human Control** — AI should assist decision-makers, not silently take business-critical actions.

**Reliability** — Repeated processing should not create duplicate actions or inconsistent results.

---

## Project Status

WorkElate includes a working decision intelligence implementation with a React frontend, FastAPI backend, deterministic decision engine, dynamic timeline, evidence exploration, decision trace and optional Gemini-powered explanations.

The repository is intended for demonstration and further development.

---

## Future Scope

- Persistent organisational memory across business sessions.
- Integrations with email, calendars and enterprise collaboration platforms.
- Advanced semantic search across business documents.
- More sophisticated organisational relationship mapping.
- Configurable approval workflows.
- Enterprise-grade authentication, access control and audit capabilities.

---

## Security

- Keep API keys and credentials in backend environment variables.
- Never expose Gemini API keys in frontend code.
- Do not commit `.env` files.
- Validate evidence and business context on the backend.
- Keep external actions behind appropriate approval controls.

---

## Author

**Deepak Kumar**

GitHub: [@midbench](https://github.com/midbench)

---

*WorkElate — From business information to better decisions.*
