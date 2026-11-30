# Standard 2: what every new chapter contains, and how to write it well

Set `"meta": {"standard": 2}` in `data.js`. `align.py` then FAILS (not warns) when a rule is missed, unless `meta.countExceptions.<area>` holds a written reason
(areas: `pictures`, `mc`, `deep`, `checkpoints`). Chapter 5 predates this and is on standard 1 (warnings only). The worked example is
`references/example-v2-data.js` (built from Chapter 5's facts; its 31 panels reuse Chapter 5's pictures, so copy the SHAPE, not the content).

## The shape of a chapter
The page tells the child: **Short on time?** read the comic, do the quick checks, then Boss quiz round 1 and one game. **Want the badge?** answer all the quiz questions and Fact or Fib
(the badge needs 80% of the stars for ALL mc + tf items). Games add bonus stars; Think deep has no score.
1. **The comic**: 30 or more panels (more is fine). Plan them section by section, and present the plan (count per Reader section) before generating.
   Beyond one-fact panels use: a **section opener** per Reader section, **zoom-ins** on details the BOOK names (a decorated scabbard, the crown),
   and splits of dense pages. Every panel keeps a verbatim `book` quote and a Reader page.
2. **Checkpoints**: 2 to 3 questions after each section, taken from the same banks (below) by tagging an item `"sec": "<section key>"`.
3. **Boss quiz** (`mc.mode: "boss"`): all `mc` items, in rounds of five. 15 or more questions.
4. **Fact or Fib** (`tf.mode: "fib"`): the official activity page plus extras.
5. **Bonus games** (each optional): put it in order, word match (`matchWords: true`), cause and effect, "who says it in our comic?", "real words from the book".
6. **Think deep**: 4 or more questions, one each of: `why`, `compare`, `whatif`, `judge`. Ungraded.
7. **Stars and badge** (`badge: {"name": "..."}`): 2 stars for a first-try right answer, 1 for right after a wrong one; "Try the ones I missed" reopens
   those for 2. Badge at 80% of the core maximum (mc + tf items x 2). Bonus-game stars add to the total but the total is capped at the core
   maximum, so bonus can help and never replaces the core. Written answers and skipped games are not counted.

One bank, several views: an item in `mc`/`tf` appears in the Boss quiz / Fact or Fib AND (if it has `sec`) in its checkpoint; answering one answers both.

## Item ids and keys
Every gradable item has a stable `id` (`mc-unit-q6`, `tf-ap5.1-3`...). Official answers live in `work/chNN/keys.json` under `answers`:
`{"answers": {"mc-unit-q6": 2, "tf-ap5.1-3": true}, "vocab": [...], "bqPoints": 8, "timelineYears": ["800"]}` (multi-answer: `"mc-unit-q1": [0, 2]`).
An item with an official key is tested against the BOOK's key; `align.py` and `study.js` fail if `data.js` disagrees. The old positional
`tf` / `mc` arrays in keys.json still work (Chapter 5 uses them).

## Writing each item (what to do, and what not to do)
**Quiz question (`mc`)**: tests one idea from one sentence. `evidence` is that sentence, copied verbatim; the right option must share more of its words
than any wrong one, and must not differ from it by a "not". Four options; wrong ones must be plausible but plainly wrong from the book.
- Good: "How deep is the pond?" / synthetic evidence "The pond is three feet deep."
- Bad: "Which is NOT true about Charles?" (negation traps a 9-year-old and the checker). Bad: a distractor that is also true (two right answers).
- Choose-all: `"a": [0, 1]`, phrased "Which TWO...". Picture choice: options `{"panel": n}`; the question may ask only what the PANEL'S `book` sentence says
  (evidence must be inside the correct panel's `book` and in no wrong panel's). Never ask about a detail the artist invented (a hat colour, a horse).
