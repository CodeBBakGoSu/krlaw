# Rules for every worker on KrLaw

KrLaw models Korean law in Lean 4 and reports faults in the style of lean-us-law. Read README.md (Korean),
docs/ROADMAP.md (the plan) and docs/NORM_GUIDE.md (Norm labels) before you start.

## Never
- Print, log, copy or commit the law.go.kr key (`LAW_GO_KR_OC` in `.env`) or any URL containing it. Redact it as `***`.
- Use `sorry`, `native_decide`, `axiom`, `implemented_by` or `@[extern]` in Lean. Proofs are `decide +kernel`, `omega`,
  `simp` or short term proofs, checked by the kernel.
- Classify, grade or judge legal text with keyword rules or regexes. Scripts may find *candidates*; every candidate that
  becomes a published fault is read one by one by a reader (you or a sub-reader) against the text.
- Paraphrase when you quote. Every quote is a verbatim substring of the official text (data/api/<id>.json or the
  fetched source), checked by a script.
- Edit files another worker owns (see your brief), rewrite git history, or push. Commit only on your own branch.

## Faults
- Families: reference, numbering, wording, logic, outdated. Basis: proved (a Lean theorem), mechanical (a fixed check,
  no theorem), reading (a reader, confirmed by a second reading). Grades: certain, probable, candidate, excluded.
- A reading-only fault is never `proved`. A fault is `certain` only after a second, independent reading.
- Each fault records: id, family, kind, basis, grade, citing act/article, target (if any), verbatim quote, Korean note
  saying why, and the Lean theorem name when proved.

## Data
- `data/api/<법령ID>.json`: current act texts (law.go.kr DRF, as of REF_DATE in scripts). `data/api/scheduled/`:
  promulgated, not yet in force. `scripts/norm_units.py` gives the reading units of an act.
- Encoding: 제n조의m -> n*100+m; ① -> 1; para 0 = whole article.
- Fetch with the helpers in `scripts/` (they read the key from `.env`); be gentle: <= 5 requests/second, cache raw
  responses under `data/` paths that are git-ignored.

## Done
- `lake build` (and the library you touched) passes; your validators pass; your branch has one or more commits with a
  clear message ending in `Co-Authored-By: Codex <noreply@openai.com>`.
- End with a short summary: files changed, counts, verification run, open questions. No long logs.
