# Authoring brief: <Unit> Chapters <a-b>   (copy to <unit>/work/AUTHORING-BRIEF.md and fill in)

Model chapter: <path>. Read `references/standard-v2.md` and `gotchas.md` ("Teaching content") first.

## Sources (from find-sources.py / sources.json)
- Book: <title, edition, license>; pdf page = printed page + <offset>.
- Teacher's Guide: <found: author, year, what it has (study questions? answers? vocab lists with keys?)> | <not-found-after-search, confirmed by the user on DATE>.

## Content per chapter (minimums)
30+ panels (4-6 sections, a Quick path of 8-16 `core` panels), 15+ Boss quiz items, 8+ Fact or Fib, 4 Think deep (why/compare/whatif/judge),
order + cause + bookQuotes games, 8+ fill-ins, vocabulary cards, Q&A (guide study questions word for word with `tgq`; `modelSrc: "sample"` +
qa-evidence.json when the guide has no answers; 4 `core`).

## Known align traps (write it right the first time)
- Fact-or-Fib explanations start with "True." or "Fib." (not "Fact.": the word is not in most books).
- Every kid-written vocabulary definition needs a `vocab|word|reason` line in align-exceptions.txt (book sidebar definitions do not).
- Wrong-year distractors need `num|YEAR|deliberate distractor` lines.
- Evidence that contains "no/not/never" for a positive answer needs a `neg|id|reason` line; better, pick evidence without the negation.
- The right option must share more words with its evidence than any wrong option (avoid distractors made of evidence words).
- "Who said it" quotes must be one contiguous run of book text; do not stitch two sentences around a "said X".
- Sentences that cross a page break cite both pages ("40-41"); qa-check also requires the evidence to START on the cited page.
- With `alignCommonWords: true` plain words (maybe, together, family, night...) are allowed; anything else must be a book word.

## Hard parts
<how the book's violence/prejudice is handled: book's words, no gore in pictures, one short aside where it helps>

## Pictures
Recurring people and places live in work/characters.json; scenes say `{ROBIN}` etc. Who stands/kneels/holds what, how many people, what is
NOT there. Fixes after review go to picfix.json (one picture) or characters.json (every picture of that person).
