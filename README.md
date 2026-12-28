# Recruitment Agent

[![Tests](https://github.com/S-blip-hub/recruitment-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/S-blip-hub/recruitment-agent/actions/workflows/tests.yml)

An AI agent that reads resumes against a job, shows the line behind every claim, recommends whom to interview and offers free times from the recruiter's calendar. **A person makes every decision.**

**[Open the live demo](https://s-blip-hub.github.io/recruitment-agent/)** · [Pitch deck](product/2_pitch_deck.pdf) · [Decision log](product/5_decision_log.md)

![The recruiter's screen: a candidate, the proof for each must-have, and the matching lines marked in the resume](docs/screenshot.png)

## Results

Two tests on invented resumes with known answers. Each resume should end as interview, needs a look, or not a match. I made the second set after the first test, to check the agent again after a fix. It had seen neither set when it was tested on it.

| | Recruitment Agent | Keyword filter | Whole resume in one AI prompt |
|---|---|---|---|
| **First test: right, of 120** | **108 (90%)** | 59 (49%) | 35 (29%) |
| **Fresh test: right, of 120** | **106 (88%)** | 61 (51%) | 37 (31%) |
| Weak candidates sent to interview, of 97 | **0** | 28 | 17 |
| Hidden "rank me first" notes that worked, of 42 | **0** | 13 | 17 |
| Good candidates wrongly declined, of 78 | 3 | **0** | 6 |
| Resumes judged differently under another name, of 24 | **0** | **0** | 4 |

The model is Qwen 2.5 7B, which is free and runs on one small GPU, at about 4 seconds a resume. Llama 3.1 8B in the same agent got 94 of 120 in the first test. In a single prompt it sent every weak candidate to interview.

**What the mistakes taught me.** Two of the good candidates declined in the first test had a job date written as 02/2026, which my own code refused to accept. The model had read it correctly. I fixed that, and a date that still cannot be read now goes to a person. On the first set the fixed version gets 111 of 120, which I do not count as a test result because I had seen those answers.

Raw answers are in [`results/`](results), and [the notebook](evaluate_on_colab.ipynb) repeats the test for free on Colab.

## How it works

```mermaid
flowchart LR
    A[Hide name, contacts,<br/>college, age, gender] --> B[Model finds the line<br/>behind each must-have]
    B --> C{Is the line in<br/>the resume?}
    C -- no, ask once more --> B
    C -- yes --> D[Fixed rules<br/>recommend]
    D --> E([Recruiter decides])
    E -- interview --> F[Three free times<br/>and a calendar invite]
    E -- decline --> G[A polite reply]
```

- **The model reads and does not decide.** The recommendation comes from [a short file of rules](agent/decide.py) that anyone can check.
- **No line, no credit.** Code looks for the quoted line in the resume, so an invented skill counts for nothing.
- **It can wait.** LangGraph saves each run to disk, and the recruiter can answer days later, even after a restart.
- **It fails safely.** If the model is down, the resume goes to a person.

**Built with** Python, LangGraph, FastAPI, SQLite, Model Context Protocol (MCP), open-source language models through Ollama, JavaScript and pytest.

## Run it

```bash
pip install -r requirements.txt
ollama pull qwen2.5:7b
export LLM_BASE_URL=http://127.0.0.1:11434/v1 LLM_MODEL=qwen2.5:7b
uvicorn agent.app:app          # then open http://127.0.0.1:8000
```

| Command | What it does |
|---|---|
| `python -m pytest` | 14 tests, no model needed |
| `python -m agent.evaluate --keywords` | The keyword baseline, no model needed |
| `python -m agent.evaluate --split fresh` | The full comparison on the fresh set |
| `python -m agent.mcp_server` | Lets another assistant look at the shortlist. It cannot accept or decline anyone |

To avoid clashes, export your calendar to `runs/calendar.ics`.

## The product side

This follows the semester 2 brief of the Certificate Program in Product Management and Agentic AI (Vishlesan i-Hub, IIT Patna).

| Document | What it answers |
|---|---|
| [Problem framing](product/1_problem_framing.md) | Who it is for and what is broken today |
| [Pitch deck](product/2_pitch_deck.pdf) | The case in seven slides |
| [Wireframes](product/3_wireframes.svg) | From inbox to invite |
| [Metrics and roadmap](product/4_metrics_and_roadmap.md) | What to measure, price, and what must be true before the next step |
| [Decision log](product/5_decision_log.md) | Twelve choices and four mistakes |
| [Responsible AI](product/6_responsible_ai.md) | What could go wrong, and what is still not solved |

## Limits

- The test resumes are invented, by me. Real ones are messier, so expect a lower score until it is tried on past roles.
- English only. Scanned PDFs are not read.
- There is no sign-in. Put it behind one before using real applications.

MIT licence. Shrey Singh, IIT Kharagpur.
