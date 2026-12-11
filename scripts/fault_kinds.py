"""Closed publication taxonomy, mirrored in KrLaw/FaultKind.lean.

The crosswalk uses recorded classes and review verdicts. The row exceptions
record individual decisions from rereading the cited text and review evidence.
Excluded adjudications stay in the review files.
"""

from typing import NamedTuple


class KindInfo(NamedTuple):
    family: str
    title: str


FAMILY_TITLES = {
    "reference": "인용 오류",
    "numbering": "번호 오류",
    "wording": "문구 오류",
    "logic": "논리 오류",
    "outdated": "낡은 표현",
}

KINDS = {
    "danglingRef": KindInfo("reference", "대상이 없는 인용"),
    "refToInactive": KindInfo("reference", "효력을 잃은 대상 인용"),
    "wrongReference": KindInfo("reference", "잘못되거나 빠진 인용"),
    "staleSaved": KindInfo("reference", "부칙으로 효력이 이어지는 옛 인용"),
    "duplicateDesignation": KindInfo("numbering", "번호 중복"),
    "designationGap": KindInfo("numbering", "번호 순서 누락"),
    "malformedDesignation": KindInfo("numbering", "조항 번호 표기 오류"),
    "wrongWord": KindInfo("wording", "잘못된 어휘 또는 문구"),
    "missingWord": KindInfo("wording", "빠진 단어 또는 구절"),
    "extraWord": KindInfo("wording", "불필요하거나 중복된 단어 또는 구절"),
    "punctuation": KindInfo("wording", "문장 부호와 띄어쓰기 오류"),
    "figureSlip": KindInfo("wording", "수치 오류"),
    "contradiction": KindInfo("logic", "규칙 충돌"),
    "gap": KindInfo("logic", "규칙의 빈틈"),
    "impossibleRule": KindInfo("logic", "충족할 수 없는 규칙"),
    "circular": KindInfo("logic", "순환 의존"),
    "conflictingDefinition": KindInfo("logic", "정의 충돌"),
    "invertedRule": KindInfo("logic", "뒤집힌 규칙"),
    "penaltyWithoutDuty": KindInfo("logic", "위반할 의무가 없는 벌칙"),
    "expired": KindInfo("outdated", "기한이 지난 규정"),
    "staleName": KindInfo("outdated", "옛 기관명과 용어"),
    "heldUnconstitutional": KindInfo("outdated", "위헌 판단을 받은 문언"),
    "staleAct": KindInfo("outdated", "옛 법률 제목"),
    "staleProvision": KindInfo("outdated", "효력이 끝난 인용과 절차"),
}


def by_label(groups):
    """Expand whitespace-separated, exact legacy labels or row IDs."""
    table = {}
    for kind, labels in groups.items():
        if kind not in KINDS:
            raise ValueError(f"unknown fault kind {kind!r}")
        for label in labels.split():
            if label in table:
                raise ValueError(f"duplicate fault mapping for {label!r}")
            table[label] = kind
    return table


REFERENCE_CHECKS = by_label({
    "danglingRef": "articleMissing paraMissing",
    "refToInactive": "actRepealed articleDeleted paraDeleted",
})

REFERENCE_VERDICTS = {
    "stale_saved": "staleSaved",
    "stale_inert": "staleProvision",
}

NAME_VERDICTS = by_label({
    "staleAct": "renamed_deemed renamed_no_deeming",
    "refToInactive": "repealed",
    "wrongWord": "typo_or_variant",
})

TEXT_CLASSES = by_label({
    "extraWord": "repeatedWord",
    "figureSlip": "invalidDate",
    "duplicateDesignation": "duplicateArticle",
})

LOGIC_CHECKS = {
    ("penaltyOnDeleted", "articleDeleted"): "penaltyWithoutDuty",
    ("penaltyOnDeleted", "paraDeleted"): "penaltyWithoutDuty",
    ("penaltyWithoutRule", ""): "penaltyWithoutDuty",
}
LOGIC_CLASSES = {label for label, _ in LOGIC_CHECKS}