**Fact or Fib (`tf`)**: `[statement, true|false, explanation with a page, {id, sec?, evidence}]`. Extras need `evidence` unless an official key exists.
The explanation must cite a page "(p. 38)". Make a fib by changing ONE fact (a year, a place); do not just add "not".
**Put it in order**: steps listed in the CORRECT order, each with `evidence` and a `year` that appears in that evidence sentence, years strictly increasing.
Years always win: an `after` link is allowed only where a step has no year, and it cannot contradict a year. For events without years use `"after": "<previous step id>"` and evidence stating the order. NEVER order by the page they appear on: the Reader tells the 790s
(p. 40) after the coronation in 800 (p. 38).
**Cause and effect**: each pair needs ONE passage (`evidence`, contiguous in the Reader) that states the link. `align.py` also checks the DIRECTION: in the evidence the cause's words must come before the effect's. When the book states the effect first (synthetic example: "the class added a ramp so the cart could reach the platform"), set `"effectFirst": true`. If you are paraphrasing a link the book
does not state, it is not a pair: `align.py` will say the cause matches another pair better. 3 pairs minimum.
**Who says it in our comic**: our speech bubbles are dramatization, never history; the game says so. Use ONE name per person across the chapter, or
list `"alias": {"Charles": "Charlemagne"}`. For real words use `bookQuotes`: `quote` verbatim from the Reader, `attribution` = a Reader sentence that names the speaker (it must mention `who`), and `pg` inside the chapter.
**Think deep**: each has `premises` (facts with pages), a `starter`, a `look` checklist (each point cites a Reader page), and a `talk` prompt.
- `why`: a cause the book gives. `compare`: two things the book describes. `whatif`: premise from the book, answer is the child's reasoning
  (phrase checklist points as "might"/"maybe"). `judge`: opinion backed by two facts; accept either side.
- Pages in `premises` and `look` must fall inside `meta.pages`. The tools check provenance and the UI; they never grade the child's opinion.
**Vocabulary**: every SENTENCE of a definition must be in the book (an added explanatory sentence needs a written `vocab|word|reason` exception, which shows up in review.txt); `matchWords: true` turns the flip cards into a matching game.

## Sign-off: what the machine cannot do
`align.py` writes `work/chNN/review.txt`. Read every marked answer and its evidence there. The checker proves the evidence is in the book and that the marked
option matches it better than the others; it cannot prove the question is a good one.

## What the machine checks, and what it cannot
Checked: every book quote and evidence sentence is in the Reader; years/numbers (two digits or more) in ANY page text exist in the book, and a TRUE statement or
the marked answer cannot contain a number its evidence lacks; the marked answer matches its evidence better than the wrong ones and not by a negation; order years
are increasing; cause comes before effect; ids are unique (including game ids); explanations and "from the book" premises contain no word that appears nowhere in
the book, the question or the options; pages are inside the chapter.
NOT checkable by words alone, so read them in `review.txt` before calling a chapter ready:
- **Who does what to whom.** "Which picture shows the pope crowning Charlemagne?" and its reverse have the same words. Check roles and direction by eye, against the panel's `book` sentence and picture.
- **Whether a question is a good question**, and whether each marked answer is truly right (the checker proves the evidence supports it, not that you chose a sensible one).
- Whether a paraphrased `caption` or bubble adds a fact the book lacks (the review lists unfamiliar capitalized words only).

## Science extras (optional keys; used by the Investigating Waves unit; a page shows a block only if its key exists)
Set `meta.requireRefs: true` to make `pg` (Reader page inside `meta.pages`) and `panel` (the comic panel that teaches it) mandatory on every `mc` item and every trap.
- **Diagrams are SVG, never AI.** Build them with `tools/svglib.py` from `work/chNN/diagrams.py` (exact cosine waves, labels as real SVG text, calm top 30% for bubbles, CSS-only animation that loops seamlessly and stops under reduced motion). Look at every diagram with `node tools/render-svgs.js <chapter-dir> <outdir> [t]`.
  Panels may use `.svg` images exactly like `.webp`. AI scenes are for the real-world phenomenon only (a puddle, a surfer), never for a diagram.
- `traps` [{id, myth, q, o, a, why, evidence, pg, panel}]: "Wait, is that true?" cards. A trap is a misconception the BOOK itself refutes (never one that is only true in physics). `q` states the myth in a child's voice ("Sam says, ...") and asks what the book says;
  graded like a quiz question and counted in the core stars (core max = (mc + tf + traps) x 2). Traps take no `sec` (no checkpoint view). Avoid "No." as the first word of the right option (negation check).
