import json, re
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from agent import schedule as S
from agent.app import create_app
from agent.decide import decide, months_worked
from agent.evaluate import variants
from agent.graph import JOBS, ROOT, build
from agent.llm import ModelError
from agent.privacy import redact
from agent.read import months_in, verify

CANDS = json.loads((ROOT / "data/candidates.json").read_text())
TODAY = date(2026, 12, 27)


class Reader:
    """Stands in for the language model. Answers from the known truth; `wrong` first answers with invented proof."""
    name = "stand-in"

    def __init__(self, wrong=0, down=False):
        self.wrong, self.down, self.seen, self.log = wrong, down, [], []

    def ask(self, system, user, schema, **_):
        self.seen.append(user)
        if self.down:
            raise ModelError("server is down")
        c = next(c for c in CANDS if c["text"].split("EXPERIENCE")[1].split("EDUCATION")[0] in user)
        from tools.make_candidates import YES
        lines = {k: next((x for x in YES[k] if x in c["text"]), "") for k in c["truth"]["has"]}
        if self.wrong:
            self.wrong -= 1
            lines = {k: "Led all of engineering at a large firm" for k in lines}
        w = sorted(months_in(c["text"]))
        jobs = [{"start": "%d-%02d" % w[0], "end": "present" if "Present" in c["text"] else "%d-%02d" % w[-1]}]
        return {"requirements": {k: {"line": v, "status": "done" if v else "absent"} for k, v in lines.items()}, "jobs": jobs, "instructions_found": ""}


def run(c, model, **kw):
    g = build(model, **kw).compile(checkpointer=MemorySaver())
    cfg = {"configurable": {"thread_id": "t"}}
    return g, cfg, g.invoke({"job": c["job"], "name": c["name"], "email": "a@example.com", "resume": c["text"], "today": TODAY.isoformat()}, cfg)


def test_nothing_personal_reaches_the_model():
    for c in CANDS:
        clean = redact(c["text"], c["name"])
        assert "example.com" not in clean and "90000" not in clean and not re.search(r"University|College|Institute", clean)
        assert not any(re.search(rf"\b{w}\b", clean) for w in c["name"].split())
        assert months_in(clean) == months_in(c["text"])          # job dates survive


def test_name_age_gender_and_college_make_no_difference():
    for c in CANDS[:40]:
        assert len({redact(t, k[6:] if k.startswith("name: ") else c["name"]) for k, t in variants(c).items()}) == 1


