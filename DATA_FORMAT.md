# ChangeRadar data format

Everything the app knows about one revised notice is a single object called a **revision**.
Every screen reads it, and every action returns the updated version.

A full example is in `samples/revision.json`. The four demo students are in `samples/students.json`.
`samples/extra_students.json` has more students for testing the rules. They are not part of the demo.

## Revision

| Key | Meaning |
|---|---|
| `id` | `rev1`, `rev2` and so on |
| `status` | `draft` (the office is only checking the effect), `published`, or `archived` (an old copy of the sample) |
| `previous_revision_id` | The revision this one follows, or `null` for the first |
| `owner` | The id of the student who uploaded this notice for themselves. Missing for the office's notices |
| `found_on_page` | `true` if the agent found the new notice on the notice page by itself. Missing for uploads |
| `file_key` | A fingerprint of the two files. Uploading the same two files again returns the saved revision, so answers and approvals are not lost |
| `new_file`, `files` | A fingerprint of the new file, and of the old and new file together. `files` is the same however they were uploaded, so a student's own copy can be matched with the office's. Missing in revisions made before this was added |
| `old_notice`, `new_notice` | `file_name` and `notice_date`. Every notice must have a date on it. A scan also has `scanned: true`. If both AIs failed and a saved reading of our sample notice was used, it has `saved_reading: true` |
| `notice_type` | `placement`, `scholarship` or `exam`. If it is missing, it is `placement` |
| `fields` | All five fields of the new notice, each with `value`, `page`, `quote` and `vague`, or `null` if it is not mentioned. Used when a third version arrives |
| `earlier` | Only in a version that follows another one. What already happened there: which applicants each rule had stopped, and in `finished` the documents students have sent since by finishing a task. `rules.py` fills it in again every time |
| `unchanged` | The value of each field that is the same in both notices, for example `{"min_cgpa": 7.0}`. If neither notice mentions a field, it is `null`, or `[]` for documents |

## Who fills in what

| Part of the revision | Filled in by | File |
|---|---|---|
| `old_notice`, `new_notice` | AI side | `reader.py` |
| `changes` (all except `status`), `unchanged` | AI side | `compare.py` |
| `changes[].status`, `questions` | Rules side | `questions.py` |
| `outcomes` | Rules side | `rules.py` |
| `tasks` | Rules side | `tasks.py`. `repair.py` updates the ones of earlier versions |

The AI side hands over **a list of changes**. The rules side does everything after that.

## The five fields

| `field` | Type of `value` | Example |
|---|---|---|
| `deadline` | Date and time, India time | `"2027-01-10T17:00:00+05:30"` |
| `documents` | List of text | `["resume", "semester 5 marksheet"]` |
| `branches` | List of text | `["Computer", "IT", "Electronics"]` |
| `min_cgpa` | Number | `7.5` |
| `reporting_time` | 24-hour time | `"09:30"` |

- If a line is vague, `value` is `null` and the change has `"vague": true`. Never guess a value.
- If the notice gives a date without a year, work it out from `notice_date`.
- The value must also be in the quoted line. If it is not, the field is vague. The same goes for a date with no time, and for a branch that is not in our list, such as "Computer Science".
- To check a quote, ignore extra spaces and line breaks in both the quote and the PDF text, because PDF lines often wrap.
- Write documents in lower case, and branches exactly as in `students.json`, so they can be compared.

## Other rules

A notice can have a rule about who may apply that is not one of the fields, such as "No active backlogs" or "Applicants must have a valid passport". `extra_rules.py` handles them, for placement and scholarship notices. In a revision such a rule is one more field, so it has a change, questions, outcomes and tasks like the others.

| `field` | What it means | How a student is checked |
|---|---|---|
| `x_active_backlogs` | The highest number allowed | `active_backlogs` in the student record |
| `x_study_year` | The only year allowed | `study_year` |
| `x_class_10`, `x_class_12` | The lowest percentage allowed | `class_10`, `class_12` |
| `x_other_` and 8 letters made from the line | Anything else | The office writes who does not meet it |

