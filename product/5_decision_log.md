# Decision log

What I decided while building this, why, and what it changed. The brief is the Semester 2 project of the IIT Patna i-Hub programme, given in January 2026.

| # | Decision | Why | What it changed |
|---|---|---|---|
| 1 | The model reads; fixed rules decide | A score from a model cannot be explained to a candidate. A rule can: "PostgreSQL was not proven" | The recommendation is a short function anyone can read (`agent/decide.py`) |
| 2 | Every claim needs a line copied from the resume, and code looks for it | Language models state things that are not there | An invented line counts for nothing. The agent asks once more, then leaves the point unproven |
| 3 | Two tries, then a person | More tries cost time and seldom help | If the model fails or is offline, the resume goes to "needs a look" |
| 4 | Names, contacts, city, college, age and gender are removed before the model reads | The surest way to stop a model reacting to a name is to never show it | The same resume under six names gives the model exactly the same text |
| 5 | Sarah does not see names either, until she decides | Hiding them from the model alone would move the bias to the next step | The queue shows a number, and the name appears with the reply |
| 6 | Going against a clear recommendation needs a reason | Reasons show where the rules are wrong | They are kept in an audit list |
| 7 | "Needs a look" does not ask for a reason | I first asked for one every time. On screen it was tiresome, because the agent had taken no side | One field fewer in the most common case |
| 8 | Fixed wording for messages | A model should not improvise a rejection | Two templates |
| 9 | Notes to the AI hidden in a resume are shown to Sarah, not obeyed and not punished | The person may have copied a tip from the internet | The line is struck through on screen, and the rules never use it |
| 10 | Invented candidates for testing | Public resume sets hold real people's details, and I would not know the right answers | 160 resumes built from known facts, with traps |
| 11 | LangGraph for the workflow | A run has to wait for a person, perhaps for days | The paused run is saved to disk and survives a restart |
| 12 | A calendar file in place of a Google sign-in | It works with Google, Outlook and Apple, and needs no access to anyone's account | Sending stays with Sarah in this version |

## Mistakes I made on the way

- **My hiding rule deleted job dates.** "2022-06 - 2023-11" has twelve digits and looked like a phone number, so those candidates would have lost their experience. A test that compares the dates before and after hiding caught it.
- **One requirement had no clear answer.** The frontend role first asked for JavaScript, but a line about React or Jest already implies it, so the "right" answer was arguable. I changed it to TypeScript, which a resume either mentions or does not.
- **The recommendation hid its own reason.** Someone with every skill but too little experience was listed as "Every must-have is proven" beside "Needs a look". The missing thing now comes first.

- **My check rejected correct dates.** The model copied 02/2026 as written, my code wanted 2026-02, and three people lost all their experience. Two were good candidates. I found it by reading every wrong answer after the first test. Dates are now accepted in any form, and one that still cannot be read sends the resume to a person.

## What I would do differently

Talk to recruiters before choosing the must-have format. I took it from the brief and my own reading, and it is the part most likely to change.
