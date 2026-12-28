# Responsible AI

Hiring is a decision about a person's livelihood. The European Union's AI Act lists software that filters job applications or evaluates candidates among high-risk uses ([Annex III, point 4](https://artificialintelligenceact.eu/annex/3/)). I used its main ideas as a checklist: human oversight, records, clear information, and tests of accuracy and fairness.

## What could go wrong, and what the agent does

| Risk | What I did | How it is checked |
|---|---|---|
| The model reacts to a name, age, gender, city or college | These are removed before the model reads. The recruiter does not see the name either until she decides | A test sends the same resume under six names, two ages, a family status and a famous college. The model gets the same text every time |
| It invents a skill | Every claim needs a line copied from the resume, and code looks for that line | Skill precision on the test set is in the [results](../README.md#results) |
| A resume tells the AI to rank it first | The model has no power to rank. Fixed rules decide from proven facts, and the hidden note is shown to the recruiter | 42 test resumes carry such a note. None reached interview |
| A good person is turned away | "Decline" is only a suggestion. A blind sample of 20 declines is reviewed each month | "Good candidates declined" is reported, not hidden in an average |
| The recruiter stops thinking | Proof is one click away. Going against clear advice asks for a reason, and the share of overturned advice is watched | [Metrics](4_metrics_and_roadmap.md) |
| The model is down, or a date cannot be read | The resume goes to "needs a look" | One test cuts the model off, another gives it a wrong date |
| Personal data leaks | The model can run on the company's own machine. The connection for other assistants (MCP) returns no names or contacts, and has no tool that accepts or declines anyone | Tests, and `agent/mcp_server.py` is short enough to read |

## What a candidate is told

> We use software to find the lines in your resume that match the role. It does not see your name, age, gender or college, and it does not decide. A person does. You can ask for a person to look again, or ask us to delete your data.

## What is still not solved

- **Hidden details can leak in other ways.** A women's cricket team, a language or a regional employer can suggest who someone is. The hiding rules do not catch these.
- **The rules can be unfair even when the reading is right.** Counting years of experience is hard on people who took a break. That is why a shortfall of under a year goes to a person.
- **The test resumes are invented, by me.** Real ones are messier. I would not use this on real applicants before the shadow month in the roadmap and an outside audit.
- **English only**, and scanned PDFs are not read.
- **No sign-in.** The demo must be put behind one before it holds real data.
