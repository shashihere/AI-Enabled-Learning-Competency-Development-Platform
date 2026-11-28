# AI-Enabled Learning & Competency Development Platform

Simple full-stack assignment project built with **Django + SQLite + React + Tailwind CSS + Hugging Face Free LLM (`meta-llama/Llama-3.1-8B-Instruct`)**.

## Core Features
- **Competency Gap Analysis**: Role-based targets, baseline assessment, and deterministic gap scoring.
- **Personalized Learning & Certificate Verification**: Gap-based course recommendations, learning paths, certificate upload + Admin approval, and an iGOT Karmayogi catalog/sync adapter.
- **AI Quiz & MCQ Generator**: Upload PDF, DOCX, or TXT materials, extract topics & chunks (TF-IDF RAG), and generate validated MCQs via Hugging Face (with automatic offline fallback).

## Run Locally

### 1. Backend (`http://127.0.0.1:8000`)
```bash
cd backend
source venv/bin/activate
python manage.py migrate
python manage.py seed_platform
python manage.py runserver 127.0.0.1:8000
```
Set `HF_TOKEN` in `backend/.env` to enable live Hugging Face Inference API generation.

### 2. Frontend (`http://127.0.0.1:5173`)
```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

## Demo Logins (`Password@123`)
- **Employee**: `employee` (or `employee2`)
- **Admin**: `admin`
