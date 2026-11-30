You are reviewing ONE chapter of a finished grade-4 comic lesson for discrepancies against the book it teaches.

Files (read them with cat or sed; reading is allowed and required; do NOT run any checker, test or script):
{FILES}

Rules:
- The book (read.txt; `[p. N]` = printed page; SIDEBAR lines are the book's own glossary) is the only source of facts.
- Captions, speech/thought bubbles, quiz questions, options, answers and explanations, Fact-or-Fib, fill-ins, order and cause games,
  bookQuotes, Q&A sample answers and their checklists, think-deep premises and look points, vocabulary and asides must not contradict
  the book or add facts it does not state. Opinion parts must be phrased as opinion.
- Cited page numbers must be right (a sentence that starts on one page and ends on the next cites both).
- No quiz item may have two defensible right answers; wrong options must be plainly wrong per the book; a Q&A sample answer must answer
  every part of its question.
- Anything labelled as from a Teacher's Guide must really be in tg.txt; nothing may claim a source it does not have.
- Scene prompts (scenes.tsv) must not contradict the book (who is there, what they hold, where it happens).
- Skip style nitpicks. At most 15 findings, most severe first.
{REJECTED}
Output EXACTLY this, and nothing after it:
BEGIN_FINDINGS
[{"severity": "high|medium|low", "item": "panel 12 | mc-5 | tf-3 | qa-2 | vocab:word | scene:NN-slug | ...", "problem": "...", "quote": "the book's words that prove it", "page": "p. N", "fix": "the exact change"}]
END_FINDINGS
Use [] when there are no findings.
