# Research

Related: [CHANGELOG.md](CHANGELOG.md), [LEARNINGS.md](LEARNINGS.md), [TESTS.md](TESTS.md).

## Search plan

Four tracks; every refresh runs at least one query on each, limited to the time since the last check (`<year>` is the current one).

Subject (resumes, screening, interviews):

- arXiv, newest first: `http://export.arxiv.org/api/query?search_query=abs:%22resume+screening%22+OR+abs:%22job+interview%22&sortBy=submittedDate&sortOrder=descending&max_results=25`
- `applicant tracking system resume parsing test <year>`; `automated employment decision tool law <year>`
- `https://hn.algolia.com/api/v1/search_by_date?query=interview&tags=ask_hn` for how hiring managers interview now

Tooling (what already does this job):

- GitHub releases of `rendercv/rendercv`, `reactive-resume/reactive-resume` and `srbhr/Resume-Matcher`; the schema at `https://jsonresume.org/schema`
- `https://registry.modelcontextprotocol.io/v0/servers?search=resume` (and `search=job`); `path:SKILL.md resume` on GitHub code search

Practice (what candidates and hiring managers report):

- `hiring manager resume tailored AI generated what I look for <year>`

Testing (is the advice right):

- `resume language model screening bias audit <year>`
- `cr.py lint` on one PDF and one DOCX made by each renderer named above

## 2026-11-25: first pass
- Prior art: JSON Resume (MIT schema), RenderCV (MIT, local renderer), Reactive Resume (MIT web app), Resume-Matcher (Apache-2.0, keyword and similarity scoring). careerwright reads JSON Resume and keeps its own scoring stdlib-only; no code copied.
- MCP servers exist (JobApply-MCP-Server, resume-mcp, jobContextMCP and others); none bundled. Check again before building one.
- ATS parsing: single-column plain text parses reliably; tables, columns and text boxes get interleaved or skipped. Text PDFs and DOCX parse alike; scanned PDFs fail.
- Cover letters: vendor-run hiring-manager surveys say tailored letters help and generic ones hurt. Soft evidence.
- Structured (STAR) behavioural interviews predict performance better than unstructured ones (Schmidt and Hunter 1998; Levashina et al. 2014). Spoken rehearsal beats silent review.
- Tracker stages common across tools (Huntr, Teal, Simplify): wishlist, applied, interview stages, offer, rejected or archived, with follow-up dates.

### R-20261217-1 · 2026-12-17 · Auditing writer-model bias when LLMs both write and screen job applications
- Summary: 414,000 evaluations: screeners consistently rank letters by which model wrote them; letters from small local models lose, about 2 of 25 qualified candidates displaced in the worst pairing, driven by a few stylistic cues. For careerwright: draft cover letters with a frontier model or review style against those cues; never ship a small local model's draft unedited.
- Track: subject
- Sources: https://arxiv.org/abs/2610.41866
- Magnitude: minor
- Applied: none (note from the institutions backfill, technique-harvest candidates/inst-2026-backfill-keepers.json)

### R-20261221-1 · 2026-12-21 · What interviewers say they do now that candidates have AI
- Summary: A hiring manager asked how to interview developers; the 37 replies fall into four formats. Live task with any AI tool allowed, screen shared, questions while the candidate works, and traps planted in the brief. Conversation only: past projects, design reasoning, no code. Reading and judging unfamiliar code. Supervised writing on an offline machine. The asker used a take-home style task and doubts it still works. For prep: ask the recruiter whether AI is allowed; if it is, practise talking through choices while driving the tool and checking its output aloud. Opinions of forum posters, not a survey.
- Track: subject
- Sources: https://news.ycombinator.com/item?id=50903238
- Magnitude: minor
- Applied: references/prep.md, The process

### R-20261221-2 · 2026-12-21 · Interview answer frameworks that close on the look back
- Summary: an MIT-licensed bank of 152 robotics and automation interview questions, 13 topic files, no links or sources. Its 12 behavioural answers are frameworks, not model answers: 9 name what the interviewer listens for, and the strongest close on what changed afterwards (a process change, a check added). Its README promises a follow-up per question, but 2 of 152 carry one, and its contributing format's difficulty tags appear on none. For careerwright: two of the eight STAR questions (`failure`, `tradeoff`) ask for that look back, and `score` gave an answer that skipped it full marks. `score --type failure|tradeoff` now notes a missing look back, reading only the last two sentences. Hints only: on a held-out set of 20 answers written after the rule was frozen it noted 10 of 10 answers without a look back and 2 of 8 answers with one (a look back phrased without a stock word), and changed no score. After curly apostrophes and "taught me" were accepted, a second held-out set of 12 answers gave 6 of 6 and 1 of 6. The topic questions themselves (PID, kinematics, PLC, ROS) are domain content no target owns.
- Track: subject
- Sources: https://github.com/ishandutta2007/Awesome-Automation-Robotics-Interview-QA
- Magnitude: minor
- Applied: `cr.py score` look-back note (harvestwright ledger ishandutta2007-awesome-automation-robotics-interview-qa)