# The same free-text label can describe different faults in different families.
# The legacy family is part of the lookup. The closed kind sets the output family.
READING_KINDS = {
    "reference": by_label({
        "danglingRef": "nonexistent_paragraph",
        "refToInactive": """
            broken_dependency deleted_in_range deleted_reference deleted_target
            indirect_deleted_target moved_target stale_permit_condition
        """,
        "malformedDesignation": "malformed_reference",
        "extraWord": "act_title_typo",
        "wrongReference": """
            actor_mismatch ambiguous_antecedent ambiguous_jurisdiction ambiguous_reference
            ambiguous_substitution authority_mismatch authority_omission counting_scope
            definition_scope duplicate_reference eligibility_scope exception_reference exception_scope
            excluded_prerequisite hearing_list_omission hearing_scope imprecise_reference
            incompatible_scope incomplete_list incomplete_range incomplete_reference incomplete_substitution
            indirect_reference inoperative_exception institution_scope misdescribed_target
            misdirected_duty misplaced_reference missing_act_name missing_alternative missing_antecedent
            missing_applicant missing_designator missing_disposition missing_entity missing_exception
            missing_monitoring_basis missing_order missing_paragraph missing_paragraph_level missing_rate
            missing_reference_date missing_scope missing_scope_reference missing_subdivision
            missing_substitution missing_target missing_time_anchor omitted_application omitted_authority
            omitted_disqualification omitted_exception omitted_extension_basis omitted_paragraph
            omitted_penalty_provision omitted_plan omitted_procedure omitted_reference omitted_scope
            omitted_trigger overbroad_citation overbroad_incorporation overbroad_range overbroad_reference
            overbroad_target overlapping_scope overlapping_target permission_as_duty quorum_scope
            redundant_reference renumbered_target scope_mismatch self_reference subject_mismatch
            substitution_mismatch substitution_scope time_mismatch unclear_application
            unclear_registration_basis unreconciled_exception unspecified_use unused_substitution
            wrong_act wrong_anchor wrong_article wrong_designator wrong_item wrong_level wrong_paragraph
            wrong_procedure wrong_provision wrong_range wrong_reference wrong_referent wrong_rule_reference
            wrong_scope wrong_sender wrong_source wrong_subject_matter wrong_substitution wrong_target
            wrong_threshold wrong_trigger wrong_unit
        """,
    }),
    "numbering": by_label({
        "malformedDesignation": "article_number_typo malformed_citation missing_article_number missing_paragraph typo",
        "staleProvision": "stranded_enumeration",
    }),
    "wording": by_label({
        "wrongWord": """
            ambiguous_scope deemed_result_ambiguity grammar scope_ambiguity scope_conflict title_mismatch
            typo unclear_condition unclear_date_list unclear_modifier unclear_recording unclear_referent wrong_word
        """,
        "missingWord": "authority_omission omitted_scope omitted_term scope_omission",
        "extraWord": "duplicate_requirement",
        "punctuation": "punctuation spacing",
        "gap": "missing_start_date undefined_term",
    }),
    "logic": by_label({
        "contradiction": """
            allocation_conflict calculation_mismatch conflicting_limitations conflicting_subject
            conjunction_scope contradictory_condition overlapping_conditions recipient_mismatch
        """,
        "gap": """
            actor_mismatch actor_scope ambiguous_condition ambiguous_conjunction ambiguous_finality
            ambiguous_republication ambiguous_tiebreak ambiguous_vacancy authority_mismatch breach_scope
            calculation_gap condition_mismatch conjunctive_scope deadline_conflict deadline_mismatch
            delegated_duty_scope duty_scope exception_scope hearing_list_omission incomplete_scope
            mismatched_substitution missing_assessment_basis missing_completion_path missing_condition
            missing_counterparty missing_deadline missing_destination missing_effective_date missing_fine
            missing_floor missing_formula missing_nonresponse missing_party missing_publication_branch
            missing_remedy missing_revocation_ground missing_rights missing_start_date missing_successor
            modality_mismatch notice_scope omitted_authority omitted_conduct omitted_duty
            omitted_eligibility_rule omitted_objectors omitted_omission omitted_review omitted_scope
            optional_prerequisite overbroad_citation overbroad_license_requirement overbroad_reference
            overbroad_scope overlapping_charges overlapping_deadlines overlapping_duties
            overlapping_jurisdiction overlapping_offenses overlapping_penalties overlapping_ranges
            overlapping_rates overlapping_sanctions overlapping_scope period_mismatch protection_scope
            redundant_category remedy_scope_mismatch sanction_scope sanction_scope_mismatch
            sanction_subject_mismatch scope_ambiguity scope_conflict scope_mismatch scope_omission
            self_authorization settlement_mismatch subject_omission sunset_gap threshold_gap timing_mismatch
            trigger_mismatch unclear_effective_time underinclusive_definition unexpressed_exception
            unmatched_applicant wrong_actor wrong_addressee wrong_start_date
        """,
        "impossibleRule": """
            empty_scope empty_time_window excluded_predicate expired_body impossible_prerequisite
            inconsistent_element inoperative_option odd_headcount premature_trigger recapture_mismatch zero_margin
        """,
        "circular": "circular_condition",
        "conflictingDefinition": """
            competing_caps definition_exception definition_scope definition_scope_conflict
            overlapping_definitions role_mismatch
        """,
        "invertedRule": """
            calculation_conflict conflicting_exception eligibility_mismatch negated_disjunction negation_scope rate_mismatch
        """,
        "penaltyWithoutDuty": """
            missing_duty missing_prohibition overbroad_penalty_reference penalty_on_deleted penalty_scope_mismatch
            penalty_without_rule permission_as_duty power_as_duty sanction_object_mismatch
        """,
    }),
    "outdated": by_label({
        "expired": "obsolete_time_window sunset_scope",
        "staleName": "legacy_occupation legacy_term obsolete_category obsolete_metric stale_heading stale_tax stale_term stale_title",
        "staleAct": "stale_name",
        "staleProvision": "obsolete_seal_requirement stale_authority stale_inert stale_locator stale_procedure",
        "staleSaved": "stale_saved",
        "wrongReference": "stale_appendix",
    }),
}