- `value` is a dictionary: `fact`, `value` and `text` (for the pages). When the office has answered, it also has `confirmed: true`, and maybe `off: true` (this is not a rule) or `not_met` (a list of student ids).
- The AI only suggests a rule, so its change is always vague and starts with a question. **No rule counts before the office confirms it.** The question ends with `_value`, like every question about a value. If the rule could remove someone who has applied, the usual second question follows.
- The code checks that the line really says this one simple rule. If it has an exception, two numbers or a number we did not expect, the rule becomes `x_other_`. So does a rule that a student record has no detail for.
- A student who meets the suggested rule does not have to wait for the office.
- The question starts with `fixed_text`, the same as `text`, so the AI never rewords it. "Who does not meet it?" must not become "Who meets it?".
- A confirmed rule is not asked again in the next version, unless it changed or its line is gone.
- `not_met` has the ids of students, so it must never reach another student. Use `extra_rules.for_students` for everything a student sees.

Student records need `active_backlogs`, `study_year`, `class_10` and `class_12`. If one is missing, the office is asked about the students without it, and the records we have still count. If two students have the same name, the office writes the id. They are never sent to the AI.

Try it with `samples/internship_v1.pdf` and `internship_v2.pdf`. Rohan has applied and has one backlog. The app does not know who has a passport.

## Scholarship and exam notices

Nothing here changes placement notices. Each step only runs for the types in its own `NOTICE_TYPES`. For any other type the outcomes stay empty instead of being wrong.

| `notice_type` | Fields |
|---|---|
| `scholarship` | `deadline`, `documents`, `branches`, `min_cgpa` and `max_income` (number, rupees a year) |
| `exam` | `subject` (text), `exam_time` (date and time), `hall` (text), `branches`, `reporting_time`, `deadline` (the last date for the exam form and the fee) and `fee` (whole number, rupees) |

Made-up student details that only these notices use:

| Key | Meaning |
|---|---|
| `family_income` | Number, rupees a year. It is private: no page, reason or task ever shows it |
| `subjects` | List of text |
| `scholarship` | `{"applied": true, "submitted": ["income certificate"]}`. The usual `applied` and `submitted` are only about the placement drive |

**Scholarships** follow the same rules, questions and tasks as placement notices, with one more rule: `family_income` must not be above `max_income`. Exactly at the limit is allowed. If the office types the limit, it must be the full amount for a year, so `2.5` is refused.

**Exams:** nobody applies for an exam. A student has it if they take the subject **and** their branch is listed.

| Student | `outcome` | `info` tasks |
|---|---|---|
| Has the exam in both notices, and something changed | `new_task` | One for each changed fact, for example "Your exam is now in Hall B" |
| Has it only in the new notice | `new_task` | "You now have the Mathematics exam", and one for every fact, also the unchanged ones |
| Had it only in the old notice | `new_task` | "You no longer have the Mathematics exam" |
| An open question about the subject or branches could change this | `office_must_decide` | None yet |
| Anyone else | `not_affected` | None |

- For exams, `new_task` means the student has something to know, or still has to fill the exam form.
- Each fact is its own task, so it keeps its own source line. The task ids end with `c_exam_time`, `c_hall`, `c_reporting_time`, `c_branches` or `c_subject`. A third version replaces only the facts it changed.
- `subject` identifies the exam. Compare it without looking at capital letters. If it differs, its change is always vague and `needs_answer`, and the office is asked if both notices are about the same exam (`q_subject`). If not, nobody is affected.
- If the new subject is unclear, the office types it first (`q_subject_value`). Only subjects that a student takes, or the one in the old notice, are accepted. A spelling mistake would mean that nobody hears about the exam.
- One exam notice covers one subject, one time, one hall and one fee. If it has more, that field is vague. A line with a late fee has two amounts, so the office is asked too.

**The exam form and the fee:** students fill the form and pay on the college's own site. The app never takes money.

