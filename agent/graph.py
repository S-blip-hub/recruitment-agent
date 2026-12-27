"""The workflow as a LangGraph state machine.

    hide personal details > read > check the proof (ask again once if it fails) > decide > WAIT for the recruiter > schedule or reply

The run is saved to disk while it waits, so the recruiter can answer days later, even after a restart.
"""
import json
from datetime import date, datetime
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import schedule as S
from .decide import decide
from .llm import Model, ModelError
from .privacy import redact
from .read import read, verify

ROOT = Path(__file__).resolve().parents[1]
JOBS = {j["id"]: j for j in json.loads((ROOT / "data/jobs.json").read_text())}


class State(TypedDict, total=False):
    job: str
    name: str
    email: str
    resume: str
    today: str
    clean: str
    answer: dict
    facts: dict
    notes: list
    tries: int
    advice: dict
    failed: str
    decision: dict
    slots: list
    mail: str


def build(model: Model, calendar=lambda: ([], []), organiser="talent@example.com"):
    """`calendar` returns (busy periods, interviews already offered) at the moment it is called."""

    def hide(s: State):
        return {"clean": redact(s["resume"], s["name"]), "tries": 0, "failed": ""}

    def reading(s: State):
        try:
            return {"answer": read(model, JOBS[s["job"]], s["clean"], s.get("notes")), "tries": s["tries"] + 1}
        except ModelError as e:
            return {"failed": str(e), "tries": s["tries"] + 1}

    def checking(s: State):
        facts, notes = verify(JOBS[s["job"]], s["clean"], s["answer"])
        return {"facts": facts, "notes": notes}

    def advise(s: State):
        if s["failed"]:       # the model is down or keeps failing: a person reads this one
            return {"advice": {"choice": "review", "score": 0, "months": 0, "why": ["Could not be read automatically; please read the resume"]}}
        return {"advice": decide(JOBS[s["job"]], s["facts"], date.fromisoformat(s["today"]))}

    def wait(s: State):
        return {"decision": interrupt({"advice": s["advice"], "facts": s.get("facts")})}   # {"choice", "by", "reason"}

    def act(s: State):
        role = JOBS[s["job"]]["title"]
        if s["decision"]["choice"] != "interview":
            return {"slots": [], "mail": S.message("decline", s["name"], role)}
        busy, held = calendar()
        slots = S.free_slots(busy, datetime.combine(date.fromisoformat(s["today"]), S.DAY[1], S.ZONE), 3, held)
        return {"slots": [x.isoformat() for x in slots], "mail": S.message("interview", s["name"], role, slots)}

    g = StateGraph(State)
    for name, fn in [("hide", hide), ("read", reading), ("check", checking), ("advise", advise), ("wait", wait), ("act", act)]:
        g.add_node(name, fn)
    for a, b in [(START, "hide"), ("hide", "read"), ("advise", "wait"), ("wait", "act"), ("act", END)]:
        g.add_edge(a, b)
    g.add_conditional_edges("read", lambda s: "advise" if s["failed"] else "check", ["advise", "check"])
    g.add_conditional_edges("check", lambda s: "read" if s["notes"] and s["tries"] < 2 else "advise", ["read", "advise"])
    return g
