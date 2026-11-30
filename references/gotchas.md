# Gotchas (each learned the hard way on Chapter 5)

## Images (Nano Banana / Gemini)
- Gemini sometimes writes extra, unrequested images into its working directory, and sometimes outside `nanobanana-output/`. `gen3.sh` runs each call in an
  EMPTY temp dir and requires exactly ONE png. Never grab "the newest png".
- It ignores "no text" now and then (a caption box appeared in a church scene). Add "ABSOLUTELY NO TEXT anywhere: no captions, labels, title boxes" and recheck.
- It adds comic-panel borders and inset frames unless told "one single continuous illustration, no borders". A split scene needs "thin ink divider".
- Roles swap silently (the king crowned the pope). In coronation, blessing, hand-over scenes state who STANDS, who KNEELS, who HOLDS the object.
- Period errors to ban explicitly per era: pointed bishop/pope mitres, Gothic pointed arches/spires, towered or battlemented castles, plate armor,
  half-timbered houses. A monastery drawn "small and humble" came out as a castle until "NOT a castle, no battlements" was added.
- Keep action in the lower two-thirds; the top third must be calm so speech bubbles never cover faces. Split scenes still need the open top strip.
- AI maps have wrong coastlines and garbled labels. Do not use them (even as a base); build SVG maps from `world-atlas`.
- Take a medallion/portrait from an AI image by cropping to a circle; never keep its text.
- Regenerating an image archives the earlier candidate to `work/chNN/rejected/` (with a timestamp); logs are kept per run.
- Cost: about $0.13/image on gemini-3-pro-image-preview; a 21-panel chapter is $3 to $5 with redos.

## Source text (pdftotext)
- Use `-raw` (reading order). Layout mode interleaves columns and captions. Even in raw mode, spaces collapse in places ("TheBigQuestion",
  "WhatTeachers"): match with `\s*` or compare after stripping non-alphanumerics (`align.py` does).
- A sentence in the Reader can be split by a figure caption, a printed page number, a Vocabulary sidebar or a pronunciation key. That is why
  `align.py` has an exceptions file; each exception must be read by eye in `sr.txt`.
