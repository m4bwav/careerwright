# Research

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
