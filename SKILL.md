---
name: lesson-comic
description: Build an illustrated comic lesson (AI pictures, HTML speech bubbles, glossary, true/false and quiz) for ONE chapter of a school curriculum unit, strictly aligned to the book the child is tested on. Use when the user types /lesson-comic, names a chapter ("do chapter 8", "Life in a Castle", "make the comic for Magna Carta"), asks to rebuild or fix a chapter, or asks to set up a new unit from a curriculum zip (history, science, any grade). Also use for `/lesson-comic push`, "push to the kid's Mac" or "publish the comics" (run the content repository's publishing script), alone or after a chapter request. Content lives in grade-N/subject/unit/ under the content root; resolve the root from LESSON_COMIC_ROOT or the current content git checkout.
---

# lesson-comic

Turns one chapter of a curriculum unit into a verified comic lesson page. Read
`references/example-v2-data.js` for the data shape; use the requested book for the content.

## Where things live
```
<root>/                                      index.html = the ONE home page (all grades/subjects/units/chapters)
└── grade-N/<subject>/<unit>/
    ├── unit.json            manifest: chapters, status (todo|ready), PDF page ranges, style, license text
    ├── source/<zip>         the curriculum zip (kept here, never in Downloads)
    ├── work/chNN/           extracted text, scenes.tsv, keys.json, maps.json, candidates/, rejected/, review.txt
    ├── index.html           unit page (generated)
    └── chNN-slug/           the chapter: data.js (all content), index.html (generated), NN-slug.webp/svg
Tools: ~/.claude/skills/lesson-comic/tools/   (call them by absolute path; they take <unit-dir> or <chapter-dir>)
```
Set `T=~/.claude/skills/lesson-comic/tools` and resolve `R=$("$T/school-root.sh")`.
`LESSON_COMIC_ROOT` takes precedence; otherwise run from the content git checkout containing `grade-*/`.
Accepted panel art is WebP; candidate and master images remain PNG in `work/chNN/`.

## `push` parameter (publish through the content repository)
A push is requested only by an affirmative instruction to do it now: `push`, "push to the kid's Mac", "publish the comics". Questions ("how do I publish the comics?"), negations, quoted phrases and hypotheticals are NOT requests. Without a request, never push: building a chapter does not publish it.
- **Command:** resolve `R` as above, then run `git -C "$R" pull --ff-only origin main` followed by `"$R/publish/push.sh"` if that script exists. If it is absent, report that publishing has not been configured. Stop on a failed pull; merged chapters must be present before the script builds or deploys the site.
- **What it does:** the content repository's `publish/push.sh` owns the destinations and configuration, including any web deployment or copy to the kid's Mac. Report its deployment URL and copy summary when supplied. Report the exact error on failure and stop; do not change publishing configuration or retry with different flags.
- **Push only** (the request is just the push: no chapter, no zip/unit setup, no rebuild or fix): run the command, then STOP. Skip everything below: no check-prereqs, no chapter resolution, no runbook, no "open the chapter page".
- **Push plus other work** (e.g. `/lesson-comic chapter 2 push`, or "set up this zip, then push"): do the work as normal first. Push only after the full ready gate passed with nothing waived (`align.py`, `qa.js`, `study.js`, and for science `teacher-smoke.js`), `unit.json` says `ready` and `build-index.py` ran. Otherwise do not push, and say why.

## Start of every request
1. `tools/check-prereqs.sh --provider <unit style.imageProvider, default gemini>`: stop and report if anything is missing.
2. Resolve the chapter: resolve `R` as above and search every `$R/grade-*/*/*/unit.json` for the number or title the user gave.
   Ask only if two units match or nothing matches. A new zip means a new unit: see "New unit" in `references/runbook.md`.
3. Follow `references/runbook.md` step by step (pipeline v3 order: sources → text → author → checks → **Codex content review** → pictures → ready.py). Read `references/gotchas.md` before generating any image.

## Hard rules (each one cost real time once)
- **The book is the only source.** Teach the Student Reader's version, keep its hedges ("might have been", "parts of"), and when the Teacher Guide
  contradicts the Reader, use the Reader and say so in the README. The child is tested on this.
- **Pictures never carry facts the book does not state.** Maps and diagrams are built as SVG (`maps.mjs`), never drawn by AI. AI images must contain no text. A "which picture shows..." question may ask only about what that panel's BOOK sentence says, never an incidental drawn detail; and compare every picture with the Reader (posture, roles, counts).
- **Prove the sources first.** `tools/find-sources.py` searches, validates and installs the Teacher's Guide and records every attempt in `sources.json`. A unit is never built on "there is no guide" unless the state is `not-found-after-search` AND a human confirmed it (Robin Hood's guide was missing from Core Knowledge's listing page and was found only at the end).
- **Review content BEFORE pictures.** `tools/codex-review.py run <unit>` (one Codex run per chapter, in parallel) right after the chapter's data.js passes align and qa-check; fix, then run it again. Picture prompts come from that content.
- **Never overwrite an accepted image.** `tools/genall.sh <chapter>` generates into `work/chNN/candidates/` (preflight first; stops all streams on a quota error); `tools/images.py` is the one record of every picture (`sheet`, `borders`, `accept`, `deframe`, `redo --fix`). Look at every image.
- **Only `tools/ready.py <chapter> --root <school>` sets "ready"**: it stages align, qa-check, the Codex review check, all pictures accepted, qa.js, study.js (+ teacher-smoke for science), then commits status, the previous chapter's Next link and the indexes, rolling back on any failure. Look at every composite sheet first.
- **Official keys come from the Teacher Guide**, written into `work/chNN/keys.json`; never invent or infer an answer key.
- **Credits are mandatory** on every page (the build does it from `unit.json`); keep the publisher's non-endorsement wording.
- **The standard** (`references/standard-v2.md`, set `meta.standard: 2`): 30+ pictures, checkpoints after each section, a 15+ question Boss quiz, Fact or Fib, bonus games, 4 deep questions, stars and a badge. Present the panel plan and count before generating images. Chapter 5 predates it (standard 1) and is left as it is.
- Voice: a world-class teacher at the child's grade level; follow auto-humanize for prose; no panel limit; speech bubbles are HTML.
- Finish by opening the chapter page (`open <path>`) and printing its absolute path. Report caveats plainly (approximate map outlines, any
  image flaws left in, anything unverified). If a check failed and was waived, say which and why. Then push if `push` was asked and the gate passed with no waivers.

## Science and the grown-up page (added with the Investigating Waves unit)
Science chapters add SVG diagrams (never AI), an interactive lab, "Try it yourself" boxes, "Wait, is that true?" trap cards and a Quick path (see `references/standard-v2.md`, "Science extras"). `tools/build-teacher.py <unit-dir>` writes the grown-up quiz page `<unit>/teacher.html`
(an oral quiz deck, spoken questions and a progress tracker, generated from the verified question banks; quizzes only, no lesson text); `tools/teacher-smoke.js` tests it; `build-index.py` links it. A science chapter is ready only when `align.py`, `qa.js`, `study.js` AND (for the unit) `teacher-smoke.js` exit 0.

## After every run: improve the skill
Once per top-level build, fix or unit-setup request (a failed attempt that taught something counts). **Never** for push-only requests (the push STOP rule wins), read-only questions, test or review runs, or this learning pass itself.
1. **Capture.** Did anything cost more than 10 minutes, recur, or produce a wrong output that a rule, gotcha or small tool change would have prevented next time? If not, say "no skill learnings this run" and stop. Otherwise `tools/skill-learn.py new <topic>` (the folder is `~/.lesson-comic-learnings/<date>-<topic>/`, outside every repo) and fill `proposal.json`: one candidate per learning with `id`, `what` happened, `cost`, `evidence`, `why` it generalizes, and the exact `patch` (unified diff, `a/` and `b/` paths relative to this skill folder; a deletion uses `+++ /dev/null`). Patches hold generalized rules and synthetic examples only: no child details or performance, unit text, answer keys, private paths or credentials. Unit-only facts go to that unit's README or memory. A large tool redesign is not a candidate: list it as a maintenance proposal for the user.
2. **Codex reviews the proposal:** `skill-learn.py review <dir>`. Exit 0 = every candidate accepted or rejected; if none was accepted, report that and stop. For `revise`, edit that candidate as told and review again (any edit makes its old verdict stale).
3. **Stage + test:** `skill-learn.py apply <dir>` applies only the fresh accepted patches to a copy and, when `tools/` or `tests/` changed, runs `tests/run-all.sh` on a scratch school clone. The live skill is untouched; a failure stops here.
4. **Codex reviews the staged result:** `skill-learn.py check <dir>`. An open high or medium finding blocks it: revise the candidate and go back to step 2.
5. **Promote:** `skill-learn.py promote <dir>` (refuses if the staged tree or the live skill changed since steps 3-4). Run the full skill suite, commit and push the tested changes to the skill repository, then open a content-repository PR bumping `.lesson-comic-rev` to that pushed commit. The pin bump is maintainer-reviewed. Pull the updated skill on each other build machine before its next run. Report applied, rejected, pending and maintenance proposals, test results, the skill commit and the pin-bump PR.
Budget per proposal: 5 Codex calls, 2 review rounds, 2 check rounds, retries included (exit 6 when spent): then report what is pending and stop. Exit 4 = another pass holds the lock.
