# Runbook: one chapter, start to finish

## Pipeline v3 (all new work; the numbered sections below are the detail for each step)
`T=~/.claude/skills/lesson-comic/tools`, `R=$("$T/school-root.sh")`, `UNIT=<unit dir>`, `CH=$UNIT/<chNN-slug>`
1. **New unit**: `$T/new-unit.sh $R <grade> <subject> <slug> <zip>`, fill unit.json (title, series, `readText`, `style` with
   `imageProvider: codex` + `refs` once 2 pictures are accepted, `qaEvidence: required`, `alignCommonWords: true`), then
   **`python3 $T/find-sources.py $UNIT`**. State `found` = the guide is installed; write its `tg_profiles/<book>.py` (copy the closest),
   set `teacherGuide.profile`/`citation`. `not-found-after-search` = ask the user to confirm before building without a guide; `search-failed` = rerun.
2. **Text**: `extract.py $UNIT --index --write` (or set page ranges by hand), `extract.py $UNIT N`, `read-text.py $UNIT`, `tg-text.py $UNIT`.
   Write `work/characters.json` (one description per recurring person/place; scenes use `{KEY}` tokens) and `work/AUTHORING-BRIEF.md`
   from `references/authoring-brief.template.md`.
3. **Author** `work/chNN/build_data.py` → data.js + scenes.tsv + qa-evidence.json. Name final AI panels `NN-slug.webp` in data.js before review; scene IDs stay `NN-slug`. Loop until both pass:
   `align.py $CH` and `qa-check.py $UNIT N`.
4. **Content review (before any picture)**: `codex-review.py run $UNIT --chapters N[,M...]` (parallel). Fix every high/medium finding (or
   `resolve <ch> F3 rejected --reason ...` when it is wrong), rebuild, rerun align/qa-check, and **review again** until
   `codex-review.py check $CH` says REVIEW OK.
5. **Pictures**: `genall.sh $CH --streams 3` (preflight; exit 5 = quota/billing: fix the provider, rerun). Review loop:
   `images.py wait $CH --count 6`, `images.py borders $CH`, `images.py sheet $CH` (look at every picture against its book sentence),
   then `accept` / `deframe` (white margin or frame line) / `redo <slug> --fix "..."` and `genall.sh $CH` again for the redos.
   Accepted PNG candidates become chapter WebP files; the PNG masters are kept in `work/chNN/masters/`. A redo fix is saved in work/chNN/picfix.json; a fix for a recurring person goes into characters.json instead.
6. **Layout**: `build-page.py $CH`, composites (`comp.js $CH $W/composites 1280 light`), adjust bubbles (bubble moves do not invalidate the review).
7. **Ready**: `ready.py $CH --root $R` (the only way to set ready). Then `build-readme.py $UNIT` (authored text in work/readme-sources.md),
   `codex-review.py run $UNIT --unit` + `check --unit`. Open the chapter page. Push only when asked.

## Legacy detail (steps used inside the pipeline above)

`T=~/.claude/skills/lesson-comic/tools`  `UNIT=<unit dir>`  `N=<chapter number>`  `CH=$UNIT/<slug from unit.json>`  `W=$UNIT/work/chNN`

