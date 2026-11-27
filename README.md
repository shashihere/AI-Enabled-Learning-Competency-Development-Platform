# AI-Enabled Learning & Competency Development Platform (India's Official Statistical System)

Full-stack Django + SQLite + React + Tailwind CSS platform featuring:
1. **AI Competency Gap Analysis** — Role-based proficiency targets, baseline assessments, and deterministic scoring (`S_c`, `G_c`).
2. **Personalized Learning Recommendations & iGOT Karmayogi Explorer** — Multi-factor recommendation scoring (`R = 0.40G + 0.25C + 0.15D + 0.10P + 0.10H`), personalized learning paths, and a sample iGOT Karmayogi catalog adapter.
3. **AI Quiz & MCQ Generator (Hugging Face Free LLM + RAG)** — Upload PDF, DOCX, or TXT training materials, extract and chunk text, retrieve relevant passages, and generate validated MCQs, True/False, and Fill-in-the-blank items via Hugging Face's free Inference API (`huggingface_hub`), local `transformers`, or Ollama, with a grounded offline fallback when no token is configured.

## Quick Start

### 1. Backend (Django + SQLite + Hugging Face)
```bash
cd backend
source venv/bin/activate
python manage.py migrate
python manage.py seed_platform
python manage.py runserver
```

To enable live Hugging Face free LLM generation, edit `backend/.env` and set a free token from https://huggingface.co/settings/tokens:
```env
AI_PROVIDER=huggingface
HF_TOKEN=hf_your_free_token_here
HF_MODEL=meta-llama/Llama-3.1-8B-Instruct
```
*(If `HF_TOKEN` is left blank, the platform automatically uses a deterministic document-grounded question & topic generator so demos and tests work offline.)*

### 2. Frontend (React + Vite + Tailwind CSS + Recharts)
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173`.

## Demo Credentials (`Password@123` for all accounts)
- **Employee (Statistical Officer)**: `employee`
- **Employee (Data Analyst)**: `employee2`
- **Admin**: `admin`
