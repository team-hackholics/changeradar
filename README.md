<div align="center">

# ChangeRadar

### When a notice changes, every affected student knows what to do next.

An AI agent that reads a revised college notice, finds what changed,<br/>and gives each student their own tasks, with the line from the notice as proof.

**[Open the app](https://changeradar.vercel.app)** · **[Watch the video](https://drive.google.com/file/d/1OC7WZgoDOYChcodgECQL_CXE7yoasGag/view)** · [Try it in 2 minutes](#try-it-in-2-minutes) · [How it works](#how-it-works) · [Test results](#test-results) · [Run it yourself](#run-it-on-your-own-pc)

<a href="https://drive.google.com/file/d/1OC7WZgoDOYChcodgECQL_CXE7yoasGag/view"><img src="docs/images/video.jpg" alt="Watch the ChangeRadar video, 3 minutes 56 seconds" width="820"></a>

</div>

## The problem

A revised notice often looks almost the same as the old one. One line moves the deadline, another adds a document, and a third says "Report in the morning". The message to students only says "please see the updated notice".

- **Students miss it.** Someone who has already applied thinks they are finished, and loses the chance.
- **The office cannot see** who is affected or who still has something to do, and answers the same questions again and again.

ChangeRadar turns **"the notice changed"** into **"here is what you need to do now"**, separately for each student.

## One notice, four different answers

| Student | What the revised notice means for them |
|---|---|
| Asha, Computer, CGPA 8.1, applied | One more document to upload, and an earlier deadline |
| Rohan, IT, CGPA 7.2, applied | Below the new CGPA rule, so the office must decide |
| Meera, Electronics, CGPA 7.9 | Can apply now, because Electronics was added |
| Kabir, Mechanical, CGPA 8.4 | Nothing changes, so no task |

![Asha's home page: the line before, the line now, and what Asha has to do](docs/images/student-home.jpg)

## A quick tour

**The office sees what the agent is doing, and the one thing it needs next.**

![The office's home page with the agent's steps](docs/images/office-home.jpg)

<table>
  <tr>
    <td width="50%" valign="top"><img src="docs/images/changes.jpg" alt="The Changes page with four students and the deadline before and now"><br/><b>Every change, with its proof.</b> Before and now next to each other, and who it affects, before anything is published.</td>
    <td width="50%" valign="top"><img src="docs/images/questions.jpg" alt="The Questions page asking what time students should report"><br/><b>It asks instead of guessing.</b> "In the morning" is not a time, so the office gets a question.</td>
  </tr>
  <tr>
    <td valign="top"><img src="docs/images/ask.jpg" alt="The Ask page with one answer card for each notice"><br/><b>Students ask in their own words.</b> Each notice gets its own answer, with the source line.</td>
    <td valign="top"><img src="docs/images/progress.jpg" alt="The Progress page showing three students who are stuck"><br/><b>The office sees who is stuck.</b> Reminders go out with one click, or by themselves.</td>
  </tr>
</table>

**On a phone, in English, Hindi and Marathi:**

![Three phones with student pages in English, Hindi and Marathi](docs/images/phones.jpg)

## Try it in 2 minutes

Open **https://changeradar.vercel.app**. The demo accounts need no password. The first load can take a minute, because the free server sleeps.

1. **Log in** as the placement office, with one click. Then open **Upload** and click "Try our sample". It opens our two made-up notices as a draft, so you need no files. Someone else may have used the sample before you, and this starts it again.
2. **Changes:** see the 5 changes, each with its source line, and who they affect. Then click **Publish**.
3. **Questions:** the notice does not say if the new CGPA rule applies to students who already applied, and "in the morning" is not a time. Answer both, then approve the changes.
4. **Home:** see each step the agent took, and what it needs from you next. **Progress** shows who has finished and who is stuck.
5. **Log out, and log in as Asha:** see what changed for one student, what to do, and the source line. Rohan, Meera and Kabir each see something different. Choose हिंदी or मराठी in the menu to read the pages in that language.

To try it with files, use `notice_v1.pdf` and `notice_v2.pdf` from [`samples/`](samples).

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

**What makes it an agent:** it chooses its next step from what it finds.

| Step | What it does |
|---|---|
| **Watch** | Looks at a notice page, finds a revised notice and matches it with the earlier one, without a click |
| **Compare** | Reads both PDFs, and finds every change with its source line |
| **Decide** | Checks each student with fixed rules |
| **Ask** | Sends unclear lines to the office, waits, and works everything out again with the answer |
| **Act** | Gives each affected student their tasks, after the office approves |
| **Follow up** | Watches the deadlines, and reminds students who are stuck |

### Why you can trust it

**The AI only reads. It never decides.**

- The AI must copy the exact line for every detail. If that line is not in the PDF, or does not say what the AI says, the detail is marked unclear and the office is asked.
- Normal code, not AI, decides who is affected.
- Student records are never sent to the AI.
- No student sees a task before the changes behind it are approved.
- Text in a notice cannot give the AI orders. One of our test notices tries this, and it was still read correctly.

## What it can do

**Reading notices**

- Placement, internship, scholarship and exam notices, as normal PDFs or as scans. A scan that is too blurry is refused
- Rules it has never seen, such as "No active backlogs" or "Applicants must have a valid passport". The office confirms each one before it counts, and then code applies it to every student
- A third version too. Only the tasks it changed are replaced, and finished work that still counts stays finished
- A second AI takes over if the first one is busy

**For the office**

- See who is affected before anything is published
- See who has finished and who is stuck, and remind them with one click. If the office does nothing for 10 minutes, the agent reminds them itself, once for each task, while the app is awake
- Upload the list of who has paid the exam fee. The app never takes money
- Add students from a CSV file, and give each of them a password
- See what the agent and the students did since the last visit, and a log of who did what, and when

**For students**

- Tasks with the reason, the deadline and the source line, also for the exam form and the fee
- Pages in Hindi or Marathi. The translations are fixed texts, so no AI can change a number or lose a "not". The line from the notice stays as it is
- Ask a question, such as "Can I still apply?". The AI chooses what to look up, and code looks it up, so the AI never sees the student's details
- Put a deadline or an exam in their own calendar
- Report a mistake. The rules work out the result again, and the office answers with the proof next to it
- Upload a notice themselves, and confirm the changes in place of the office
- Emails about new tasks and reminders. The email never has the marks or the reason, only the task and the source line

<details>
<summary><b>Good to know: limits, and what is not finished</b></summary>

- **Not finished yet:** a password for the office, and WhatsApp messages.
- The demo watches a made-up notice page, and `NOTICE_PAGE` sets a real one. The agent follows the website's rules for automatic visitors. What it finds becomes a draft, so the office still publishes and approves it.
- The agent does not send a file with 10 or more long roll numbers to the AI, because that is usually a list of students. A list with only names or short numbers is not recognised.
- Our free server sleeps when nobody uses it, and then the agent does not look and does not remind.
- Only addresses that we saved in the settings get an email, because anyone can try the demo.
- Scans are read in English only.

</details>

## Test results

Run with the real AI on 30 December 2026, before the agent learned to read the form deadline and the exam fee on 31 December. We have not run them again since. The notices are made up, and the right answers were worked out by hand.

| Test | Result |
|---|---|
| 20 notices: placement, scholarship and exam | All details right in all 20 |
| The two demo notices, 3 times each | All 5 details right every time |
| 16 scans made from the demo notices: tilted, sideways, upside down, photocopied, blurry | 11 fully right. 1 had a line it was not sure of, so the office would be asked. 4 were too blurry and were refused. No wrong values |

The unclear lines in these notices, such as "Report in the morning", count as right only when the app asks instead of guessing. We have not tested with our own paper scans yet.

We also tried one real college page and two real scanned scholarship notices from it, where the second extends the dates of the first. The agent matched the two by itself, made a draft, and asked the office about all 4 changes instead of guessing. On the page it opened 10 files, could use 1 of them, and left out 9: scans in Marathi, a scan that is too long, and files that are not one of our notice types. It reads scans in English only.

To run them again, use `python try_pairs.py`, `python try_reader.py ../samples/notice_v1.pdf ../samples/notice_v2.pdf` and `python try_scans.py` in `backend/`.

More than 700 automatic tests check our code. To run them, use `python -m pytest` in `backend/`.

## Built with

| Part | Tools | Runs on |
|---|---|---|
| Website | React, TypeScript, Vite | Vercel |
| Backend | Python, FastAPI, PyMuPDF, Tesseract, Docker | Render |
| Database | Supabase (Postgres) | Supabase |
| AI | Gemini, with Groq as the second AI | |
| Email | Brevo | |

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

Put your own Gemini or Groq key in `backend/.env`. Emails need a free Brevo account, and are off without one. You can leave the Supabase lines empty: notices are then saved in `backend/data/`. Without any AI key, only the sample notices work, from a saved reading.

**Website**, in a second window:

```powershell
cd frontend
npm install
npm run dev
```

Then open http://localhost:5173.

## More about the code

- [`DATA_FORMAT.md`](DATA_FORMAT.md): the data the backend and the website share, and every API call
- [`PLAN.md`](PLAN.md): our build plan, and who built what
- [`samples/`](samples): made-up notices and students

---

<div align="center">

Built by **Samruddhi Patil** and **Srushti Kondhalkar**<br/>
All students and notices in this repo are made up.

</div>
