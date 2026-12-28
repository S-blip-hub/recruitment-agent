"""The API and the web page. Run: uvicorn agent.app:app   then open http://127.0.0.1:8000

Set LLM_BASE_URL and LLM_MODEL (and LLM_API_KEY for a hosted service). This demo has no sign-in: put it behind one before using real resumes.
"""
import io, json, sqlite3, threading, uuid
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from pydantic import BaseModel, Field

from . import schedule as S
from .decide import ORDER
from .graph import JOBS, ROOT, build
from .llm import Model


class Decision(BaseModel):
    choice: Literal["interview", "decline"]
    by: str = Field(min_length=2, max_length=60)
    reason: str = Field(default="", max_length=300)


def text_of(name: str, raw: bytes) -> str:
    if name.lower().endswith(".pdf"):
        from pypdf import PdfReader
        return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(raw)).pages)
    return raw.decode("utf-8", "replace")


def create_app(model=None, folder: Path = ROOT / "runs", today=date.today) -> FastAPI:
    folder.mkdir(exist_ok=True)
    app, lock = FastAPI(title="Recruitment Agent"), threading.Lock()
    db = sqlite3.connect(folder / "app.db", check_same_thread=False); db.row_factory = sqlite3.Row
    db.executescript("""CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY, job TEXT, name TEXT, email TEXT, added TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, candidate TEXT, at TEXT, advice TEXT, choice TEXT, by TEXT, reason TEXT);
        CREATE TABLE IF NOT EXISTS held(start TEXT, candidate TEXT);""")

    def calendar():
        f = folder / "calendar.ics"
        return S.busy_from_ics(f.read_text()) if f.exists() else [], [datetime.fromisoformat(r["start"]) for r in db.execute("SELECT start FROM held")]
    graph = build(model or Model(), calendar).compile(checkpointer=SqliteSaver(sqlite3.connect(folder / "runs.db", check_same_thread=False)))
    cfg = lambda cid: {"configurable": {"thread_id": cid}}

    def row(cid):
        r = db.execute("SELECT * FROM candidates WHERE id=?", (cid,)).fetchone()
        if not r:
            raise HTTPException(404, "No such candidate")
        return r

    def view(r):
        v = graph.get_state(cfg(r["id"])).values
        return {"id": r["id"], "job": r["job"], "name": r["name"], **{k: v.get(k) for k in ("clean", "facts", "advice", "decision", "slots", "mail")}}

    @app.get("/api/jobs")
    def jobs():
        return list(JOBS.values())

    @app.post("/api/jobs/{job}/candidates", status_code=201)
    def add(job: str, name: str = Form(min_length=2, max_length=80), email: str = Form(pattern=r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$"), resume: UploadFile = File()):
        if job not in JOBS:
            raise HTTPException(404, "No such job")
        raw = resume.file.read(2_000_001)
        if len(raw) > 2_000_000:
            raise HTTPException(413, "The file is over 2 MB")
        try:
            text = text_of(resume.filename or "", raw).strip()
        except Exception:
            raise HTTPException(422, "The file could not be opened") from None
        if len(text) < 80:
            raise HTTPException(422, "No text found; a scanned resume needs to be typed or run through OCR first")
        cid = uuid.uuid4().hex[:8]
        with lock:
            db.execute("INSERT INTO candidates VALUES(?,?,?,?,?)", (cid, job, name, email, datetime.now().isoformat(timespec="seconds"))); db.commit()
        graph.invoke({"job": job, "name": name, "email": email, "resume": text, "today": today().isoformat()}, cfg(cid))
        return view(row(cid))

    @app.get("/api/jobs/{job}/candidates")
    def listing(job: str):
        return sorted((view(r) for r in db.execute("SELECT * FROM candidates WHERE job=?", (job,)).fetchall()), key=lambda c: (ORDER[c["advice"]["choice"]], -c["advice"]["score"]))

    @app.post("/api/candidates/{cid}/decision")
    def choose(cid: str, d: Decision):
        row(cid)
        with lock:
            state = graph.get_state(cfg(cid))
            if not state.next:
                raise HTTPException(409, "This candidate already has a decision")
            advice = state.values["advice"]["choice"]
            if advice != "review" and d.choice != advice and not d.reason.strip():
                raise HTTPException(422, f"The recommendation was '{advice}'. Please say why you decided differently")
            graph.invoke(Command(resume=d.model_dump()), cfg(cid))
            out = view(row(cid))
            db.executemany("INSERT INTO held VALUES(?,?)", [(s, cid) for s in out["slots"]])
            db.execute("INSERT INTO audit(candidate,at,advice,choice,by,reason) VALUES(?,?,?,?,?,?)", (cid, datetime.now().isoformat(timespec="seconds"), advice, d.choice, d.by, d.reason)); db.commit()
        return out

    @app.get("/api/candidates/{cid}/invite")
    def ics(cid: str, slot: int = 0):
        r = row(cid); slots = view(r)["slots"] or []
        if not 0 <= slot < len(slots):
            raise HTTPException(404, "No such slot")
        text = S.invite(f"Interview: {JOBS[r['job']]['title']}", datetime.fromisoformat(slots[slot]), r["email"], "talent@example.com")
        return Response(text, media_type="text/calendar", headers={"Content-Disposition": f'attachment; filename="interview-{cid}.ics"'})

    @app.delete("/api/candidates/{cid}", status_code=204)
    def forget(cid: str):
        """Erase a candidate on request. The audit line stays, without a name in it."""
        row(cid)
        with lock:
            graph.checkpointer.delete_thread(cid)
            db.execute("DELETE FROM candidates WHERE id=?", (cid,)); db.execute("DELETE FROM held WHERE candidate=?", (cid,)); db.commit()

    @app.get("/api/audit")
    def audit():
        return [dict(r) for r in db.execute("SELECT * FROM audit ORDER BY id DESC")]

    app.mount("/", StaticFiles(directory=ROOT / "docs", html=True))
    return app


def __getattr__(name):      # uvicorn agent.app:app builds the app only when it is asked for
    if name == "app":
        return create_app()
    raise AttributeError(name)
