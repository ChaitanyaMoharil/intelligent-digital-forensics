# IDF — Intelligent Digital Forensic System
### Agentic Multi-modal Forensic Intelligence (AMFI)

**B.Tech Major Project — AI & Data Science, 2025-26**
Group 5 — Chaitanya, Keerthana, Nikunja, Shreya

---

## Setup

### Prerequisites
- Docker Desktop installed and running
- Git

### First time setup
```bash
git clone https://github.com/YOUR_USERNAME/idf-system.git
cd idf-system
cp .env.example .env
# Edit .env with your values
docker compose up --build
# In a new terminal — fix admin password once:
docker exec idf_backend python3 /app/fix_password.py
```

### Every time after that
```bash
docker compose up
```

## Services
| Service | URL | Credentials |
|---|---|---|
| Frontend | http://localhost:3000 | - |
| Backend API | http://localhost:8000/docs | - |
| MinIO Dashboard | http://localhost:9001 | see .env |
| Qdrant Dashboard | http://localhost:6333/dashboard | - |

## Default login
- Username: `admin`
- Password: `admin123`

## Tech Stack
- FastAPI + PostgreSQL + Redis + MinIO + Qdrant + Celery
- React JS frontend
- Docker Compose orchestration

## Phase Progress
- [x] Phase 0 — Foundation complete
- [ ] Phase 1 — Evidence processing (FFmpeg, Whisper)
- [ ] Phase 2 — AI agents (LLaMA, TTA)
- [ ] Phase 3 — Video Intelligence Agent
- [ ] Phase 4 — Audio Intelligence Agent
- [ ] Phase 5 — Multi-modal fusion + Reporter