# Exact exceptions keyed by the reviewed verdict and the adjudicated row ID.
ROW_KINDS = {
    # These mechanically missing units were removed or moved. I00022 has two 항 markers.
    "broken": by_label({
        "refToInactive": "K00053 K00066 K00067 K00074 K00084 K00110",
        "malformedDesignation": "I00022",
    }),
    # Spent deadlines and disused tax names among otherwise inert references.
    "stale_inert": by_label({
        "expired": "K00030 K00038 K00039 K00040 K00041 K00042 K00043",
        "staleName": "R00099 R01486",
    }),
    # In these renamed-act cases the reviewers found no corresponding current provision.
    "renamed_deemed": by_label({
        "refToInactive": "N00066 N00067 N00087 N00118 N00119 N00120 N00138 N00143 N00148 N00190",
    }),
    "typo_or_variant": by_label({
        "missingWord": "N00010 N00026 N00131 N00215 N00216",
        "extraWord": "N00070 N00081",
        "punctuation": "N00122",
    }),
    # Distinguish a nonexistent subdivision, a removed one, and an omitted citation to a live one.
    "missing_target": by_label({"danglingRef": "R00233", "refToInactive": "R01384"}),
    "missing_paragraph": {"R00896": "refToInactive"},
    "wrong_paragraph": {"R01550": "refToInactive"},
    "missing_subdivision": by_label({
        "danglingRef": "R01238 R01409",
        "refToInactive": "R01438 R01439",
    }),
    "self_reference": {"R01451": "circular"},  # The amount depends on its own provision.
    "permission_as_duty": {"R00760": "penaltyWithoutDuty"},  # Optional electronic posting.
    "incompatible_scope": {"R00874": "impossibleRule"},  # Mutually exclusive disease classes.
    # R00697 has a period inside the citation list. Other malformed citations have bad unit markers.
    "malformed_citation": {"R00697": "punctuation"},
    "typo": by_label({
        "punctuation": """
            R00117 R00118 R00122 R00139 R00457 R00743 R00929 R01021 R01022 R01042 R01046 R01177
            R01194 R01195 R01224 R01327 R01524 R01527 R01568 R01591
        """,
        "extraWord": "R00510 R00878 R01030 R01467 R01473",
        "missingWord": "R00290 R00371 R00834 R00933 R01086 R01243 R01246",
        "malformedDesignation": "R00196",
    }),
    "grammar": by_label({
        "missingWord": """
            R00154 R00162 R00198 R00213 R00235 R00301 R00327 R00414 R00435 R00452 R00456 R00464 R00537
            R00670 R00674 R00728 R00734 R00855 R00879 R01037 R01206 R01244 R01286 R01372 R01454 R01456
            R01476 R01515 R01541
        """,
        "extraWord": """
            R00110 R00134 R00296 R00360 R00372 R00534 R00572 R00578 R00664 R00756
            R00840 R00954 R00968 R01160 R01264 R01273 R01288 R01289 R01329 R01472
        """,
        "punctuation": "R01261",
        "gap": "R00028 R01332",
    }),
    "wrong_word": by_label({
        "missingWord": """
            R00021 R00047 R00094 R00373 R00610 R00613 R00616 R00803 R00852 R00981 R01027 R01047 R01061
            R01140 R01223 R01587 R01605 R01607 R01649
        """,
        "extraWord": "R01320 R01448 R01457 R01625",
        "staleName": "R00469 R01363 R01368 R01602",
        "conflictingDefinition": "R01440",
    }),
    "title_mismatch": by_label({"missingWord": "R01114 R01115"}),
    # These logic readings establish an impossibility, conflict, inversion, or missing duty.
    "contradictory_condition": by_label({"impossibleRule": "R01198 R01227"}),
    "deadline_conflict": by_label({"impossibleRule": "R01188 R01281"}),
    "deadline_mismatch": {"R00817": "impossibleRule"},
    "negation_scope": {"R01134": "gap"},
    "wrong_actor": by_label({"impossibleRule": "R00637 R01482", "contradiction": "R00135"}),
    "actor_scope": {"R00644": "penaltyWithoutDuty"},
    "actor_mismatch": {"R01358": "penaltyWithoutDuty"},
    "sanction_scope": {"R01257": "invertedRule"},
    "modality_mismatch": {"R01155": "contradiction"},
    "scope_conflict": {"R01403": "contradiction"},
    "scope_mismatch": by_label({
        "impossibleRule": "R00270",
        "penaltyWithoutDuty": "R01597",
    }),
}