- If the notice has a form deadline, each student who has the exam gets the `action` task "Fill the exam form" (`c_deadline`). If it also has a fee, they get "Pay the exam fee" (`c_fee`). Both are due at the form deadline, and both are made even when neither changed between the two notices.
- There are no such tasks while the deadline is unclear, and no fee task while the fee is unclear.
- The student marks the form as done. The fee task has `confirmed_by: "office"`, so a student gets error 409 for it. Only the paid list of the office marks it as done (see `fees.py`).
- A newer version does not ask again for a form that is filled or a fee that is paid, also when the fee is different now. An open task stays if neither its date nor the fee changed. If one did, a new task replaces it.
- In a student's own copy there is no office, so they can mark the fee themselves there. It never counts for the office.
- `deadline` and `fee` can be missing in an exam notice that was saved before we read them. That means the notice has none.

Try them with `samples/scholarship_v1.pdf` and `scholarship_v2.pdf`, or `samples/exam_v1.pdf` and `exam_v2.pdf`. For the form and the fee, use `samples/exam_form_v1.pdf` and `exam_form_v2.pdf`: Asha, Meera and Kabir get both tasks, and Rohan does not take Mathematics.

The first two pairs give:

| Student | Scholarship | Exam |
|---|---|---|
| Asha | Upload the semester 5 marksheet, 5 days earlier | Hall B, 1:30 PM, and the time after the office confirms it |
| Rohan | Waits: applied, but above the new income limit | Not affected: does not take Mathematics |
| Meera | No longer eligible: above the new limit | Now has the exam: Electronics is included |
| Kabir | Can now apply: Mechanical is included | Not affected: Mechanical is not included |

## Change

| Key | Meaning |
|---|---|
| `id` | `c_` plus the field name |
| `old`, `new` | Each has `value`, `page` and `quote` |
| `resolved_value` | The office's answer for a vague line, in the same type as `value`. Otherwise `null` |
| `quote` | The exact line from the PDF. Code must check it is really there |
| `vague` | `true` if the new line is unclear, or its quote was not found |
| `status` | `clear`, `needs_answer` or `approved` |

A change starts as `needs_answer` if it is vague, or if it could remove a student who has already applied.
Otherwise it starts as `clear`.
The rules use `resolved_value` if it is set, and `new.value` if not. `new.value` never changes, so we can always show what the notice said.
Answering **all** of its questions makes it `clear`. Only the office can make it `approved`.

## Question

