# Norm reading brief (worker brief, English)

Goal: write Norm records for a fixed list of acts that have no `data/norm/<id>.json` yet, so the Norm layer can
grow past the first 99 acts. The pilot (50 acts, `docs/norm_pilot.json`) is done; the expansion batches are in
`docs/norm_expand.json`. The guide gained `DUT6`, `OTH7`, `OTH8` and clearer rules after the pilot: re-read it.

Read first: `AGENTS.md`, `docs/NORM_GUIDE.md` (the classification rules; every norm carries a `rule` code from it),
and one finished example such as `data/norm/000156.json`.

## What to do, per act in your list
1. `python3 scripts/norm_units.py <id> --count`, then read units in slices:
   `python3 scripts/norm_units.py <id> --from N --to M`. Read every unit yourself, one by one. No keyword or regex
   classification (AGENTS.md "Never").
2. Write part files `data/norm/parts/<id>_<lo>_<hi>.json` covering units[lo:hi] (contiguous, from 0 to the count; one
   part for the whole act is fine, split large acts into parts of ~300 units). Shape (see `scripts/norm_validate.py`):
   `{"act_id", "act_name", "reader": "<your worker name>", "guide": "docs/NORM_GUIDE.md", "norms": [...], "observations": [...]}`.
   Each norm: `key` ("<art>:<para>"), `art`, `para`, `kind`, `rule` (guide code matching kind), `subject`,
   `quote` (verbatim substring of the unit, >= 15 chars or the whole unit), `targets` (required for penalty and for
   rules that give effect to other articles of the same act), optional Korean `note`.
   Every live unit needs >= 1 norm; one norm per independent normative sentence (main text vs 단서 separately).
3. `observations`: only real suspected faults you notice while reading (broken cross-reference, wrong word,
   numbering slip, outdated name/date, logical conflict or gap). Each: `key`, `family`
   (logic|reference|wording|numbering|outdated), verbatim `quote`, Korean `note` saying why. Do not pad.
   For logic observations that turn on delegating words, read the decree first (`scripts/decree.py`, AGENTS.md).
4. Read every 호 and 목 of a unit to the end, even long lists (인허가 의제, 업무 열거). If your viewer truncates
   output, print the unit in smaller pieces. Never skip text you have not seen.
5. Penalty `targets`: only the provisions whose duty or prohibition was violated; when the penalty clause itself
   defines the act, target the penalty clause itself (see the guide, penalty section).
6. Validate each part: `python3 scripts/norm_validate.py --strict data/norm/parts/<id>_<lo>_<hi>.json` must print no
   errors.

## Do not
- Run `scripts/norm_merge.py`, `norm_review_merge.py`, `gen_norm.py`, or `lake build` (the orchestrator merges and
  builds). Do not edit any tracked file, any other act's parts, or anything outside `data/norm/parts/`.
- Commit, push, or touch git.
- Use a shared scratch file. Put any helper script under your own folder (`<scratchpad>/<worker name>/`); helpers
  may only reshape what you decided (JSON assembly, quote padding), never decide a kind or rule. A helper that
  locates a quote from an anchor must fail loudly when the anchor is not found, never fall back to another
  sentence (such as the start of the unit): each quote must be the sentence that carries that norm.
- Print the law.go.kr key.

## Done when
All your acts have part files covering every unit and each passes `norm_validate.py --strict`.
End with a short summary: acts done (id, units, norms, observations), time-consuming or ambiguous cases, any guide
rule that was hard to apply (concrete examples), and blockers. No long logs.
