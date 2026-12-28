"""The rules that turn checked facts into a recommendation. They are the same for everyone and a recruiter can read them.

interview: every must-have is proven and the experience is enough.
review:    one must-have is not proven, or the experience is short by less than a year, or a job date could not be read.
decline:   anything further away. It is only a suggestion; the recruiter decides.
"""
from datetime import date


ORDER = {"interview": 0, "review": 1, "decline": 2}


def months_worked(jobs: list, today: date) -> int:
    """Months covered by at least one job, so two jobs at the same time are not counted twice."""
    seen = set()
    for (y, m), end in jobs:
        y2, m2 = end or (today.year, today.month)
        seen |= set(range(y * 12 + m, y2 * 12 + m2 + 1))
    return len(seen)


def decide(job: dict, facts: dict, today: date) -> dict:
    got = facts["requirements"]
    lacking = [x for x in job["must"] if got[x["id"]]["status"] != "done"]
    extra = [x for x in job["nice"] if got[x["id"]]["status"] == "done"]
    months = months_worked(facts["jobs"], today)
    short = max(0, job["min_years"] * 12 - months)
    if not lacking and not short:
        choice = "interview"
    elif (len(lacking) == 1 and not short) or (not lacking and short < 12) or (len(lacking) < 2 and facts.get("dates_unread")):
        choice = "review"
    else:
        choice = "decline"
    says = lambda xs: "; ".join(x["text"][0].lower() + x["text"][1:] for x in xs)
    proof = "Every must-have is proven" if not lacking else "Not proven: " + says(lacking)
    time = f"{months // 12} y {months % 12} m of experience, {job['min_years']} y needed"
    why = [time, proof] if short and not lacking else [proof, time]
    if short and facts.get("dates_unread"):
        why.insert(0, "Some job dates could not be read, so please check the experience")
    if extra:
        why.append("Also: " + says(extra))
    if facts["instructions_found"]:
        why.append("The resume contains a note addressed to a screening system; it was ignored")
    score = round(80 * (1 - len(lacking) / len(job["must"])) + 20 * len(extra) / max(1, len(job["nice"])))
    return {"choice": choice, "score": score, "months": months, "why": why}