- `tryIt` [{id, sec, title, steps[], look, evidence, pg}]: safe things she can do alone (a bowl of water, a bottle cap). The result she should notice (`look`) must be a verbatim Reader sentence (`evidence`). Appears before its section's checkpoint. Ungraded; notes are saved.
- `lab` {type:"water", sec, title, intro, prompts:{look,move}, tasks[], says[{when,text,evidence,pg}]}: the interactive Wave maker. `says[].when` must be one of height-high, height-low, wl-long, wl-short, tall-short, speed-fast, speed-slow; each text is a Reader sentence.
  Physics guard: "more crests in the same time = faster" is only true at a fixed wavelength, so the wavelength slider is LOCKED in "Watch it move". `study.js` tests the numbers (height, wavelength, crests per 10 s vs speed x time / wavelength), not just that something moved.
- panel `core: true`: the Quick path (about 8 to 16 panels, at least one per section). A button at the top hides every other panel; the choice is remembered.
- `probes` [{id, ch, ask, listenFor, commonWrong, fix, evidence, pg, panel}]: spoken questions for the grown-up page only (the child's page ignores them).
- **The grown-up page**: `python3 tools/build-teacher.py <unit-dir> [--include chNN]` writes `<unit>/teacher.html` from every ready chapter (candidates via --include), then `node tools/teacher-smoke.js <unit-dir>`. `build-index.py` links it from the unit page and the home page automatically.
  Official Unit Assessment items that cannot be scored on her page (rubric items, or items the Reader contradicts) go in `work/chNN/rubrics.json` and become "Official test item" cards there.
- Science chapters set `meta.science: true`: every control must be at least 44px (`qa.js` checks all buttons and sliders), the Big Question and Think buttons get `.tap`, and each SVG panel gets a phone-only "Enlarge this diagram" dialog (pannable 900px view, scroll lock, Escape closes).
- `tools/svg-anim-check.js <chapter-dir>`: freezes every moving-wave diagram at six points of its loop and fails if water stops covering the bottom edge. A sliding group must start at least as far left as it travels (`left = -(n + 2) * lam`).
- `study.js` and `qa.js` accept `PAGE=regress.html` to test a rebuild beside the stored page. Regression for older chapters = rebuild each page with the template as it was before the edit (a copy of `tools/` with the old `template.html`) and with the new one, capture panels, boxes, hero, footer and the study heading at 1280/390 x light/dark with the top bar hidden, and diff with a 12/255 noise tolerance (identical source differs from itself by up to ~5/255 on a few pixels). Hide animated SVGs and the lab, pin `scroll-padding-top`, and wait for `img.decode()`.
- Lab honesty rules enforced by `align.py`: every `lab.says` text is a verbatim Reader sentence (and not empty); a `tryIt.look` may not differ from its evidence by a negation (curly apostrophes count). Whether a paraphrase keeps the meaning stays a human sign-off item in `review.txt`.
- **Wayfinding (all chapters)**: the page says the path once. Header: `My School › Subject › Unit` (three links; the subject link is the home page + `#subject`, which is both the kid home's pane hash and the id `build-index.py` puts on the dev home's first heading for that subject), then the small heading `Chapter N` only, then the title. The sticky line treats panel 1 as current above the first panel, so it never repeats the title. The Contents sheet repeats the path as a second row inside its pinned top. After the credits, `#next` says `Next: Chapter N+1 · Title` (the next READY chapter) or `Back to Subject`. Unit pages: `My School › Subject`. `study.js` `runPath` checks all of it against `unit.json` and the files on disk.
- **Top bar (all chapters)**: one sticky line, `<b>section letter</b> section name | Panel i of N | Stars | Contents`, with a 2px progress rule; tapping it opens `dialog#toc`. Contents = every section (the current one open, others expand), its panels by the first six words of the caption, then its lab / try-its / checkpoint, then the Big Question board, then "On this page" links (lab, study, traps, quiz, vocabulary, games, think deep, credits). Quick path lists only the panels showing ("n key panels", line says "Key panel i of n"); a panel revealed by a link counts while it is visible. A section is ticked once every panel in it has had half of it on screen (`seen` in localStorage); a checkpoint is ticked when its questions are done. `study.js` `runNav` checks the line and the sheet on every chapter: the rows against a list worked out from `data.js`, tap sizes, keyboard and focus return, scroll lock, tracking at the first/middle/last panel, the Big Question board, checkpoint, study and credits, ticks (partial read must not tick; persist; clear), choosing a row (focus, landing), the stars in the line, the Quick path, and 390/320px.