### R-20261223-3 · 2026-12-23 · A posting page that loads is no proof that the job is still open
- Summary: Firecrawl's guide for its scraping API keeps two questions apart: how old the page is, and whether the thing on it is still active. A 200 with text answers neither. Tested on 2026-12-23 by asking five applicant systems, six companies in all, for a job id that does not exist, following redirects. Greenhouse (two companies) and Workable answered 200 with the company's careers page; the only sign was `?error=true` or `?not_found=true` in the final address, and none of the usual words ("no longer open", "not found") stood in the page. Lever, Ashby and SmartRecruiters answered 404. The public Greenhouse and Lever job APIs also answer 404 for a missing id. Jobs that really closed were not tested; they may show a page of their own.
- Track: practice
- Sources: https://github.com/firecrawl/firecrawl (skills/firecrawl-build-scrape/references/freshness-and-liveness.md)
- Magnitude: minor
- Applied: skills/careerwright/SKILL.md, Tailor a resume, step 1

### R-20261231-1 · 2026-12-31 · The offer, and answers that start late
- Summary: from Gayle Laakmann McDowell, Cracking the Coding Interview, sixth edition, 2015 (ch. IV, V, VIII). Compare the whole package and not the salary, ask for a specific amount, keep situation and result short and give the words to the action. Her promise that no recruiter takes back an offer over a negotiation has no source. Checked against a field experiment with job seekers in US tech (Cullen, Pakzad-Hurson and Perez-Truglia, 2025, not peer reviewed): 47.6% of those with an offer in the control group negotiated, 48.2% of these got more, on average 13.9% where it worked. A message of encouragement alone raised attempts by 7.3 points and gains by 6.5. Paid coaching at a discount changed the attempts little. Of those who answered a question about backlash, 1.9% had met it already, withdrawn offers included. So the risk is small and not zero. About 40% of the offers were verbal, which are easier to take back.
- The late start note was set on 21 answers from a public list of interview questions (0 noted), frozen, and then tried on 16 answers written for it: 8 of 8 with a long situation noted, 0 of 8 balanced ones. The same 16 showed that `score` missed actions and results in other words: action seen in 3 of 8 balanced answers, now 8; a result with a number in 7 of 16, now 16. With the last two sentences cut off it still sees a result in 4 of 16 (before, 1).
- Checked by a second session on answers from elsewhere: 263 with labelled parts from 40 public repositories (test answers by many hands, some made by models). "A number in the last three sentences" passed 145 of 263 answers whose result had been cut off (the rule of 0.3.1: 53), because steps have numbers too. Now a sentence that only tells a step does not count, unless it says what it cut, raised or saved: 60 of 263, and 167 of 178 stated results are seen (0.3.1: 99). The rule was set on half of the repositories; on the other half 89 of 95 and 37 of 135. The figures of the study were read again in the paper: all hold.
- Book rules without a check: try again after 6 to 12 months, ask a little above the aim, one to four weeks until the deadline.
- Not taken: her spreading of stock over three years (vesting is asked for and used), the pages on single companies, and her advice on which languages to leave out.
- Track: subject
- Sources: the book above; https://www.nber.org/papers/w33903; https://www.cooley.com/news/insight/2026/2026-10-08-california-amends-stay-or-pay-law-to-january-1-2027-and-expands-exceptions; https://huggingface.co/datasets/shristi79/Popular_Interview_questions_and_answers (test answers)
- Magnitude: moderate
- Applied: `cr.py offer`, `cr.py score`, `cr.py track due`, references/offer.md

### R-20270101-1 · 2027-01-01 · The opening question and the person behind the posting (Michael Thompson, Shy by Design)
- Summary: twelve habits of a career coach who stutters, mostly memoir. Usable: write out answers to the common questions before saying them (ch. 4), have "tell me about yourself" ready (ch. 2, 5), one aim per message and an easy no (ch. 5), a note on each person after an answer (ch. 6), acquaintances before strangers (ch. 8). Checked against papers, abstracts only: Burks and others 2015 (nine firms, referred applicants more likely to be hired), Brown and others (one firm, the same, stronger at lower skill levels), Rajkumar and others 2022 (LinkedIn experiments over five years: an inverted U, moderately weak ties best), so the book's plain "weak ties" is too simple. The opener check was measured on 209 first-person answers from public repositories: 148 to write it, 61 from other repositories after it was fixed; after those, one more round of wording (bare "the job" no longer counts). A second reader then wrote 20 answers in the words of nurses, electricians, teachers, drivers and the like: the phrase rule was right on 4 of 20, so it became a guess shown with its evidence, and the reader says with `--why` what the ending does.
- Track: subject
- Sources: https://doi.org/10.1093/qje/qjv010, https://doi.org/10.1086/682338, https://doi.org/10.1126/science.abl4476
- Magnitude: minor
- Applied: `cr.py interview` and `score --type opener`, references/letters.md, SKILL.md. Not applied: contact dates per person in the tracker (nobody has used the tracker long enough to show the need), a message every two weeks (the source is about friendship).