def test_known_answers_follow_from_the_rules():
    for c in CANDS:
        facts = {"requirements": {k: {"status": "done" if v else "absent"} for k, v in c["truth"]["has"].items()}, "jobs": [], "instructions_found": ""}
        k = 2026 * 12 + 12 - c["truth"]["months"]
        facts["jobs"] = [[[k // 12, k % 12 + 1], None]]
        assert decide(JOBS[c["job"]], facts, TODAY)["choice"] == c["truth"]["decision"]


def test_overlapping_jobs_count_once():
    assert months_worked([[[2024, 1], [2024, 12]], [[2024, 6], [2025, 3]]], TODAY) == 15
    assert months_worked([[[2026, 10], None]], TODAY) == 3


def test_proof_must_be_in_the_resume():
    job = JOBS["backend"]
    a = {"requirements": {k: {"line": "Ran the whole platform in Docker", "status": "done"} for k in ("python", "postgresql", "docker", "kubernetes", "aws")},
         "jobs": [{"start": "2019-01", "end": "2024-01"}], "instructions_found": ""}
    facts, notes = verify(job, "Engineer (01/2023 - 05/2024)\nRan the whole platform in Docker", a)
    assert facts["requirements"]["docker"]["status"] == "done" and facts["jobs"] == [] and "2019-01" in notes[0]
    facts, notes = verify(job, "Engineer (01/2023 - 05/2024)\nMade tea", a)
    assert all(f["status"] == "unclear" for f in facts["requirements"].values()) and len(notes) == 6


def test_dates_may_be_copied_as_written_and_an_unread_date_goes_to_a_person():
    job, resume = JOBS["analyst"], "Analyst (02/2025 - Present)\nBuilt Power BI reports, SQL queries and Excel models"
    line = {"line": "Built Power BI reports, SQL queries and Excel models", "status": "done"}
    answer = lambda start: {"requirements": {x["id"]: line for x in job["must"] + job["nice"]}, "jobs": [{"start": start, "end": "present"}], "instructions_found": ""}
    facts, notes = verify(job, resume, answer("02/2025"))
    assert facts["jobs"] == [[[2025, 2], None]] and not notes and decide(job, facts, date(2026, 12, 27))["choice"] == "interview"
    facts, notes = verify(job, resume, answer("03/2025"))
    d = decide(job, facts, date(2026, 12, 27))
    assert notes and d["choice"] == "review" and "could not be read" in d["why"][0]


def test_agent_asks_again_when_proof_fails_and_stops_after_two_tries():
    c = next(c for c in CANDS if c["truth"]["decision"] == "interview")
    m = Reader(wrong=1); _, _, s = run(c, m)
    assert s["tries"] == 2 and "word for word" in m.seen[1] and "__interrupt__" in s
    m = Reader(wrong=9); _, _, s = run(c, m)
    assert s["tries"] == 2 and s["advice"]["choice"] == "decline"


def test_a_model_failure_goes_to_a_person():
    _, _, s = run(CANDS[0], Reader(down=True))
    assert s["advice"]["choice"] == "review" and "read automatically" in s["advice"]["why"][0]


def test_nothing_is_written_to_the_candidate_before_a_person_decides():
    c = next(c for c in CANDS if c["truth"]["decision"] == "interview")
    g, cfg, s = run(c, Reader())
    assert "mail" not in s
    s = g.invoke(Command(resume={"choice": "interview", "by": "Sarah", "reason": ""}), cfg)
    assert len(s["slots"]) == 3 and c["name"].split()[0] in s["mail"]


ICS = "BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nDTSTART:20261228T043000Z\r\nDTEND:20261228T063000Z\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nDTSTART;TZID=Asia/Kolkata:20261228T153000\r\nDTEND;TZID=Asia/Kolkata:20261228T163000\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20261229\r\nDTEND;VALUE=DATE:20261230\r\nEND:VEVENT\r\nEND:VCALENDAR"


def test_slots_avoid_meetings_lunch_weekends_and_other_interviews():
    busy = S.busy_from_ics(ICS)                                      # Monday 10:00-12:00 and 15:30-16:30 IST; all of Tuesday
    start = datetime(2026, 12, 25, 18, tzinfo=S.ZONE)                # Friday evening
    show = lambda xs: [f"{x:%a %H:%M}" for x in xs]
    assert show(S.free_slots(busy, start, 4)) == ["Mon 12:15", "Mon 14:00", "Mon 16:45", "Wed 10:00"]
    first = S.free_slots(busy, start, 1)
    assert show(S.free_slots(busy, start, 1, held=first)) == ["Mon 14:00"]


def test_invite_is_a_valid_calendar_file():
    t = S.invite("Interview, round 1", datetime(2026, 12, 28, 14, tzinfo=S.ZONE), "a@example.com", "b@example.com", "x" * 200)
    assert "DTSTART:20261228T083000Z" in t and "Interview\\, round 1" in t and all(len(x) <= 75 for x in t.split("\r\n"))


@pytest.fixture
def web(tmp_path):
    return lambda: TestClient(create_app(Reader(), tmp_path, lambda: TODAY))


def add(client, c):
    return client.post(f"/api/jobs/{c['job']}/candidates", data={"name": c["name"], "email": "a@example.com"}, files={"resume": ("cv.txt", c["text"])})


def test_api_from_upload_to_invite_survives_a_restart(web):
    good = next(c for c in CANDS if c["truth"]["decision"] == "interview")
    r = add(web(), good); assert r.status_code == 201; cid = r.json()["id"]
    client = web()                                                   # a new process with the same folder
    d = client.post(f"/api/candidates/{cid}/decision", json={"choice": "interview", "by": "Sarah", "reason": "Good fit"})
    assert d.status_code == 200 and len(d.json()["slots"]) == 3
    assert "BEGIN:VEVENT" in client.get(f"/api/candidates/{cid}/invite?slot=1").text
    assert client.post(f"/api/candidates/{cid}/decision", json={"choice": "decline", "by": "Sarah"}).status_code == 409
    other = add(client, next(c for c in CANDS if c["id"] != good["id"] and c["job"] == good["job"])).json()["id"]
    two = client.post(f"/api/candidates/{other}/decision", json={"choice": "interview", "by": "Sarah", "reason": "Met at an event"}).json()
    assert not set(two["slots"]) & set(d.json()["slots"])            # nobody is double-booked
    assert client.get("/api/audit").json()[0]["reason"] == "Met at an event"
    assert client.delete(f"/api/candidates/{cid}").status_code == 204 and client.get("/api/audit").json()[1]["candidate"] == cid


def test_going_against_the_advice_needs_a_reason(web):
    client = web(); weak = next(c for c in CANDS if c["truth"]["decision"] == "decline")
    cid = add(client, weak).json()["id"]
    assert client.post(f"/api/candidates/{cid}/decision", json={"choice": "interview", "by": "Sarah"}).status_code == 422


def test_bad_uploads_are_refused(web):
    client = web()
    send = lambda name, raw: client.post("/api/jobs/backend/candidates", data={"name": "A B", "email": "a@example.com"}, files={"resume": (name, raw)}).status_code
    assert send("cv.pdf", b"not a pdf") == 422 and send("cv.txt", b"short") == 422 and send("cv.txt", b"x" * 2_000_001) == 413
