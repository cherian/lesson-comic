# Q&A checklist wrapping: suite verification

Verification task 3, 2026-10-31. Baseline commit: `bd8b66db59ebd1bf0fba8a51095edb7925ed7e7d`.
All seven suites ran on fresh scratch clones. Result: **160 passed, 1 failed; `run-all.sh` exited 1**.
The one failure also occurs with unchanged baseline tools and is unrelated to the CSS change.

| Suite | Passed | Failed |
| --- | ---: | ---: |
| images | 21 | 0 |
| review | 16 | 0 |
| text | 12 | 1 |
| align | 4 | 0 |
| ready | 7 | 0 |
| template | 4 | 0 |
| learn | 96 | 0 |

The template suite verified that all **24 existing chapters** change only by the approved CSS fragment.
The bubble-less panel still passes `qa.js` and `study.js`, and shows neither bubbles nor an empty script at 390px.

The tracked test fixture now describes the old label rule followed by the new
`body.v2 .qa ul.qlook label{overflow-wrap:anywhere}` rule. The suite's comment and result message say
"approved template fragment"; its assertions and bubble-less checks are unchanged.

The scratch directory is `tests/.scratch-tpl-suite/` relative to this skill. Preparation used
`cp -cR "$LESSON_COMIC_ROOT" <scratch>/school`, then `git archive bd8b66d skills/lesson-comic`
to create the baseline skill. A separate scratch harness copy received the current template and the two updated test files.
The live school tree was only read. A scratch `.gitignore` containing `*` keeps the artifacts untracked.

Two scratch-only harness substitutions kept fixed temporary files inside the lane:

- `test_align.sh`: `/tmp/` → `<scratch>/tmp/align-fixed-paths/` in six places.
- `test_ready.sh`: `/tmp/` → `<scratch>/tmp/ready-fixed-paths/` in eight places.

Reversing each substitution reproduces its baseline script byte-for-byte. No assertion was changed,
and the tracked align/ready scripts remain unchanged. `GIT_CEILING_DIRECTORIES` prevents the lane's ancestor
worktree from invalidating the learning suite's synthetic proposal folders; its nested-repository privacy check still passed.

Commands, run from the lane root:

```sh
suite_scratch="$PWD/skills/lesson-comic/tests/.scratch-tpl-suite"
TMPDIR="$suite_scratch/tmp" GIT_CEILING_DIRECTORIES="$suite_scratch" \
  bash "$suite_scratch/harness-skill/tests/run-all.sh" \
  "$suite_scratch/school" "$suite_scratch/run" "$suite_scratch/baseline-skill"
# Exit 1: 160 passed, 1 failed across all seven suites.

cp -cR "$suite_scratch/school" "$suite_scratch/text-baseline-school"
TMPDIR="$suite_scratch/tmp" GIT_CEILING_DIRECTORIES="$suite_scratch" \
  bash "$suite_scratch/baseline-skill/tests/test_text.sh" \
  "$suite_scratch/text-baseline-school" "$suite_scratch/text-baseline-work"
# Exit 1: the same 12 passed, 1 failed.
```

The deferred failure is `read-text + tg-text byte-identical (both units)` (likelihood **5/5**, impact **3/5**).
Stored Robin Hood `work/ch08/tg.txt`, `ch09/tg.txt`, and `ch10/tg.txt` each append Vocabulary List 2 and its
official answer-key section. The unchanged `tg_profiles/robinhood.py` extracts chapter study questions and Vocabulary List 1 only.
Regeneration therefore removes the identical 193-line, 4,239-byte appendix from each file:

| Chapter | Stored lines | Regenerated lines |
| --- | ---: | ---: |
| ch08 | 426 | 233 |
| ch09 | 429 | 236 |
| ch10 | 416 | 223 |

The baseline suite reproduces the same PASS/FAIL/diff records. Each regenerated file from baseline tools
is byte-identical to the file produced by the tested tools. This mismatch is outside the CSS task;
no stored fixture, extractor, or assertion was changed to hide it. A fully green suite run remains unavailable until that separate mismatch is resolved.

Evidence retained under the scratch directory: `run-all.log`, `run/<suite>/log`, `suite-summary.json`,
`harness-path-substitutions.json`, `text-baseline.log`, and `text-baseline-comparison.json` (including file hashes).
