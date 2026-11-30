# Q&A checklist wrap verification

Baseline: `bd8b66d`, branch `codex/overnight-chapters/tpl`.

## Fix and decision

Added one CSS rule: `body.v2 .qa ul.qlook label{overflow-wrap:anywhere}`.
The text is an anonymous flex item, so `break-word` alone does not lower its
minimum width. The targeted inherited rule allows that item to shrink without
changing markup. `body.v2` excludes standard-1 pages. This is a narrow exception
to the general warning against `anywhere`, not a change to other text.

The reported bug is reproducible: likelihood **5/5**, impact **3/5**. No other
code findings were raised by the independent read-only review.

## V1 — Chapter 3 reproduction and verification

Scratch: `skills/lesson-comic/tests/.tpl-ch03/` (local, ignored artifacts).
Created it with `cp -cR "$LESSON_COMIC_ROOT" <scratch>/school`,
then copied `ch03-two-churches` and `work/ch03` from the coordinator's read-only
`school-e8b52337/h1/grade-4/history/medieval-europe` tree into that clone.
The live school and the other lane were never build/test targets.

Commands from the lane root (with `S=skills/lesson-comic/tests/.tpl-ch03`,
`C=$S/school/grade-4/history/medieval-europe/ch03-two-churches`, and
`T=skills/lesson-comic/tools`):

```sh
python3 "$S/baseline-tools/build-page.py" "$C" --name regress.html
TMPDIR="$PWD/$S/tmp" PAGE=regress.html node "$T/study.js" "$C" > "$S/study-before.log" 2>&1
python3 "$T/build-page.py" "$C" --name regress.html
TMPDIR="$PWD/$S/tmp" PAGE=regress.html node "$T/study.js" "$C" > "$S/study-after.log" 2>&1
```

- Baseline: exit **1**, exactly the reported opened-state 200%-zoom sideways overflow.
- Fixed: exit **0**, `STUDY CHECK PASSED` (38 questions, 8 fill blanks,
  4 core + 1 more Q&A, navigation, saved progress and blocked-storage checks).
- At 390px / zoom 2, root width changed **414/390 → 390/390**
  (`scrollWidth/clientWidth`). All 10 opened checklist labels now fit.
  Removing the experimental rule restored 414/390 before the source edit.
- The two reported labels changed from **152/85** and **150/85** to **85/85**.
- Generated old/new HTML differs only by the one CSS line (`generated.diff`).
- Opened Chapter 3 Q&A screenshots are pixel-identical at **1280px**
  (948×2716 crop) and **390px** (358×3790 crop). Compared RGBA images with
  Pillow, including dimensions; no pixel difference. Measurements and PNGs
  are retained in the scratch directory.

## V2 — Existing chapter appearance

See [visual verification](qlook-visual-verification.md) for exact commands and
per-chapter results. All five generated HTML/CSS comparisons contain only the
scoped rule. The comparison passed for **558/558 deterministic captures**,
including opened Q&A, and **542/542 raw snap.js captures** after repeating one
unchanged baseline capture with a small rasterization difference. The original
mismatch is preserved and explained in that report. All 80 checklist-label
geometries match at each width. Stored Charlemagne matches the new page in both
default and selected/revealed states.

## V3 — Full suite

See [suite verification](qlook-suite-verification.md) for commands, isolation
adjustments and the baseline comparison. `tests/run-all.sh` exited **1**:
**160 passed, 1 failed** across all seven suites. The template suite passed,
including exact-rule diffs for all **24** existing chapters.

The sole failure is the stored/regenerated Robin Hood `tg.txt` comparison for
chapters 8–10. Stored files each have an extra 193-line appendix. A fresh run
using unchanged baseline commit `bd8b66d` reproduced the same failure, and its generated text is
byte-identical to the tested version. No fixtures or assertions were relaxed.
This is recorded for coordinator follow-up; the full suite is not green.

## V4 — Documentation and review

Added the scoped-wrap gotcha and updated the existing allowed-template-diff
fixture and its description. Independent read-only review found no actionable
code issues and agreed the baseline text mismatch is outside this CSS repair.
`git diff --check` and `bash -n tests/test_template.sh` passed.

The coordinator still owns the full Chapter 3 readiness workflow and the
unrelated stored-text reconciliation. This lane does not waive either gate,
mark the chapter ready, or publish. No open decision remains about the CSS fix.
