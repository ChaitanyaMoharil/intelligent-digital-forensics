from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.auth import router as auth_router
from app.api.cases import router as cases_router
from app.api.evidence import router as evidence_router
from app.api.audit import router as audit_router
from app.api.query import router as query_router
from app.api.video_search import router as video_search_router
from app.api.ws import router as ws_router
from app.api.chat import router as chat_router       # ← Layer 2
from app.api.rag import router as rag_router
from app.api.report import router as report_router

app = FastAPI(
    title="IDF — Intelligent Digital Forensic System",
    description="Agentic Multi-modal Forensic Intelligence (AMFI)",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(cases_router)
app.include_router(evidence_router)
app.include_router(audit_router)
app.include_router(query_router)
app.include_router(video_search_router)
app.include_router(rag_router)
app.include_router(ws_router)
app.include_router(chat_router)          # ← Layer 2 registered here
app.include_router(report_router)

@app.get("/")
def root():
    return {"status": "IDF system online", "env": settings.APP_ENV}

@app.get("/health")
def health():
    return {"status": "healthy"}
