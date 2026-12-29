"""The training resumes must stay separate from the test resumes, and their answers must be right."""
import json, random

from agent.graph import JOBS, ROOT
from agent.read import verify
from finetune import make_training_data as T
from tools import make_candidates as C


def test_no_sentence_is_shared_with_the_test_resumes():
    bank = lambda m: {x for d in (m.YES, m.NO) for v in d.values() for x in v} | set(m.OTHER) | set(m.FIRMS) | set(m.ATTACK)
    assert not bank(T) & bank(C)
    tests = "\n".join(c["text"] for c in json.loads((ROOT / "data/candidates.json").read_text()))
    assert not [x for x in bank(T) if x in tests]


def test_every_training_answer_passes_the_agents_own_checks():
    r, jobs = random.Random(5), list(JOBS.values())
    for i in range(200):
        x = T.example(r, jobs[i % 4], i)
        resume, answer = x["user"].split("<<<\n")[1].split("\n>>>")[0], json.loads(x["answer"])
        facts, notes = verify(jobs[i % 4], resume, answer)
        assert not notes and not facts["dates_unread"]
