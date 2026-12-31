# ChangeRadar

**When a college revises a notice, ChangeRadar tells each student what changed for them, and what to do now.**

[Open the app](https://changeradar.vercel.app) (the first load can take a minute, because the free server sleeps)

A revised placement notice often looks almost the same as the old one. One line moves the deadline, another adds a document, and a third says "Report in the morning". Students miss it, and the office answers the same questions again and again.

ChangeRadar compares the two PDFs, asks the office about anything unclear, and gives each affected student their own tasks. Every change shows the line of the PDF it came from.

## Try it in 2 minutes

1. **Log in** as the placement office, with one click. Then open **Upload** and click "Try our sample". It opens our two made-up notices as a draft, so you need no files. Someone else may have used the sample before you, and this starts it again.
2. **Changes:** see the 5 changes, each with its source line, and who they affect. Then click **Publish**.
3. **Questions:** the notice does not say if the new CGPA rule applies to students who already applied, and "in the morning" is not a time. Answer both, then approve the changes.
4. **Home:** see each step the agent took, and what it needs from you next. **Progress** shows who has finished and who is stuck.
5. **Log out, and log in as Asha:** see what changed for one student, what to do, and the source line. Rohan, Meera and Kabir each see something different. Choose हिंदी or मराठी in the menu to read the pages in that language.

To try it with files, use `notice_v1.pdf` and `notice_v2.pdf` from [`samples/`](samples).

| Student | What the revised notice means for them |
|---|---|
| Asha, Computer, CGPA 8.1, applied | One more document to upload, and an earlier deadline |
| Rohan, IT, CGPA 7.2, applied | Below the new CGPA rule, so the office must decide |
| Meera, Electronics, CGPA 7.9 | Can apply now, because Electronics was added |
| Kabir, Mechanical, CGPA 8.4 | Nothing changes, so no task |

## How it works

```mermaid
flowchart LR
    A[Old and revised PDF] --> B[AI reads the details<br/>and copies the lines]
    B --> C[Code checks each line<br/>against the PDF]
    C --> D[Code compares<br/>the two versions]
    D --> E{Clear?}
    E -- No --> F[Ask the office]
    F --> G[Office approves]
    E -- Yes --> G
    G --> H[Tasks for each<br/>affected student]
```

**The AI only reads. It never decides.**

- The AI must copy the exact line for every detail. If that line is not in the PDF, or does not say what the AI says, the detail is marked unclear and the office is asked.
- Normal code, not AI, decides who is affected.
- Student records are never sent to the AI.
- No student sees a task before the changes behind it are approved.
- Text in a notice cannot give the AI orders. One of our test notices tries this, and it was still read correctly.

## What it can do

- Read placement, scholarship and exam notices, as normal PDFs or as scans
- Watch a notice page, and compare a revised notice with its earlier version without a click. The result is a draft, so the office still publishes and approves it. The demo watches a made-up page, and `NOTICE_PAGE` sets a real one. It follows the website's rules for automatic visitors, and does not send a file with 10 or more long roll numbers to the AI, because that is usually a list of students. A list with only names or short numbers is not recognised. Our free server sleeps when nobody uses it, and then the agent does not look
- Show the office who is affected before anything is published
- Ask about unclear lines, and never guess them
- Find rules it has never seen, such as "No active backlogs" or "Applicants must have a valid passport". The office confirms each one before it counts, and then code applies it to every student
- Give each student their tasks, with the reason and the source line
- Compare a third version too, and replace only the tasks it changed
- Turn scholarship and exam notices into tasks too
- Give students a task for the exam form and one for the fee, before the last date. The student marks the form, and the office uploads the list of who has paid. The app never takes money
- Show the agent's five steps on the home page, with the one thing it needs from the office next
- Tell the office what the agent and the students did since the last visit
- Show who is stuck. The office can remind them in the app with one click. If it does nothing for 10 minutes, the agent reminds them itself, once for each task, while the app is awake
- Let students put a deadline or an exam in their own calendar
- Let students report a mistake. The rules work out the result again, and the office answers with the proof next to it
- Email students about new tasks and reminders. Only addresses that we saved in the settings get one, because anyone can try the demo. The email never has the marks or the reason, only the task and the source line
- Keep an activity log of who did what, and when
- Answer a student's question, such as "Can I still apply?", with the source line. The AI chooses what to look up, and code looks it up, so the AI never sees the student's details
- Let students upload a notice themselves, and confirm the changes in place of the office
- Show students their pages in Hindi or Marathi: tasks, reasons, dates and buttons. The line from the notice stays as it is. The translations are fixed texts, so no AI can change a number or lose a "not", and no student details go to the AI
- Log in with one click as the office or a student, with made-up accounts. Each student sees only their own tasks
- Add students from a CSV file, and give each of them a password to log in with their student ID
- Switch to a second AI if the first one is busy

**Not finished yet:** a password for the office, and WhatsApp messages.

## Test results

Run with the real AI on 30 December 2026. The notices are made up, and the right answers were worked out by hand.

| Test | Result |
|---|---|
| 20 notices: placement, scholarship and exam | All details right in all 20 |
| The two demo notices, 3 times each | All 5 details right every time |
| 16 scans made from the demo notices: tilted, sideways, upside down, photocopied, blurry | 11 fully right. 1 had a line it was not sure of, so the office would be asked. 4 were too blurry and were refused. No wrong values |

The unclear lines in these notices, such as "Report in the morning", count as right only when the app asks instead of guessing. We have not tested with our own paper scans yet.

We also tried one real college page and two real scanned scholarship notices from it, where the second extends the dates of the first. The agent matched the two by itself, made a draft, and asked the office about all 4 changes instead of guessing. On the page it opened 10 files, could use 1 of them, and left out 9: scans in Marathi, a scan that is too long, and files that are not one of our notice types. It reads scans in English only.

To run them again, use `python try_pairs.py`, `python try_reader.py ../samples/notice_v1.pdf ../samples/notice_v2.pdf` and `python try_scans.py` in `backend/`.

## Built with

| Part | Tools | Runs on |
|---|---|---|
| Website | React, TypeScript, Vite | Vercel |
| Backend | Python, FastAPI, PyMuPDF, Tesseract | Render |
| Database | Supabase (Postgres) | Supabase |
| AI | Gemini, with Groq as the second AI | |

## Run it on your own PC

You need Python 3.12, Node.js, and [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) if you want to read scans.

**Backend**, on Windows:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
uvicorn main:app --reload
```

On Mac or Linux, use `source .venv/bin/activate` and `cp`.

Put your own Gemini or Groq key in `backend/.env`. Emails need a free Brevo account, and are off without one. You can leave the Supabase lines empty: notices are then saved in `backend/data/`. Without any AI key, only the two sample notices work, from a saved reading.

**Website**, in a second window:

```powershell
cd frontend
npm install
npm run dev
```

Then open http://localhost:5173. To run the automatic tests, use `python -m pytest` in `backend/`.

## More about the code

- [`DATA_FORMAT.md`](DATA_FORMAT.md): the data the backend and the website share, and every API call
- [`PLAN.md`](PLAN.md): our build plan, and who built what
- [`samples/`](samples): made-up notices and students

Built by Samruddhi Patil and Srushti Kondhalkar. All students and notices in this repo are made up.
