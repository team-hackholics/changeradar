# ChangeRadar build plan: HackMAS and Round 2

Hackathon: 30 December, 9:00 AM to 31 December, 9:00 PM IST.
Our own deadline: HackMAS submitted by 7:30 PM, and Round 2 ready by 10:00 PM, both on 31 December.
1 to 3 January is for anything we dropped, student chats and fixes. Round 2 is submitted when we are shortlisted, before 3 January, 10:30 AM.

**A** = Mana: PDF, AI, database code and Render. **S** = Srushti: rules, questions, tasks, Vercel and the Supabase project.
Round 3, and what can run side by side, are in `ChangeRadar_Final_Plan.pdf`.
The shapes we pass to each other are in `DATA_FORMAT.md`.

## Who owns which files

| A | S |
|---|---|
| `backend/main.py` (starts the app, upload calls) | `backend/office_routes.py` (questions, approve and task calls) |
| `backend/ai.py` (one shared function that calls Gemini, saves answers, and uses Groq as backup) | `backend/rules.py` |
| `backend/reader.py` | `backend/questions.py` |
| `backend/compare.py` | `backend/tasks.py` |
| `backend/store.py` | `samples/` |
| `frontend/src/pages/Upload` | `frontend/src/pages/Questions` |
| `frontend/src/pages/Changes` | `frontend/src/pages/StudentTasks` |
| `frontend/src/pages/StudentUpload` | `frontend/src/pages/Login` |
| `frontend/src/pages/Progress` | `backend/auth.py` |
| `backend/preview.py` (check before publishing) | `backend/repair.py` (task repair) |
| | `frontend/src/App` (menu and page links) |

Need a change in the other person's file? Ask them to make it.

## Phase 0: Get ready (29 Dec, today)

| A | S |
|---|---|
| Submit the Round 1 PDF on Unstop (closes 30 Dec, 6:01 PM) | Install the tools listed below |
| Send S the proposal, plan, `DATA_FORMAT.md` and `samples/revision.json` | Create the Supabase project `changeradar`, invite A as Developer |
| Create a Render account with GitHub | Create a Vercel account with GitHub |
| Ask both events the questions below | Create a Gemini key (main) and a Groq key (backup), both named `changeradar` |
| Test both AI keys once when S sends them | Send the keys and database details to A privately |
| | Read `DATA_FORMAT.md`, note any changes |

Both: install Git, Node.js (LTS), Python 3.12 and VS Code. Set your name and email in Git, and sign in to GitHub.

Ask the organisers: Can the same project enter both events? Can AI help write the code? Can we use sample data and a plan made before the start?

- [x] Both in the HackMAS team on Devfolio (30 Dec, 9:00 AM to 31 Dec, 9:00 PM)
- [ ] Every account opens
- [x] Mana is registered as Samruddhi Patil on both teams
- [ ] S has read `DATA_FORMAT.md` and agrees with it
- [ ] No app code before 9:00 AM on 30 December, unless HackMAS allows it

## Phase 1: Setup (30 Dec, 9:00 to 10:00 AM)

| Time | A | S |
|---|---|---|
| 9:00 | Create the public repo `team-hackholics/changeradar`. Add `DATA_FORMAT.md`, `PLAN.md`, `samples/` and `.gitignore` | Raise any changes to the data format, pull the repo |
| 9:10 | Backend that returns `samples/revision.json`, loads `office_routes.py`, and has `store.py` with `load` and `save` using a file | React app with 5 empty pages and a menu |
| 9:40 | Put the backend on Render, send S the link, then allow the Vercel link in the backend | Put the frontend on Vercel, send A the link, show the fake title on one page |

- [ ] The online frontend shows "Campus placement drive" from the online backend
- [ ] Both of us have pushed one change and pulled the other person's

A also tests Tesseract on Render (it probably needs a Docker setup). If it takes over 20 minutes, leave it for later.

## Phase 2: Hard parts (30 Dec, 10:00 AM to 1:30 PM)

| A | S |
|---|---|
| `reader.py`: PDF to text with page numbers | Two sample notice PDFs, each with a date on it (first 30 minutes). A starts with the notice lines in `samples/revision.json`, so nobody waits. The third version comes in Phase 5 |
| `reader.py`: AI returns the 5 fields with quotes | `rules.py`: outcome for each of the 4 students and the 4 in `samples/extra_students.json`, with the reason ("Why me?") |
| `reader.py`: check that each quote is in the PDF | `questions.py`: create questions, save answers, run the rules again |

- [ ] Both notices give the right 5 fields, 3 times in a row
- [ ] "Report in the morning" is marked vague, not guessed
- [ ] All 8 students get the outcomes in `DATA_FORMAT.md`
- [ ] Rohan's outcome changes correctly for both "yes" and "no"

**If a check fails at 1:30 PM, both of us work on it before moving on.**

## Phase 3: Join up (30 Dec, 2:00 to 5:30 PM)

| A | S |
|---|---|
| `compare.py`: turn two sets of fields into changes | `tasks.py`: create tasks, approve, mark as done |
| `store.py`: make `load` and `save` use Supabase, keeping the same function names | Questions page with the approve button |
| Upload and Changes pages | Student tasks page |

- [ ] Uploading the real PDFs gives 5 changes and 2 questions
- [ ] Approving a change that still has a question is refused
- [ ] Restart Render: answers, approvals and tasks are still there

## Phase 4: First full run (30 Dec, 5:30 to 7:00 PM, together)

