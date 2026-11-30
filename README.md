# lesson-comic

A Claude Code skill for turning one chapter of a curriculum book into an illustrated HTML lesson, with speech bubbles, quizzes, vocabulary, and source checks. Content stays tied to the book's wording and answer keys. Maps and diagrams use SVG; accepted AI illustrations use WebP.

## Requirements

- Claude Code, plus the Codex CLI for content reviews and the learning pass.
- Image generation access: Gemini CLI with the `nanobanana` extension and `GEMINI_API_KEY`, or the Codex image-generation provider selected in `unit.json`.
- Python 3 with Pillow.
- Node.js, npm, Playwright **1.58.2**, and Playwright Chromium.
- `cwebp` (WebP tools), `pdftotext` (Poppler), and `timeout` (GNU coreutils).
- Git, Bash, `zip`, `unzip`, and `cpio` for the extraction and regression-test tools.

On macOS, the native dependencies can be installed with `brew install webp poppler coreutils`. Ensure `timeout` is on `PATH`; Homebrew may require its coreutils `gnubin` directory. Install Pillow with `python3 -m pip install Pillow` in your Python environment.

## Install

```sh
git clone https://github.com/cherian/lesson-comic ~/.claude/skills/lesson-comic
cd ~/.claude/skills/lesson-comic/tools
npm ci
npm install --no-save playwright@1.58.2
npx playwright install chromium
```

For the Gemini provider, install its image extension and configure your API access:

```sh
gemini extensions install https://github.com/gemini-cli-extensions/nanobanana
export GEMINI_API_KEY="your-key"
~/.claude/skills/lesson-comic/tools/check-prereqs.sh --provider gemini
```

For the Codex image provider, run `check-prereqs.sh --provider codex` instead. The checker also verifies the review CLI, PDF tools, WebP encoder, Python packages, Node packages, and that Chromium launches.

## Content checkout

Set `LESSON_COMIC_ROOT` to your content repository, or invoke the tools from a git checkout whose top level contains `grade-*/`:

```sh
export LESSON_COMIC_ROOT="$HOME/projects/picture-scholars"
```

An explicit root argument overrides the environment. Without either, `tools/school-root.sh` resolves the current git toplevel. A unit has this layout:

```text
grade-N/<subject>/<unit>/
  unit.json                   source, license, chapter list, style, page ranges
  source/                     original curriculum archives (kept local)
  work/chNN/                  source text, keys, evidence, review records, scenes
    candidates/               candidate PNGs
    masters/                  accepted PNG masters (kept local; back these up)
  chNN-title/
    data.js                   window.LESSON = <strict JSON>;
    index.html                generated lesson page
    NN-panel.webp             accepted illustrations
    NN-map.svg                maps and diagrams
  index.html                  generated unit index
  teacher.html                generated grown-up quiz page, when applicable
```

In Claude Code, ask `/lesson-comic chapter 1` from the content checkout. For a new source archive, ask to set up a new unit. [SKILL.md](SKILL.md) routes the request; [the runbook](references/runbook.md) gives the full sources → authoring → review → images → ready pipeline.

Each unit's `license.noticeHtml` and optional `license.extraHtml` provide the complete credit, license statement, and exclusions used by the page generators. Record your source's actual terms; the skill's MIT license does not license a source book or its Teacher Guide.

Publishing is configured by the content repository's `publish/push.sh`. An explicit publish request first pulls `origin main` with `--ff-only`, then runs that script. A content checkout without the script can still build lessons locally.

## Maintenance checks

Before migrating existing art, record the current check results:

```sh
python3 tools/make-baseline.py "$LESSON_COMIC_ROOT"
```

This writes the content CI's version-1 `ci-baseline.json`: five check booleans per chapter, plus teacher smoke/regeneration outcomes and hashes for grandfathered teacher pages. It preserves committed teacher pages. Add `--details PATH` to save timestamps, exit codes, and sanitized checker output in a separate JSON file.

Migrate one unit with:

```sh
python3 tools/migrate-webp.py "$LESSON_COMIC_ROOT/grade-N/subject/unit" --root "$LESSON_COMIC_ROOT"
```

The migration keeps PNG masters locally, preserves each chapter's review state, patches chapter files, regenerates indexes, and runs `qa.js` and `study.js`. Back up the local masters separately.

Run the strict JSON, HTML-fragment, and SVG checks used by CI with:

```sh
python3 tools/validate-content.py "$LESSON_COMIC_ROOT"
```

## Contribute

Submit skill code, prompts, documentation, and synthetic regression fixtures as a pull request here. Do not add private paths, credentials, child information, copied Teacher Guide material, source archives, or generated image masters. Chapter contributions belong in [cherian/picture-scholars](https://github.com/cherian/picture-scholars), following that repository's contribution and source-rights requirements.

Run the full suite from this standalone skill checkout against a scratch content copy:

```sh
git clone --shared --branch main "$LESSON_COMIC_ROOT" /tmp/lesson-comic-test-school
LESSON_COMIC_ROOT=/tmp/lesson-comic-test-school \
  bash tests/run-all.sh /tmp/lesson-comic-test-school /tmp/lesson-comic-test-results
```

The suite makes its own copy for each test that mutates content. Book-specific checks print `SKIP` when their required units, chapters, or local authoring inputs are absent; independent checks still run. Original source ZIPs are ignored by the content repo; tests also print `SKIP` for the checks that need them when absent. Provide the required authoring inputs alongside those archives in the scratch checkout to exercise extraction and guide-download checks. Python tests use synthetic inputs and also run independently with `python3 tests/test_portability.py`.

Picture Scholars pins this skill in `.lesson-comic-rev`. Contributors use `git -C ~/.claude/skills/lesson-comic checkout "$(cat .lesson-comic-rev)"` from the content repository. Maintainers test, commit, and push skill changes, then submit a maintainer-reviewed content PR updating that pin. Pull the skill updates on other build machines before using the new pin.

## License

The skill's code and prompts are MIT, with the source-content exceptions in [LICENSE](LICENSE) and [NOTICE](NOTICE). The worked example includes Core Knowledge Reader material under CC BY-NC-SA 4.0; publisher-owned Teacher Guide data is excluded from the MIT grant.