- Page ranges: [own heading page, next chapter's heading page]; text is trimmed at the headings. The old whole-guide extract leaked Chapter 6 into Chapter 5.
- Some chapters have no activity page, no timeline card, or several cards. Build only the study boxes that exist.
- Teacher Guide model answers can contradict the Reader (Ch 5 "Roman or Frank?"). Follow the Reader; note the conflict in the README.
- Official answer keys are on the TG "Answer Key" page (Unit Assessment + each activity page). `extract.py` prints them; copy to `keys.json`.

## Facts the pictures must match
- The picture must agree with the book, not just look plausible: Ch 5's first coronation picture showed Charlemagne KNEELING while the Reader says he knelt in prayer and
  then **stood up** before the pope crowned him. Compare every picture with the Reader sentence for its panel, including posture, who holds what, and numbers of people.

## Page and tests
- `package.json` in tools/ must NOT say `"type": "module"` (the `.js` checks are CommonJS; only `maps.mjs` is ESM).
- Playwright lives under a different node install than `npm root -g` on this Mac (`/usr/local/lib/node_modules`); `pw.js` tries all roots.
- `qa.js` counts images as panels + Big Question thumbnails; a chapter without a Big Question has no board.
- Below 720 px bubbles are hidden and a printed script appears instead; the CSS breakpoint and `qa.js` agree on 720.
- Playwright element screenshots of sections can show the sticky nav on top of content; hide it (`nav.here{display:none}`) when capturing. For before/after pixel diffs hide it in BOTH builds: a nav of a different height shifts every box by a fraction of a pixel and every crop then differs.
- `build-page.py` refuses to build if an image is missing or a map is used without `maps.pins.json`.

## Other
- The unit zip stays in `source/`. Do not leave curriculum PDFs or the zip in Downloads.

## Teaching content (standard 2)
- **Page order is not time order.** Ch 5's coronation (800) is on p. 38; the 790s are on p. 40. Order games use years or explicit `after` evidence.
- **Comic dialogue is not a quotation.** Speech bubbles are our dramatization; the game says so. Only the Reader's printed quotations are "real words".
- **One name per person** (or an alias), or a "who says it" question can have two right answers (Charles / Charlemagne).
- **Do not ask a picture question about drawn details.** The alt text is the screen-reader label; the visible option is just a letter so the child must look.
- **Paraphrased causes are not causes.** If the Reader does not state the link in a passage, it is not a cause-and-effect pair.
- **Keep the sticky header small on phones** (stars + badge only); buttons like Start over live in the study section.
- **Tests:** a locked option is disabled, so a test must call the handler to check double submits; clear localStorage between passes (`fresh()` does) or earlier answers leak into later ones; a new feature must be opt-in or it silently changes old chapters (word match once appeared in Chapter 5 and renumbered its boxes; the pixel regression caught it).
- **Explanations are content.** The `why` shown after an answer is what the child remembers, so it is checked for invented words, and printed in review.txt with the evidence.
- **A test pass is not a content pass.** Every Fact-or-Fib extra and practice question's "right answer" in data.js is only as good as the human sign-off; study.js uses data.js as its oracle for practice items.
- **Abandoned questions count.** "Try the ones I missed" includes questions answered wrong and left, and a reload must reopen the round and half-finished games.

## Science (Investigating Waves)
- **Framed images**: telling Gemini "keep the top third calm" produced an inset panel with a blank band and a border. The unit style bans it ("a frame, border, inset box or blank band"), and scene text says "the upper part of the same continuous picture", never "the top third is...".
- **Global character notes leak**: `character.txt` made red boots appear in an ocean close-up. Delete it for units without a constant on-screen character.
- **SVG attributes and fonts**: a font stack with double quotes inside `style="..."` breaks the XML (the SVG then shows a parse error instead of a diagram). `svglib.FONT` is for `<style>` blocks; use `FONT.replace('"', "'")` in attributes. Validate every SVG with an XML parser.
- **Contact sheets of SVGs**: render at 1600x900 with deviceScaleFactor 0.5 (`render-svgs.js`); an 800x450 viewport crops the diagram.
- **Counting crests**: a count of whole crests is within one of speed x time / wavelength, so a test that demands "double the speed gives exactly double the count" fails on a valid run. Test against the formula.
- **Regression builds**: `build-page.py` rewrites `index.html`. Never run it on a finished chapter just to look; use `--name`. (This once overwrote the stored Chapter 5 page; it was restored from a copy taken first.)
- **Distractors that echo the evidence**: a wrong option made only of words from the evidence ("A wave with no crest at all") scores as high as the right answer in `align.py`. Use options with words the evidence lacks.
- **Edit a published game and old saved progress breaks.** Match and order games save progress by position, so replacing or reordering pairs after a child has played makes saved progress point at different pairs. Change a published chapter's games only if nobody has saved progress, or bump the storage key.
- **A hidden control that still shows**: `[hidden]` loses to any later `display:block/flex` rule. A test that only clicks and measures never notices; assert visibility (`getClientRects().length`).
- **An animation that changes is not an animation that works**: sample several moments of the loop and check what is on screen (see `svg-anim-check.js`).
- **Whole-crest counts**: a crest crossing inside the frame that straddles the end of the ten seconds must not count; split the frame at the cutoff.
- **The top bar is a "you are here" line + Contents sheet (`nav.here`, `#here`, `dialog#toc`), not a strip of numbered circles.** Stars and badge (`#starcount`, `#badge`) live inside the line; Replay/Start over stay in `#ptools`. The one new stored key is `seen` (panel numbers read); `resetAll()` clears it, and pages without Start over get "Clear reading marks" in the sheet.
- **Testing a sticky button**: `page.click()` scrolls it to the middle of the screen first, so any test of "where am I" after opening Contents reads the wrong place. Click with `page.mouse.click(x, y)` taken from its bounding box.
- **`close` events arrive a moment after `close()`**: a handler that clears or unlocks must check `dialog.open` first (the sheet may already be reopened), and a test that reads `body.style.overflow` right after Escape must wait for it (`waitForFunction`), not read it once.
- **Pixel-diffing animated SVGs and lazy images**: hide animated `<img src$=.svg>` (also the Big Question board thumbnails) and the lab, pin `scroll-padding-top`, and wait for `img.decode()` before capturing, or the regression flakes.
- **Class names**: the page already uses short global classes (`.tl` is the timeline card). New classes in the Contents sheet are prefixed (`tsl`, `tsec`) or scoped under `.toc`/`.hline`.
- **Rebuilding an accepted standard-1 page picks up every template change made since it was built.** Chapter 5's stored page predated the v2 template; fixes made later for science (dark-mode `button.on` colour, reduced-motion card flip) were scoped to `body.v2` so Chapter 5 kept its accepted look. Diff the generated CSS and compare the SELECTED state (not only the default state) of controls before rebuilding an old page, and compare against the stored page, not against a rebuild made with the previous template.
- **Reading marks use coverage, not a snapshot**: a panel is read once five of its ten slices have been on screen (so a tall phone-width panel can still be read, and a sliver cannot), nothing is marked while the Contents sheet is open, and after Clear/Start over nothing is marked until the next scroll.
- **Smooth scrolling and lazy images fool page-end tests**: `scrollTo(0, scrollHeight)` glides (`scroll-behavior:smooth`) and lazy images keep growing the page, so a script that clicks "at the bottom" clicks mid-glide. Force `scroll-behavior:auto` and load images eagerly first.
- **Things pinned in the Contents sheet go inside `.top`**: opening the sheet scrolls it so the current row is centred, so anything placed after `.top` (like the path) scrolls out of sight.
- **Large text (200% zoom) without changing normal widths**: `study.js` judges the whole page at 390px with CSS `zoom:2` (a 195px layout), as it loads and again with every Show button pressed, every question answered once, everything unhidden and every vocabulary card flipped: nothing sideways or past either edge, no card text cut off or spilling out of its card, and no words in a column narrower than 2em. Fixes that stay invisible at normal widths: `minmax(min(Npx,100%),1fr)` for grids; `overflow-wrap:break-word`, NOT `anywhere` (anywhere changes min-content sizing, so text wraps differently at normal widths); a container query (`container-type:inline-size` on the box + `@container (max-width:240px)`) when a layout must change shape (timeline text under the year, smaller paddings in Think deep), because `flex-wrap` alone already changes ordinary phone widths. Vocabulary cards are a one-cell grid (both faces in `grid-area:1/1`, face column `minmax(0,1fr)`, children `max-width:100%`), so a card grows to its taller face instead of clipping.
- **Regression captures**: a CSS edit to a capture script's hide rule that drops the `{...}` block makes the whole rule invalid and silently un-hides everything it listed (animated diagrams then show up as diffs). Animated parts (the lab drawing) are captured in a separate page with `page.clock.install()`; installing the clock on the main capture page breaks CSS-transition timing (cards caught mid-flip).
- **Q&A checklist labels at 200% zoom**: their text is an anonymous flex item beside a fixed-width checkbox, so `overflow-wrap:break-word` alone cannot shrink its minimum width. Use `body.v2 .qa ul.qlook label{overflow-wrap:anywhere}` only here to wrap long words such as “Constantinople”; keep it scoped to standard 2 and compare opened checklists at ordinary widths before accepting a change. Do not broaden `anywhere` to other text: it changes min-content sizing.


## Pipeline v3 lessons (Robin Hood, 2026-10-25)
- **A Teacher's Guide can exist without being listed.** Core Knowledge's "Core Classics Teacher Guides" page lists 14 titles; Robin Hood's
  guide (Judy Gardner) was at `.../uploads/2017/01/Core-Classics-Robin-Hood-Teacher-Guide.pdf`. find-sources.py tries the pattern; a
  Reader's cover saying "free teacher guides available" is not a guide (validation needs "Teacher's Guide" + title on page 1).
- **Gemini prepaid credits run out without warning** (HTTP 402 `RESOURCE_EXHAUSTED`). gen3.sh exits 5 and genall.sh stops every stream.
  Codex image generation (`imageProvider: codex` with 2 accepted panels in `style.refs`) gave ~10% rejects vs ~30% for Gemini, with far
  fewer frames and text, and matched the established style.
- **`codex exec` waits on stdin** when one is attached: always `< /dev/null` (gen3.sh and codex-review.py do). A whole-unit review in one
  run times out at 10 minutes: review one chapter per run, in parallel. Telling Codex "do not run tools" stops it reading the files: say
  "reading with cat/sed is allowed; do not run checkers".
- **Character drift**: hair colour, an eye patch drawn as a blindfold, a plank bridge instead of a log. Describe recurring people and places
  once in work/characters.json and use `{KEY}` in scenes.
- **Track pictures in images.json, not by file times**: old rejected candidates left in candidates/ made mtime-based waiters fire early.
- **Content review before pictures**: about 45 findings came back after all 190 pictures were made; 2 pictures had to be redone because
  their prompts followed text that was later fixed.
- **Extra people and buildings (Codex image model + reference pictures)**: a unit-level ban in `style.bans` on people or buildings
  the scene does not describe may not be enough: reference pictures that show a group pull extra onlookers into scenes with few
  people, and a town or castle can appear behind open-country scenes. End EVERY scene with a restated clause in build_data.py's shared
  suffix, e.g. "ONLY the people this scene names appear: no extra onlookers. No town, castle, houses or bridge anywhere unless this
  scene names them." Put it in the suffix from the start, not after the first round of redos.