# Seven new observations, matched by act, unit, and quote before assigning a candidate kind.
NEW_OBSERVATIONS = {
    ("001466", "1400:3",
     '이 경우 "제33조제6항에 따른 산업시설구역"은 "자유무역지역"으로 본다.'): "wrongReference",
    ("001556", "32202:4",
     '같은 조 제2항ㆍ제6항ㆍ제7항 중 "중앙행정기관의 장"은 각각 "관세청장"으로 본다.'): "wrongReference",
    ("001584", "4800:1",
     '부실상호저축은행의 인수(「금융산업의 구조개선에 관한 법률」 제2조제4호에 따른 인수를 말한다)'): "wrongReference",
    ("001584", "5200:0",
     '같은 법 제2조제3호에 따른 부실금융기관(이하 "부실금융기관"이라 한다)'): "wrongReference",
    ("010162", "10800:3",
     '"해당 지방자치단체의 공무원(국가공무원을 포함한다)"'): "wrongReference",
    ("010162", "11900:2",
     '같은 법 제29조제1항 중 "「국가공무원법」 제71조제1항제4호"는 "「지방공무원법」 제63조제1항제3호"로, '
     '"같은 법 제72조제3호"는 "「지방공무원법」 제64조제3호"로 본다.'): "wrongReference",
    ("010965", "2600:5",
     '제1항 및 제2항에 따른 허가 및 그 사후관리에 필요한 사항은 해양수산부령으로 정한다.'): "wrongReference",
}


def kind_for_row(row, *, observation=None):
    """Resolve a published row from its recorded source, class, and verdict."""
    source, label, verdict = row["source"], row["class"], row["verdict"]
    try:
        if source in {"external", "internal"}:
            if source == "external" and label == "staleActName":
                kind = NAME_VERDICTS[verdict]
            else:
                kind = REFERENCE_CHECKS[label]
                if verdict != "broken":
                    kind = REFERENCE_VERDICTS[verdict]
        elif source == "text" and verdict == "":
            kind = TEXT_CLASSES[label]
        elif source == "norm" and row["grade"] == "candidate":
            kind = LOGIC_CHECKS[label, verdict]
        elif source == "norm" and label in LOGIC_CLASSES:
            kind = READING_KINDS[row["family"]][verdict]
        elif source == "norm-reading" and label == "observation":
            if verdict != "":
                kind = READING_KINDS[row["family"]][verdict]
            elif row["grade"] == "candidate":
                kind = NEW_OBSERVATIONS[observation]
            else:
                raise KeyError(verdict)
        else:
            raise KeyError(source)
    except KeyError as exc:
        raise ValueError(
            f"{row['id']}: unmapped fault ({source!r}, {row['family']!r}, {label!r}, {verdict!r})"
        ) from exc
    return ROW_KINDS.get(verdict, {}).get(row["id"], kind)


def validate_kind(row):
    """Require a closed kind consistent with the stored family."""
    kind = row.get("kind")
    if kind not in KINDS:
        raise ValueError(f"{row['id']}: unknown fault kind {kind!r}")
    expected = KINDS[kind].family
    if row["family"] != expected:
        raise ValueError(f"{row['id']}: {kind} belongs to {expected}, got {row['family']}")