- [ ] Upload, answer and approve on the **online** version
- [ ] Asha, Rohan, Meera and Kabir each get the right result
- [ ] The "in the morning" question is asked, waits, and continues with the answer
- [ ] Write down every bug, and fix only the ones that stop the demo
- [ ] Message 10 to 15 students to arrange short chats, mostly on 1 and 2 January

**Checkpoint 1, 7:00 PM: if this does not work online, both of us fix it before Phase 5. If it still fails at 9:00 PM, finish it that night and move Phase 5 to the next morning.**

## Phase 5: Standout features (30 Dec, 8:00 to 11:00 PM)

At 7:45 PM, together: agree on a fake third result and save it as `samples/revision_v3.json`.

| A | S |
|---|---|
| `preview.py`: upload as a draft, show the effect, then publish | `repair.py`: cancel, replace or keep tasks when a third version arrives, as in `DATA_FORMAT.md` |
| 10 pairs of test notices, answers checked by hand | Third sample notice PDF |

- [ ] A third version shows its effect first, and nothing reaches a student yet
- [ ] After approval, only the right tasks change, and finished work that is still valid stays done

## Phase 6: More notices and login (31 Dec, 8:00 to 11:00 AM)

| A | S |
|---|---|
| Scanned notices with Tesseract | `rules.py`: rules for scholarship and exam notices |
| Read scholarship and exam notices | Login for office and students, with made-up accounts |
| Progress page with "who is stuck". Set `DEMO_NOW` so the demo can show a stuck student | |

At 8:00 AM, together: agree on the scholarship and exam fields in `DATA_FORMAT.md`.

- [ ] A scanned notice is read online
- [ ] One scholarship and one exam notice give the right students the right tasks
- [ ] A student who logs in sees only their own tasks

## Phase 7: Last features (31 Dec, 11:00 AM to 2:30 PM)

| A | S |
|---|---|
| Students upload their own notice and confirm the changes | In-app reminders with a "Run reminders now" button, and activity log |
| Fix AI mistakes, save one good result as a backup | `questions.py`: AI writes the question wording, with a fixed question as backup. Send only the notice text |

**Checkpoint 2, 2:30 PM: everything is merged and works online. Remove what is unfinished. No new features after this.**

## Phase 8: Test (31 Dec, 3:00 to 5:00 PM)

| A | S |
|---|---|
| Test the 10 pairs of notices and write down the results | Test 10 made-up students, repeat uploads and a phone |
| Speak to 1 or 2 students | Demo script. Speak to 1 or 2 students |

- [ ] The full demo works 3 times in a row online

## Phase 9: Submit HackMAS (31 Dec, 5:00 to 7:30 PM)

| A | S |
|---|---|
| README, and check that no keys are in the repo | Open the app first to wake Render, then record a 2 to 3 minute video |
| Fill in the Devfolio project | Check every link in a private browser window |

- [ ] Devfolio shows the project as submitted, screenshot taken

## Phase 10: Prepare Round 2 (31 Dec, 8:00 to 10:00 PM)

| A | S |
|---|---|
| Add the test results to the proposal | Add student feedback and real screenshots |
| Save the live link and repo link | Remove anything we did not build |

- [ ] The live link, repo and updated PDF are ready to send

## 1 to 3 January

1. Finish anything we dropped.
2. Speak to the rest of the 10 to 15 students.
3. Fix bugs and update the proposal.
4. Submit Round 2 when we are shortlisted, before 3 January, 10:30 AM.

## If we fall behind, cut in this order

1. Design polish
2. AI wording for questions (use the fixed questions)
3. Scanned notices
4. Reminders and activity log
5. Student uploads
6. Login (use the student picker)
7. Scholarship and exam notices
8. Check before publishing

Task repair can miss HackMAS, but must be in Round 2.
Never cut source lines, questions, office approval, the four correct student results or a simple "who is stuck" page.

## Keep it simple

- **Database:** one table, `revisions`, with an `id` and the whole revision as JSON.
- **Logins:** none until Phase 6. Until then, use one office view and a menu to choose a student.
- **AI calls:** save every answer and reuse it for the same notice. Ask for all 5 fields in one request. Use `samples/revision.json` for screens, rules and tasks. Run all 10 notice pairs only once or twice.
- **Backup result:** if the demo ever uses it, say so.

## GitHub rules

1. `main` must always work, because the online version is built from it.
2. Work on your own branch, for example `a/reader` or `s/rules`.
3. Push at least once an hour.
4. Before merging to `main`, the person who wrote the code explains it and the other person runs it. Do this at the end of each phase. Between reviews, start your next piece and do not wait.
5. Before starting something new, pull the latest `main`.
6. Keep API keys in `backend/.env` and Render's settings, never in Vercel or the frontend. Never commit that file. If a key is ever pushed, replace the key straight away.
7. Stuck for 30 minutes? Stop and solve it together.

## Cards for the board (To do, Doing, Done)

| A | S |
|---|---|
| Repo, backend on Render | Supabase project, AI keys, React app on Vercel |
| Read PDF text | Sample notices |
| AI fields with quotes | Student rules |
| Quote check | Questions and answers |
| Compare fields | Tasks and approval |
| Save to database | Questions page |
| Upload page | Student tasks page |
| Changes page | Repeat upload test |
| Check before publishing | Task repair |
| Scanned notices | Login |
| Read scholarship and exam notices | Rules for scholarship and exam notices |
| Progress page and who is stuck | |
| Student uploads | Reminders and activity log |
| Test 10 notice pairs | Test 10 students |
| README and Devfolio | Student feedback in the proposal |
| | AI wording for questions |
| | Demo script and video |
| | Final link check |
