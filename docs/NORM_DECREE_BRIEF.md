# Norm reading brief for decrees (시행령 and 시행규칙; worker brief, English)

Goal: write Norm records for every 시행령 and then every 시행규칙 of the acts in KrLaw, so that later checks can compare what an act leaves
to its decree ("대통령령으로 정하는 …") with what the decree actually says, and find faults inside decrees.

Read first: `AGENTS.md`, `docs/NORM_GUIDE.md` (the classification rules; every norm carries a `rule` code from it),
`docs/NORM_BRIEF.md` (the act brief: this brief only lists what differs), and one finished act such as
`data/norm/000156.json`.

## Where things are
- Plan: `docs/norm_decree_plan.json` (`batches` of whole decrees, ~2,000 units each: `d…` are 시행령, `r…` are
  시행규칙; `parents` maps each decree ID to its parent act ID, name and kind). Do the `d…` batches first. A decree is done when `data/norm_decree/<decree ID>.json` exists.
- Decree texts: `data/decree/<decree ID>.json` (same DRF format as `data/api/`). `scripts/norm_units.py <decree ID>`
  reads them like an act: `--count`, then `--from N --to M`.
- The parent act: `data/api/<parent act ID>.json` and its Norm `data/norm/<parent act ID>.json` (you may read both).

## What differs from the act brief
1. Part files go to `data/norm_decree/parts/<decree ID>_<lo>_<hi>.json`, with the same shape and
   `"guide": "docs/NORM_GUIDE.md"`. Validate with `python3 scripts/norm_validate.py --strict <that file>`.
2. `act_refs` (new, on a norm): `[[art, para], ...]` for the provisions of the parent act that this norm fills or
   cites ("법 제16조제1항에서 \"대통령령으로 정하는 주주\"란 …" -> `[[1600, 1]]`; "법 제5조에 따른 신고" -> `[[500, 0]]`).
   In a 시행규칙, write `decree_refs` the same way for the articles of the 시행령 it fills or cites ("영 제5조제2항에
   따른 …" -> `[[500, 2]]`), and `act_refs` for 법. The 시행령 ID is in `data/decree/index.json` under the parent act.
   Encoding as in AGENTS.md (제n조의m -> n*100+m, para 0 = whole article). Write it whenever the text names an
   article of 법; leave it out when it does not. `targets` stays for provisions of the decree itself.
3. Classification: a decree sentence is classified by what it does, as in an act.
   - "법 제X조에서 \"…\"란 …을 말한다" fills a delegated term: a definition (`DEF` code) with `act_refs`.
   - A decree that sets a 과태료 amount table (별표) applies the act's penalty: classify the unit that sets the
     amounts as penalty with `targets`/`act_refs` to the violated provisions as far as the text states them.
   - Delegations onward ("…은 국토교통부령으로 정한다", "…장관이 정하여 고시한다") are procedure/other as the guide says.
4. Observations, as in the act brief: only real suspected faults. For a decree also note
   - a decree article citing a 법 article that does not hold the delegating words it claims ("법 제X조에서 … 이란"
     where 법 제X조 has no such words), or that is deleted;
   - a decree that goes beyond the delegation or contradicts the act (quote both);
   - a decree reference to its own article that is wrong.
   Quote the decree verbatim; put the parent act's words in the note with their article.
5. Do not grade, publish or edit anything outside `data/norm_decree/parts/`.
6. Reader names: the six subagents are `dot-d1` .. `dot-d6`, one fixed name each, written in the part file's `reader`.
   The later checks (`scripts/norm_sample.py --decree`, `scripts/decree_check.py`) use the same subagent as
   `dot-s<i>` / `dot-e<i>` and keep it away from decrees it classified, so the numbering must not change.

## Done when
Every decree in your list has part files covering every unit, each passing `norm_validate.py --strict`.
End with a short summary: decrees done (ID, units, norms, observations), unclear guide cases with examples, blockers.