## 0. Make the folders for a chapter that has none yet
`mkdir -p $CH $W/{assets,candidates,rejected,logs}`. The slug is in `unit.json` (`chNN-title-words`). Page ranges for every chapter were filled by
`extract.py $UNIT --index --write`; if one is null or wrong, fix it by hand (pdf page of the chapter heading, to the next chapter's heading page).

## 1. Extract
`python3 $T/extract.py $UNIT $N` writes `$W/sr.txt` (Reader), `$W/tg.txt` (Teacher Guide), `$W/report.txt`, `$W/assessment.txt` and prints the report:
Big Question, objectives, core vocabulary, activity pages **with the full official answer keys**, timeline cards, and EVERY unit-assessment question with its official answer
(the report highlights questions whose words match the chapter title, but only you can say which questions test this chapter: read `assessment.txt` against the Big Question and objectives).
The PDF sometimes loses spaces ("TheBigQuestion", "bishop,n.ahigh-ranking..."); read the Reader text itself for exact wording.
Check the first line: "heading check: OK". **Any of these can be absent or repeated** (e.g. Chapter 8 has no activity page or timeline card; Chapter 3 has two cards):
only build the study boxes that exist. Read `sr.txt` completely before writing anything.
Write `$W/keys.json` from the report (the independent answer key that `study.js` and `align.py` test against). Standard 2 keys by item id:
```json
{ "source": "where each key came from", "answers": {"tf-ap5.1-1": true, "mc-unit-q6": 2, "mc-unit-q1": [0, 2]}, "vocab": ["word",...], "bqPoints": 8, "timelineYears": ["800"] }
```
(The older positional form `"tf": [true,...], "mc": {"0": 2}` still works; Chapter 5 uses it.)
Omit `tf` / `mc` / `timelineYears` when the chapter has none. `mc` maps the quiz index (0-based) to the official option index, or to a LIST of indexes for "choose all that apply" (e.g. the Unit Assessment's Q1 is `a, c` -> `[0, 2]`).

## 2. Plan on paper first (no pictures yet)
- Panels follow the Reader's section order. **Aim for 30 or more** (more is fine; fewer only with a written reason in `meta.countExceptions.pictures`). One idea per panel, one panel per testable fact,
  plus a section opener per Reader section, zoom-ins on details the book names, and splits of dense pages. **Present the plan (panels per section, total) before generating any image.**
- Plan the study layer in the same pass, following `references/standard-v2.md`: checkpoints, Boss quiz (15+), Fact or Fib, games, 4 deep questions, badge. Set `meta.standard: 2`.
- Write ALL of `$CH/data.js` before generating art: captions, bubbles, "what the book says", study items. Trace each fact to a Reader page (`pg`).
- Write `$W/scenes.tsv` (`NN-slug<TAB>scene description`), `$W/character.txt` (recurring character look, if any), `$W/maps.json` if the chapter needs maps.
- Scene prompts: put the action in the lower two-thirds; name who stands, kneels, speaks; say what is NOT there (see gotchas).

### data.js (write as `window.LESSON = { ... };` with strict JSON inside)
```
meta      {pages:"34 to 41", creditExtra:", except ..."}              sections {a:"Section title",...}
panels[]  {n, sec, pg, img, alt, bubbles[], caption, book, vocab:[keys], test, map}
            bubble {who, kind:"speech"|"thought", text, x, y, w (percent of the picture), sx (speaker's x%, aims the tail) | notail:true}
            book = sentences copied VERBATIM from the Reader; caption/bubbles are your own words using only the book's facts
bq        {question, placeholder, boardTitle, reasons:[[title, text, panelNumber],...], summary}      (omit if the chapter has no Big Question)
vocab     {key:{w:"word", d:"definition from the book"}}   cards:[keys]
tf        {title, intro, items:[[statement, true|false, explanation with page],...]}                 (the activity page; omit if none)
mc        {mode:"boss", title?, intro, items:[{id, q, o:[option | {panel:n}], a:index | [indexes], why, src:"Unit test"|"Practice", evidence, sec?}]}
            "Unit test" only with an official key in keys.json (study.js tests it against the key). Every "Practice" item needs `evidence`: one sentence
            copied VERBATIM from the Reader that proves the answer; align.py checks the sentence exists and that the marked option matches it better than the wrong ones.
            `a` as a list makes it a choose-all-that-apply question (the page adds a "Check my answers" button).
timeline  [{year, text}]   think {intro, prompt, clues[], note, challenge, hint}
v2 keys (see references/standard-v2.md; all optional; the page shows a block only if its key exists):
          tf: {mode:"fib"} with items [stmt, bool, why, {id, sec?, evidence?}]   matchWords: true
          order {title, prompt, steps:[{id, text, year, yearText, evidence | after}]}   cause [{id, cause, effect, evidence, effectFirst?}]
          comicSays {panels:[n | [n, bubbleIndex]], alias:{}}   bookQuotes [{id, quote, who, attribution, options[], pg}]
          deep [{id, level:why|compare|whatif|judge, q, premises:[{text,pg}], starter, look:[{point,pg}], talk}]   badge {name}
          meta {standard:2, countExceptions:{pictures|mc|deep|checkpoints: "reason"}}
```
Bubble rules: 1 to 3 per panel, about 15 words or fewer, in the open top third, never over a face. Every section except `panels` is optional.

## 3. Maps and diagrams (never AI)
Edit `$W/maps.json` (see the Ch 5 file as the model): bbox, projection, shaded outline taken from the **book's wording** (not memory), labels, pins by lon/lat.
`node $T/maps.mjs $CH` writes the SVGs and `$W/maps.pins.json`. Medallion art goes in `$W/assets/NAME.b64`. For science, build diagrams as SVG
by hand; check every label, number and unit against the book.

## 4. Pilot, then generate
`$T/run1.sh $CH NN-slug` -> `$W/candidates/NN-slug.png`. Do ONE panel first, promote it, then `python3 $T/build-page.py $CH --allow-missing` (the flag is ONLY for this pilot; the other pictures do not exist yet) and look at it at 1280, 740 and 390.
A picture that exists but is regenerated is archived automatically: an earlier candidate goes to `work/chNN/rejected/`, never overwritten.
Adjust the style or bubble layout before spending on the rest. Then generate the others (sequentially; ~35 s each). **Look at every image**
(contact sheets help: `python3 -c` with PIL, 2x2). Reject for: any text/letters, anachronisms, wrong roles (who crowns whom), wrong people count,
faces in the top third, gore. Regenerate with a sharper prompt (roles, bans) — keep the rejected file (promote.sh moves it to rejected/ automatically).
`$T/promote.sh $CH NN-slug` only for accepted images.

## 5. Build, place bubbles, verify
`python3 $T/build-page.py $CH`, then adjust `x,y,w,sx` per panel while viewing the composites:
`mkdir -p $W/composites; node $T/comp.js $CH $W/composites 1280 light` (and again with 740) -> `$W/composites/sheet-1280-N.png`. Then ALL must exit 0:
```
python3 $T/align.py $CH      # book quotes, evidence, negations, game logic, deep-question pages, the standard's counts; writes work/chNN/review.txt
node $T/qa.js $CH            # layout at 1280/740/660/390, light+dark, strays, overlaps, errors
node $T/study.js $CH         # true/false + quiz clicked through against the OFFICIAL key
```
READ `work/chNN/review.txt` and confirm every marked answer against its evidence BEFORE calling a chapter ready (the machine cannot know a question is good).
`align.py` mismatches: open `sr.txt`, check the sentence by eye. Only a sentence that is split by a caption, page number or sidebar goes in
`align-exceptions.txt` (with the reason). A real mismatch means fix `data.js`. Then READ `work/chNN/review.txt` (captions, dialogue, explanations are not machine-checked).

## 6. Ready and publish
Run `python3 $T/ready.py $CH --root "$R"`; it verifies the chapter, sets `"status": "ready"` and the WebP `cover`, updates the previous chapter's Next link, and regenerates the indexes. Do not set ready by hand. Then run `build-readme.py $UNIT`, open `$CH/index.html`, and print the path.
When publishing was requested, first run `git -C "$R" pull --ff-only origin main`, then `"$R/publish/push.sh"` if configured. Stop if the pull or publish script fails; report the result.

## New unit (new zip, any grade or subject)
`$T/new-unit.sh "$R" <grade> <subject> <unit-slug> <zip>` moves the zip into `source/` and writes `unit.json` from a template.
Fill it: titles, PDF paths inside the zip (`unzip -l`), the license wording from the publisher's terms file, `style` (science: no `era`; set `look` and `bans`; bans apply with or without an era).
If the book names its sections something other than "Chapter" set `sectionWord`; if the Reader and Teacher Guide print the heading word differently set `headingWords` (`{"reader":"Lesson","teacher":"LESSON"}`); for the last chapter's end set `endMarkers` or the end page by hand (the last page that is still the chapter).
Create a `chapters` list, run `python3 $T/extract.py $UNIT --index --write`, then `python3 $T/build-index.py`. Check one chapter's `report.txt` before trusting
the heading detection for this publisher; if the book's headings differ (not "Word N" alone or "Word N: Title"), set page ranges by hand and check the first and last lines of `sr.txt`/`tg.txt`.
Public web site: before the first `push` of a new unit, add a `<section class="shelfbook" id="<unit-slug>">` for it to `$R/landing/library.html` (copy an existing section; cover plate, title, `<span data-count="<unit-slug>">` count). Without it `publish/build-web.py` refuses to build ("library template missing book sections") and the web step of `push` fails. The home page shelf in `landing/index.html` is hand-placed; add the book there too or tell the user it is only on /chapters/.


## Science units (CKSci and similar), differences from history
- **Teacher Guide chapters are LESSONS.** The Reader prints "Chapter" and "1" on separate lines, so heading detection fails. Set `"trim": false` in `unit.json` and give INCLUSIVE pdf page ranges by hand in `readerPages` / `tgPages`
  (Reader pdf page = printed page + offset; Ch1 = lessons 1-3, Ch2 = lessons 4-7 in Waves). Check the first and last lines of `sr.txt`. `extract.py` then reports "none found" for TG-format items; read the TG answer-key and assessment pages by hand.
- **Official keys are rare.** The Unit Assessment is mostly drawing/explanation items with rubrics. Letter-keyed items go in `keys.json`; rubric items in `rubrics.json`. If the Reader contradicts a key (Waves Q1: option d is in the Reader), do NOT score it: put it in `rubrics.json` with a note and say so in the README.
- Diagrams: `tools/svglib.py` + `work/chNN/diagrams.py` (see standard-v2.md). Use `build-page.py --name regress.html` and `snap.js <dir> <outdir> regress.html` for regression builds that must not touch the stored page.
- Do not create `character.txt` unless EVERY prompt should show that character; it is appended to every prompt and will put boots into an ocean scene. Describe recurring people inside the scenes that need them.