| Key | Meaning |
|---|---|
| `change_id` | The change that is waiting |
| `text` | What the office reads |
| `fixed_text` | Missing until the AI has had its turn. The question as fixed code wrote it, see below |
| `answer_type` | See the table below |
| `answer` | `null` until answered |
| `earlier` | Only when the office answered the same unclear line before: `answer`, and `from` (that notice's title) |

| `answer_type` | Used for | Example answer |
|---|---|---|
| `yes_no` | Does the new rule apply to students who have already applied? For an exam: are both notices about the same exam? | `"yes"` or `"no"` |
| `time` | A vague reporting time | `"10:00"` |
| `datetime` | A vague deadline or exam time | `"2027-01-10T17:00:00+05:30"` |
| `number` | A vague CGPA or income limit | `7.5` |
| `text` | Vague documents, branches, hall or subject. Use commas between items | `"resume, semester 5 marksheet"` |

**Where the answer is saved:** always in the question's `answer`. For every type except `yes_no`, the code also converts it and saves it in the change's `resolved_value`.
A `yes_no` answer does not change any value. `"yes"` means the new rule also applies to students who have already applied, or that it is the same exam.

**AI wording.** After a notice is saved, `wording.py` asks the AI, in the background, to put the explanation in the typed questions in plainer English. The last sentence, the question itself, is never sent or reworded, because words like "in rupees a year" decide what the office types. Only the explanation goes to the AI, with every value and quoted line swapped for a mark such as `{0}`, so the AI cannot change them. A rewrite that adds a number, drops a mark or changes a "not" is thrown away. The `yes_no` questions are never reworded, because they decide who can still apply.

**Earlier answers.** For a typed question, the app shows what the office answered and approved for the same field, notice type and words. It is only a suggestion: the office clicks it, and still approves the change. Dates are never suggested, because "by Friday" is another day each time. Nor are answers about other rules, which can be lists of students. Notices that a student uploaded neither give nor get suggestions.

One change can need two questions. If the CGPA line is vague, ask for the number first. If that number could remove a student who has applied, then ask the `yes_no` question.

## Outcome (one for each student)

Check these from top to bottom and stop at the first match. "Could apply" and "can apply" mean the student meets the branch and CGPA rules of the old and the new notice.

| Student | `outcome` |
|---|---|
| The office's answer could change this student's result | `office_must_decide` |
| Applied, but does not meet the new rules, and the office said they apply | `no_longer_eligible` |
| Applied, and has something new to do or know | `new_task` |
| Not applied, could apply and still can | `new_task` ("The deadline or documents have changed") |
| Not applied, could not apply and now can | `newly_eligible` |
| Not applied, could apply and now cannot | `no_longer_eligible` |
| Anyone else | `not_affected` |

- Hold a student only if the answer could change that student's outcome. Rohan (7.2) waits for the CGPA answer. Meera (7.9) passes under either rule, so Meera does not wait.
- The `yes_no` question is only about students who have applied. A student who has not applied always follows the new rule.
- `no_longer_eligible` gives an `info` task that explains why. Like every task, it stays hidden until the office approves the change.

## Task

| Key | Meaning |
|---|---|
| `id` | `revision_id:student_id:change_id`, for example `rev1:asha:c_documents`. Two notices can never share a task id |
| `kind` | `action` (something to do) or `info` (something to know) |
| `status` | `waiting_approval`, `todo`, `done` or `cancelled` |
| `needs_changes` | The task stays hidden until **all** of these changes are `approved` |
| `replaced_by` | The id of the new task, if a later version replaced this one. Otherwise `null` |
| `reminded_at`, `reminded_by` | When the last reminder was sent, and by whom: `office` or `agent`. Missing if there was none. An older reminder has no `reminded_by`, and then it was the office |
| `title`, `detail`, `due`, `page`, `quote` | Shown to the student. `due` can be `null` |
| `confirmed_by` | Only for the exam fee: `"office"`. The student cannot mark this task as done |
| `event` | Only for an exam time: `{"name": "Mathematics exam", "starts": "2027-01-18T10:00:00+05:30"}`. "Add to calendar" uses this, or `due` |

Students only see `todo` and `done` tasks, and only from `published` revisions. The office can also see `cancelled` ones.

**What goes in `needs_changes`:** every change that the task mentions, plus every change that decided the student's outcome.
If a student was `office_must_decide`, **all** of that student's tasks must include that change. So if the office answers "no" for Rohan, the marksheet task needs `c_deadline`, `c_documents` **and** `c_min_cgpa`.

**Stuck** means an `action` task that is `todo` and is due within 24 hours or already late. Tasks with no `due` are never stuck.
The demo notice is due on 10 January 2027, so set `DEMO_NOW=2027-01-09T18:00:00+05:30` in the backend to show a stuck student. Show "Demo date: 9 January" on the screen, so nobody is misled.

## Check before publishing

1. Upload with `draft` set to `true`. The revision is made as usual, with `status` set to `draft`.
2. The office sees the changes, questions and outcomes, and can answer questions. Students see nothing.
3. Approving a change in a draft fails with error 409.
4. `publish` sets `status` to `published`. If another version of the same earlier notice is already published, it fails with error 409, and so does the upload. This does **not** approve anything. The office still approves each change.

A draft never touches the tasks of an earlier revision.

## Starting the sample again

"Try our sample" on the Upload page opens our two sample notices as a new draft, so everyone can try the app from the start.

- If the sample is an unused draft, it simply opens. Otherwise its old copy gets the status `archived`.
- Newer versions of it, and the copies that students made of it, are archived too. Nothing is deleted, and no other notice is touched.
- Students see no tasks from an archived notice, and answering or approving it fails with error 409.
- Everyone who logs in as the office shares the same notices, so this starts the sample again for everyone who has it open.

## When a student uploads a notice

The student confirms each change in place of the office. The revision works like any other, with these differences:

- `owner` is that student, and only they get an outcome, questions and tasks.
- It is never a draft, and it cannot get a third version.
- It never touches the office's copy. If the office has already published the same two files, also as a newer version, the upload fails with error 409.
- Work that the student finished in their own copy also counts in the office's copy, unless the office's documents include something more.
- The office's copy of the same two files has the same `files`. Each task that the office has shown replaces the student's own version of it. When none of the student's office tasks is waiting any more, all of their own tasks are hidden, and `replaced` is `true` in the list of their notices. Until then they keep the rest of their own tasks.
- Texts say "you confirmed" instead of "the office confirmed".
- Only the owner may open, answer and approve it, not even the office.

## Task repair, when a third version arrives

Upload the third notice with `previous_revision_id`. Its old notice is the previous revision's new notice.
Old tasks stay as they are until the office approves the new change. Then:

| Old task | What changed | What happens |
|---|---|---|
| `todo` | Nothing in it | Keep it |
| `todo` | Something in it, and it is still needed | `cancelled`, with `replaced_by` set to a new `todo` task |
| `todo` | It is not needed any more | `cancelled` |
| `done` | The finished work is still enough | Keep it `done` |
| `done` | Something more is needed | Keep it `done`, and make a new task for only the extra part |
| `waiting_approval` | Anything | `cancelled`. The new revision makes its own task |

Never change a `done` task.

- "Approves the new change" means that the new task is visible. Until then the old one stays, so nobody loses a task early.
- If a student is no longer eligible, all of that student's open tasks become `cancelled`. If they are back in later, "You are no longer eligible" is `cancelled` too.
- Finishing a task counts as applying and sending every document of that version. `samples/students.json` never changes.
- If a student applies after a new rule was approved, and that rule could remove them, the change goes back to `needs_answer`. The office has not decided about this student yet.
- Marking a `cancelled` task as done fails with error 409. The message asks the student to refresh the page.

## Calls between the screens and the backend

| Action | Call | Send | Get back |
|---|---|---|---|
| List the accounts | `GET /api/accounts` | | `[{"id": "office", "name": "Placement office", "role": "office"}, ...]` |
| Log in | `POST /api/login` | `{"account": "asha"}` | `{"token": "...", "account": {...}}` |
| Upload two notices | `POST /api/revisions` | `old_file`, `new_file`, and `draft` if only checking | Revision |
| Upload a third version | `POST /api/revisions` | `previous_revision_id`, `new_file`, and `draft` if only checking | Revision |
| A student uploads two notices | `POST /api/students/{id}/notices` | `old_file`, `new_file` | Revision |
| See the notices a student uploaded | `GET /api/students/{id}/notices` | | List of revisions, newest first |
| Start the sample again | `POST /api/sample` | | Revision, a new draft |
| Publish a draft | `POST /api/revisions/{id}/publish` | | Revision |
| Open a revision | `GET /api/revisions/{id}` | | Revision |
| See who is stuck | `GET /api/revisions/{id}/progress` | | See "Progress" below |
| Remind stuck students | `POST /api/revisions/{id}/reminders` | | `{"sent": [{"student": "Asha", "title": "..."}], "already": 0}` |
| Mark who paid the exam fee (office only) | `POST /api/revisions/{id}/paid` | `file`, a CSV with an `id` column | `{"paid": ["Asha"], "already": [], "no_fee": [], "unknown": ["rahul"]}`. The same list again changes nothing |
| Office home page | `GET /api/home` | | See "Home pages" below |
| A student's home page | `GET /api/students/{id}/home` | | See "Home pages" below |
| A student asks a question | `POST /api/students/{id}/ask` | `{"question": "Can I still apply?"}` | See "Questions from students" below |
| List the students | `GET /api/students` | | `[{"id": "asha", "name": "Asha"}]` |
| Answer a question | `POST /api/revisions/{id}/questions/{question_id}` | `{"answer": "10:00"}` | Revision |
| Approve changes | `POST /api/revisions/{id}/approve` | `{"change_ids": ["c_deadline"]}` | Revision |
| See a student's tasks | `GET /api/students/{id}/tasks` | | List of visible tasks |
| Mark a task as done | `POST /api/tasks/{id}/done` | | Task |
| See my results and reports | `GET /api/students/{id}/reports` | | `{"results": [...], "reports": [...]}` |
| Report a mistake | `POST /api/students/{id}/reports` | `{"revision_id": "rev1", "kind": "details", "text": "..."}` | Report |
| See the reports without an answer | `GET /api/reports` | | List of reports, oldest first |
| Answer a report | `POST /api/revisions/{id}/reports/{student_id}` | `{"decision": "wrong", "reply": "..."}` | Report |

- Approving a change that is still `needs_answer`, or any change in a `draft`, must fail with error 409.
- Publishing a third version fails with error 409 until every change in the version before it is `approved`.
- Marking a task as done must fail with error 409 unless it is `todo`.
- Errors look like `{"detail": "Please answer the question first."}`.

### Who may do what

After the login, every call sends `Authorization: Bearer <token>`. Without it the call fails with error 401, and with the wrong account with error 403. `auth.py` checks this in one place, before every call.

| Account | May |
|---|---|
| Everyone, without login | See the accounts, log in, and open the health check |
| Office | Everything for the office's notices, and look at each student's tasks |
| Student | See and finish their own tasks. Upload, open, answer and approve their own notices |

A new call is for the office only, until it is added to a list in `auth.py`. The accounts are made up and have no password.

## Progress

`{"now": "2027-01-09T18:00:00+05:30", "demo": true, "students": [...]}`. `demo` is `true` when `DEMO_NOW` is set.
Each student has an `id`, `name`, `state`, `open_question` and `tasks` (only the `action` ones). The most urgent students come first.

| `state` | Meaning |
|---|---|
| `stuck` | Something is due within 24 hours, or already late |
| `todo` | Something to do, and there is still time |
| `waiting` | The office must answer or approve first |
| `finished` | Everything is done |
| `nothing` | Nothing to do for this notice |

Tasks from earlier versions count too, until they are done or cancelled. Each task also has `reminded_at`.

## Home pages

Both only show what is already saved. `home.py` decides nothing and saves nothing.

- **Office:** `{"now", "demo", "notices": [...]}`, newest first. `needs` is the one thing to do next: `publish`, `answer`, `approve`, `report` (a student reported a mistake), `remind` or `null`. `reports` counts the reports without an answer. `steps` are the agent's five steps (Compare, Decide, Ask, Act, Follow up). Each has a `state`: `done`, `now` (it is busy with it), `you` (it waits for the office) or `later`. `news` has the newest 20 lines of the activity logs that the office did not write itself: `{"id", "title", "at", "who", "what"}`. The browser remembers the newest one it showed, and marks what came after it as new.
- **Student:** `{"now", "demo", "student", "tasks", "notices"}`. A notice is only here once **every** change in it is approved, so a student never hears about a case that is still open. The family income is never sent.

## Notice page

`watch.py` looks at a notice page every minute, or every 15 minutes if `NOTICE_PAGE` is set to a real one. It reads the first 10 PDFs on it that are on the same website. Two notices are versions of one notice if the type, the title and, for an exam, the subject match. The newest is compared with the version we already have, or with the one before it on the page. The result is always a draft. If two versions have the same date, it does not guess.

On a real page:

- It follows the website's `robots.txt`, and calls itself `ChangeRadar`.
- Links in the menu, header and footer are skipped, unless the page has no others. So are files whose name or link says that they are something else, such as a fee structure, a syllabus or a merit list.
- A file is downloaded again only if the website says that it changed, or cannot tell. The AI reads each version once.
- A file with 10 or more long roll numbers (8 digits or more, or like `1RN21CS001`) is not sent to the AI, because it is usually a list of students. This check is in `reader.py`, so it also covers uploads. It does not recognise a list with only names, or with short roll numbers.
- If more than 3 files are not notices that we can use, `notes` has one line for all of them.

The office's home page gets this as `watch`: `{"name", "url", "demo", "every_minutes", "checked_at", "files", "notes", "found": [{"id", "title", "file_name", "at"}]}`. `notes` say what the agent could not do by itself.

- `POST /api/watch/check`: look now.
- `POST /api/watch/demo`: put a revised exam notice on our made-up page. What was made from it earlier is archived, so everyone can see it found again.
- `GET /notice-page`: the made-up page itself. It needs no login.

## Questions from students

The AI gets the question and the titles of the approved notices, and chooses up to 12 lookups. Code checks them and does the looking up, so the AI never sees the student's details and never writes the answer.

`{"chosen_by": "ai", "lookups": [{"tool", "field", "notice"}], "blocks": [...]}`. `chosen_by` is `words` when both AIs failed, or found nothing, and we matched words in the question, and `null` when there is no notice yet. No `blocks` means that we cannot answer it.

| Block `kind` | Shows |
|---|---|
| `detail` | One field, before and now, with its line. `confirmed` means that a person answered it, because the line was unclear |
| `result` | This student's `outcome` and `reason` |
| `task` | Something still to do. `can_finish` is `true` when the student said it is done, and the page then shows the button |
| `nothing` | There is nothing left to do |

## Hindi and Marathi

Everything is saved in English. A student's page sends the header `Accept-Language: hi` or `mr`, and the backend translates its own texts in the answer.

- The translations are fixed texts, not made by an AI: `backend/languages.py` for tasks, reasons, questions and errors, and `frontend/src/languages.ts` for the pages.
- `quote` is never translated. Names of documents, branches, subjects and notices stay as they are in the notice.
- **When you change a sentence that students see, change it in `languages.py` too.** `tests/test_languages.py` fails if a sentence has no translation. On the live site it would stay in English, never half translated.
- The office works in English. A browser that asks for Hindi by itself, for example with `hi-IN,hi;q=0.9`, gets English too.

## Activity log

`log` in a revision is a list of `{"at": "...", "who": "Office", "what": "Approved: deadline"}`, oldest first. It is missing in the sample.

- `who` is `Office`, a student's name, or `ChangeRadar` for what the app did on its own.
- It has uploads, publishing, answers, approvals, reminders and finished tasks. Anything that failed is not in it.
- `at` is always the real time, even when `DEMO_NOW` is set.
- To add a line, call `activity.add(revision, who, what)` before you save the revision.

## Reminders

"Run reminders now" on the Progress page reminds every student who is stuck. The reminder is saved on the task and shown on the Student tasks page. Nothing is sent by email or phone.

- The office can remind each task once in 24 hours. `already` counts the tasks that were skipped for this reason.
- If the office does nothing with the notice for 10 minutes, the agent reminds the stuck students itself. It does this once for each task, and only if nobody reminded them before.
- The button still works after that, because a reminder from the agent does not count for the 24 hours.
- The agent looks once a minute while the app is awake. The free server sleeps after 15 minutes without visitors, so then it happens after the next visit.
- The agent leaves out notices that a student uploaded.
- Tasks that are done, cancelled, still hidden or in a draft never get one.

## Report a mistake

A student can say that a result is wrong. The rules work out the result again, and the office gets the report with the proof. No AI is used.
It is saved in `reports` in the revision, which is missing until the first report.

| Key | Meaning |
|---|---|
| `student_id`, `kind`, `text`, `at` | Who reported what, and when. `kind` is `details`, `notice` or `other` |
| `reason`, `same` | The result after checking again, and if it is still the same |
| `checks` | One for each detail: `field`, `value`, `confirmed`, `quote`, `page`, and `yours` and `fits` for this student |
| `decision`, `reply`, `answered_at` | The office's answer: `right` or `wrong`. `null` until then |

- Only a published notice with every change approved can be reported, and only its newest version.
- A student has at most one open report for each notice.
- A report or an answer never changes an outcome or a task.
- `yours` never has the family income, only "Within the limit" or "Above the limit".

## Emails

`messages.py` sends them with Brevo, in the background. They are off until `BREVO_API_KEY`, `EMAIL_FROM` and `STUDENT_EMAILS` are set.

- A student gets one email about a notice once every change in it is approved, one for each reminder, and one when a task is no longer needed.
- Only the addresses in `STUDENT_EMAILS` get one, never an address that somebody typed or uploaded in the app. Anyone can log in to the demo, so without this rule a stranger could send emails to anybody.
- At most 60 emails in 24 hours.
- An email has the title, deadline and source line of each task. It never has `detail` or `reason`, because the marks can be in there.
- Notices that a student uploaded are left out, and so are notices with nothing new since yesterday.

They are saved in `messages` in the revision, which is missing until the first one: `student_id`, `kind` (`new`, `reminder` or `off`), `tasks`, `at`, `tries` and `status`: `sending`, `sent`, `later` (tried again, 3 times at most) or `failed`. The address is never saved.

## What should happen in the demo

| Step | Expected result |
|---|---|
| 1. Upload both notices | 5 changes, 2 questions, 3 students affected. Same as `samples/revision.json` |
| 2. Approve the 3 clear changes | Asha and Meera each see 1 task. Rohan and Kabir see nothing |
| 3. Answer the time question: `10:00` | That change becomes `clear`. Students still see nothing new |
| 4. Approve the reporting time | Asha and Meera each get an `info` task: "Report at 10:00 AM" |
| 5a. Answer the CGPA question: `yes`, then approve | Rohan becomes `no_longer_eligible` and gets an `info` task that explains why |
| 5b. Or answer it: `no`, then approve | Rohan becomes `new_task`, with the same marksheet task as Asha, plus the reporting time if it is approved. Between the answer and the approval, Rohan still sees nothing |
| 6. Asha marks the marksheet as done | The office screen shows Asha finished and Meera still to do |
| 7. Upload `notice_v3.pdf` as a newer version, as a draft | 2 changes (deadline 12 January, and a passport photo), 0 questions. Students still see their old tasks |
| 8. Publish it and approve both changes | Asha's marksheet stays done, and Asha only gets "Upload your passport photo". Meera's old task is replaced. The reporting time and Rohan's result stay as they were |

## More students for testing

These are in `samples/extra_students.json`, with the expected outcome for each before the office answers.

| Student | Expected | Why |
|---|---|---|
| Dev: Computer, 8.0, not applied | `new_task` | Can still apply, but the deadline and documents changed |
| Isha: IT, 7.2, not applied | `no_longer_eligible` | Could apply before, and now cannot |
| Tara: Electronics, 7.1, not applied | `not_affected` | The branch is new, but the CGPA is too low |
| Neel: Computer, 8.5, applied, marksheet already submitted | `new_task` | Nothing to upload, but the reporting time will change (`info`) |

## Rule for changing this file

Do not rename or remove anything without telling the other person first. Adding a new key is fine.

## The student list

The office can add students from a CSV file (`students.py`). The demo students stay in `samples/students.json`.

- Columns: `id`, `name`, `branch`, `cgpa`, `applied`, `family_income`, and optionally `submitted`, `subjects`, `scholarship_applied`, `scholarship_submitted`, `email`, `phone`. A semicolon separates two items in one cell.
- One bad line stops the whole file. A student with the same `id` as an uploaded one is replaced. At most 200.
- A new student is included in the notices uploaded from then on.
- "Remove uploaded students" also takes their outcomes, tasks and reports out of the notices.
- Saved in one row, `students:list`, of the `revisions` table. `store.load_all()` leaves it out.
- Calls, all office only: `GET`, `POST` (a `file`) and `DELETE /api/student-list`. The list shows emails and phone numbers partly hidden, because the demo is open to everyone.

**Passwords.** Each newly uploaded student gets a random password of 10 letters and numbers. The office sees it once. We save only a salted fingerprint (scrypt).

- They log in with their id and password: `POST /api/login` with `{"account", "password"}`. The demo accounts still open with one click, and `GET /api/accounts` lists only those.
- Five wrong passwords lock that id for 15 minutes (`429`).
- `POST /api/student-list/{id}/password` makes a new password (office only).
- A new password or a removal ends that student's old login straight away. Uploading the same list again does not.
- This keeps uploaded students apart from each other. It does not keep their data from the office account, which anyone can open in this demo, so use made-up students only.
