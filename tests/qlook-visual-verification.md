TPL verification 2 completed on 2026-10-31. Baseline commit: `bd8b66db59ebd1bf0fba8a51095edb7925ed7e7d`. All work used the lane branch and a clone under `tests/.tpl-visual-regression-20261031/`; the live school and other lanes were read-only. The scratch root contains `.gitignore` with `*`, so screenshots and school copies remain local evidence.

Every old/new `build-page.py --name regress.html` build passed. For all five chapters, the complete generated HTML and extracted CSS differ only by this one added line:

```css
body.v2 .qa ul.qlook label{overflow-wrap:anywhere}
```

All captures used 1280×900/light and 390×900/dark Chromium contexts. Counts below include both widths.

| Chapter | Unchanged snap.js pairs | Pixel-identical pairs | Deterministic pairs | Pixel-identical pairs |
| --- | ---: | ---: | ---: | ---: |
| Robin Hood ch07 | 120 | 120 | 122 | 122 |
| Robin Hood ch10 | 106 | 106 | 108 | 108 |
| Waves ch06 | 96 | 96 | 96 | 96 |
| Crusoe ch13 | 162 | 162 | 164 | 164 |
| Medieval Europe ch05 | 58 | 58 after baseline repeat | 68 | 68 |
| Total | 542 | 542 after baseline repeat | 558 | 558 |

The initial `snap.js` pass was 541/542 identical. The only mismatch was Charlemagne `p1-1280-light.png`: 130 pixels around rounded speech-bubble borders, maximum RGB channel delta 5, unchanged 948×853 dimensions. Repeating the unchanged baseline reproduced exactly that same 130-pixel difference against its own first capture; the repeat matched the patched capture in all 58 images. This is capture rasterization variation, rather than a template effect. No animated-content differences were observed in the raw captures.

The supplemental deterministic script follows gotchas.md: hide the nav in both pages, pin scroll padding, load and decode images before capture, hide SVG images and the lab drawing while retaining their dimensions, and disable transitions/animations. It also opens Q&A through the actual Check buttons, selects the first checkbox, and captures the whole opened Q&A box. Those six opened-Q&A screenshots are pixel-identical. A separate geometry comparison confirms identical label, checkbox, and text-line rectangles for all 80 checklist labels at each width (22 Robin Hood ch07, 17 Robin Hood ch10, 41 Crusoe ch13), with no page or label overflow.

Charlemagne was also compared against its stored accepted `index.html`, not only a freshly built baseline. All 58 raw captures and all 68 deterministic captures match the patched page exactly. The latter includes Big Question/clue reveals, all selected TF/quiz controls (15 selected buttons), and six flipped vocabulary cards at each width. Selected button text remains white in both light and dark mode, matching the stored page. The older stored page's CSS differs from the generated page by 36 inserted lines and zero deleted lines, consisting of later opt-in reading/science selectors including the new scoped rule; those additions do not alter this standard-1 chapter's captured states.

Commands run (variables below abbreviate the actual absolute lane paths):

```bash
cd /private/tmp/codex-lanes/.claude-472eb05b/tpl
S="$PWD/skills/lesson-comic/tests/.tpl-visual-regression-20261031"
T="$PWD/skills/lesson-comic/tools"
mkdir -p "$S/baseline-tools"
cp -cR "$LESSON_COMIC_ROOT" "$S/school"
cp "$T/build-page.py" "$T/pw.js" "$T/snap.js" "$S/baseline-tools/"
git show bd8b66d:skills/lesson-comic/tools/template.html > "$S/baseline-tools/template.html"
```

The following chapter paths were used as `REL`, with table labels used as `ID`:

```text
robin-hood-ch07  grade-4/reading/robin-hood/ch07-met-friar-tuck
robin-hood-ch10  grade-4/reading/robin-hood/ch10-beggar
waves-ch06      grade-4/science/investigating-waves/ch06-using-signals
crusoe-ch13     grade-4/reading/robinson-crusoe/ch13-deliverance
medieval-ch05   grade-4/history/medieval-europe/ch05-charlemagne
```

Per chapter, commands invoked were:

```bash
python3 "$S/baseline-tools/build-page.py" "$S/school/$REL" --name regress.html
node "$S/baseline-tools/snap.js" "$S/school/$REL" "$S/baseline-snap/$ID" regress.html
# Baseline HTML was saved as baseline-html/$ID.html and beside the page as regress-old.html.
node "$S/deterministic-snap.js" "$S/school/$REL" "$S/baseline-deterministic/$ID" regress-old.html
python3 "$T/build-page.py" "$S/school/$REL" --name regress.html
node "$T/snap.js" "$S/school/$REL" "$S/new-snap/$ID" regress.html
node "$S/deterministic-snap.js" "$S/school/$REL" "$S/new-deterministic/$ID" regress.html
```

Stored-page, repeat, and comparison commands:

```bash
CH="$S/school/grade-4/history/medieval-europe/ch05-charlemagne"
node "$T/snap.js" "$CH" "$S/stored-snap/medieval-ch05" index.html
node "$S/deterministic-snap.js" "$CH" "$S/stored-deterministic/medieval-ch05" index.html
node "$S/baseline-tools/snap.js" "$CH" "$S/baseline-snap-repeat/medieval-ch05" regress-old.html
node "$S/qlook-layout.js"
python3 "$S/compare-pngs.py" "$S/baseline-snap" "$S/new-snap" "$S/snap-comparison.json"
python3 "$S/compare-pngs.py" "$S/baseline-deterministic" "$S/new-deterministic" "$S/deterministic-comparison.json"
python3 "$S/compare-pngs.py" "$S/stored-snap/medieval-ch05" "$S/new-snap/medieval-ch05" "$S/stored-snap-comparison.json"
python3 "$S/compare-pngs.py" "$S/stored-deterministic/medieval-ch05" "$S/new-deterministic/medieval-ch05" "$S/stored-deterministic-comparison.json"
python3 "$S/compare-pngs.py" "$S/baseline-snap-repeat/medieval-ch05" "$S/new-snap/medieval-ch05" "$S/repeated-snap-comparison.json"
python3 "$S/compare-pngs.py" "$S/baseline-snap/medieval-ch05" "$S/baseline-snap-repeat/medieval-ch05" "$S/baseline-self-comparison.json"
cmp "$T/snap.js" "$S/baseline-tools/snap.js"
```

All commands exited 0. Image comparisons use Pillow RGB differences with no tolerance. The raw first-pass and baseline-self JSON reports intentionally retain the explained mismatch. Python assertions also checked `new.count(fix) == 1` and `new.replace(fix, '') == old` for each HTML file and its extracted CSS, plus stored/new selected-state summaries.

Local evidence is in `tests/.tpl-visual-regression-20261031/`: `html-diffs/*.diff`, `baseline-html/`, `new-html/`, screenshot directories named above, `*-comparison.json`, `qlook-layout-comparison.json`, `charlemagne-stored-v-patched.diff`, `charlemagne-stored-v-patched-css.diff`, and the three verification scripts. Per-chapter capture logs are in the screenshot directories as `snap.log`; all are empty (no errors).

No task-2 blockers or unverified comparisons remain. Ch03's zoomed study test and `tests/run-all.sh` belong to the parent and the other verification agent.
