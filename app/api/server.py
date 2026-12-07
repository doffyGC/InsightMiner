"""
HTTP API for the web dashboard.

    uvicorn app.api.server:app --reload

Datasets live in memory for the life of the process (local use only, like the CLI).
"""
import json
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.api.checkin import check_in
from app.api.dashboard import Session, build_dashboard
from app.api.samples import BY_KEY, sample_list, sample_path
from app.api.summary import profile_context, template_summary, write_summary
from app.semantic import infer_semantics
from app.services.loaders import SUPPORTED, load_table

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_SESSIONS = 20

app = FastAPI(title="InsightMiner")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])

sessions: dict[str, Session] = {}
sample_sessions: dict[tuple[str, bool], str] = {}  # (sample, llm) -> session id: analyze each once
summaries: dict[tuple, dict] = {}  # (session, filters, lang, llm) -> summary: the LLM is slow and costs tokens


class DashboardRequest(BaseModel):
    filters: dict[str, list[str]] = {}
    lang: str = "pt"
    profile: dict | None = None  # the check-in answers: role, goal, focus, question


class SummaryRequest(DashboardRequest):
    llm: bool = True  # False: the summary assembled from the findings, instantly and offline


def remember(session: Session) -> str:
    while len(sessions) >= MAX_SESSIONS:
        oldest = next(iter(sessions))
        sessions.pop(oldest)
        for key, sid in list(sample_sessions.items()):
            if sid == oldest:
                sample_sessions.pop(key)
    sid = uuid.uuid4().hex[:12]
    sessions[sid] = session
    return sid


def analyze(path: str, name: str, source: str, llm: bool, lang: str, description=None) -> Session:
    loaded = load_table(path)
    df = loaded.df
    if df.empty or df.shape[1] == 0:
        raise HTTPException(422, "empty file")
    semantics = infer_semantics(df, language=lang, use_llm=llm)
    return Session(name, df, semantics, source, description or {}, loaded.info())


@app.get("/api/samples")
def samples(lang: str = "pt"):
    return sample_list(lang)


@app.post("/api/samples/{key}")
def open_sample(key: str, lang: str = "pt", llm: bool = Query(False)):
    if key not in BY_KEY:
        raise HTTPException(404, "unknown sample")
    if (key, llm) in sample_sessions and sample_sessions[(key, llm)] in sessions:
        return {"id": sample_sessions[(key, llm)]}
    s = BY_KEY[key]
    session = analyze(str(sample_path(key)), s.pt if lang == "pt" else s.en, "sample", llm, lang,
                      {"pt": s.about_pt, "en": s.about_en})
    sid = remember(session)
    sample_sessions[(key, llm)] = sid
    return {"id": sid}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...), lang: str = "pt", llm: bool = Query(False)):
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "file too large")
    if not content.strip():
        raise HTTPException(422, "empty file")
    suffix = Path(file.filename or "dataset.csv").suffix.lower() or ".csv"
    if suffix not in SUPPORTED:
        raise HTTPException(415, f"unsupported file type '{suffix}'; use CSV, Excel (.xlsx), Parquet or JSON")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"upload{suffix}"
        path.write_bytes(content)
        try:
            session = analyze(str(path), Path(file.filename or "dataset.csv").stem, "upload", llm, lang)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(422, f"could not read the file: {e}"[:300])
    return {"id": remember(session)}


def language(lang: str) -> str:
    return lang if lang in ("pt", "en") else "pt"


@app.post("/api/dashboard/{sid}")
def dashboard(sid: str, request: DashboardRequest):
    if sid not in sessions:
        raise HTTPException(404, "dataset not found; open it again")
    return build_dashboard(sessions[sid], request.filters, language(request.lang), request.profile)


class CheckInRequest(BaseModel):
    role: str = "other"
    goal: str = "overview"
    focus: list[str] = []
    question: str = ""
    llm: bool = True  # read the question with the LLM (falls back to word matching)


@app.post("/api/checkin/{sid}")
def checkin(sid: str, request: CheckInRequest):
    """Validates the answers and reads the question once; the page sends the result back as `profile`."""
    if sid not in sessions:
        raise HTTPException(404, "dataset not found; open it again")
    return check_in(sessions[sid], request.model_dump(exclude={"llm"}), llm=request.llm)


@app.post("/api/summary/{sid}")
def summary(sid: str, request: SummaryRequest):
    """Runs in a worker thread (a plain def), so a slow LLM call doesn't block the dashboard."""
    if sid not in sessions:
        raise HTTPException(404, "dataset not found; open it again")
    filters = {k: sorted(v) for k, v in request.filters.items() if v}
    data = build_dashboard(sessions[sid], filters, language(request.lang), request.profile)
    reader = json.dumps(data["profile"], sort_keys=True)
    key = (sid, tuple(sorted((k, tuple(v)) for k, v in filters.items())), language(request.lang), request.llm, reader)
    if key not in summaries:
        result = write_summary(data, profile_context(data)) if request.llm else template_summary(data)
        if result.source == "template" and request.llm:
            return result.to_dict()  # the LLM failed: try again next time instead of caching the fallback
        summaries[key] = result.to_dict()
    return summaries[key]
