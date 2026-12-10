import pytest

from risk_repository.classify import Entity, Intent, Subdomain, Timing
from risk_repository.classify_pending.reviews import AXIS_FIELDS, ReviewField
from risk_repository.merge.codings import (
    NOT_A_RISK,
    Coding,
    Disagreement,
    Review,
    ReviewMode,
    human_verdict,
)

CODING = Coding(
    entity=Entity.HUMAN,
    intent=Intent.INTENTIONAL,
    timing=Timing.POST_DEPLOYMENT,
    subdomain=Subdomain.FALSE_INFORMATION,
)


def codings(
    reviewer: str,
    mode: ReviewMode,
    coding: Coding = CODING,
) -> list[Review]:
    values = {
        ReviewField.ENTITY: coding.entity,
        ReviewField.INTENT: coding.intent,
        ReviewField.TIMING: coding.timing,
        ReviewField.SUBDOMAIN: coding.subdomain,
    }
    return [
        Review(
            risk_id="rec1",
            reviewer=reviewer,
            field=field,
            value=value,
            mode=mode,
        )
        for field, value in values.items()
    ]


def dismissal(reviewer: str, mode: ReviewMode) -> Review:
    return Review(
        risk_id="rec1",
        reviewer=reviewer,
        field=ReviewField.VALIDITY,
        value=NOT_A_RISK,
        mode=mode,
    )


class TestCoding:
    @pytest.mark.parametrize(
        ("subdomain", "domain"),
        [(Subdomain.FALSE_INFORMATION, "3"), (Subdomain.UNCLASSIFIED, "X")],
    )
    def test_domain_prefixes_subdomain(self, subdomain: Subdomain, domain: str) -> None:
        coding = CODING.model_copy(update={"subdomain": subdomain})

        assert coding.domain == domain


class TestHumanVerdict:
    def test_unreviewed_risk_is_missing_every_axis(self) -> None:
        verdict = human_verdict([], deciding_reviewer=None)

        assert not verdict.reviewed
        assert verdict.coding is None
        assert verdict.missing_fields == AXIS_FIELDS

    def test_ignores_pipeline_reviews(self) -> None:
        verdict = human_verdict(
            codings("pipeline:v1", ReviewMode.BLIND), deciding_reviewer=None
        )

        assert not verdict.reviewed
        assert verdict.coding is None

    def test_takes_a_single_reviewers_coding(self) -> None:
        verdict = human_verdict(
            codings("Ada", ReviewMode.ANCHORED), deciding_reviewer=None
        )

        assert verdict.reviewed
        assert verdict.coding == CODING
        assert verdict.missing_fields == frozenset()
        assert verdict.disagreements == ()

    def test_reports_disagreement_across_modes(self) -> None:
        blind = CODING.model_copy(update={"entity": Entity.AI})

        verdict = human_verdict(
            [
                *codings("Ada", ReviewMode.BLIND, blind),
                *codings("Grace", ReviewMode.ANCHORED),
            ],
            deciding_reviewer=None,
        )

        assert verdict.coding is None
        assert verdict.disagreements == (
            Disagreement(
                field=ReviewField.ENTITY,
                values_by_reviewer={"Ada": "ai", "Grace": "human"},
            ),
        )

    def test_agreement_across_modes_resolves(self) -> None:
        verdict = human_verdict(
            [
                *codings("Ada", ReviewMode.BLIND),
                *codings("Grace", ReviewMode.ANCHORED),
            ],
            deciding_reviewer=None,
        )

        assert verdict.coding == CODING
        assert verdict.disagreements == ()

    def test_takes_a_blind_coding(self) -> None:
        verdict = human_verdict(
            codings("Ada", ReviewMode.BLIND), deciding_reviewer=None
        )

        assert verdict.reviewed
        assert verdict.coding == CODING

    def test_agreeing_reviewers_resolve(self) -> None:
        verdict = human_verdict(
            [
                *codings("Ada", ReviewMode.ANCHORED),
                *codings("Grace", ReviewMode.ANCHORED),
            ],
            deciding_reviewer=None,
        )

        assert verdict.coding == CODING

    def test_reports_disagreement_in_the_same_mode(self) -> None:
        other = CODING.model_copy(update={"intent": Intent.OTHER})

        verdict = human_verdict(
            [
                *codings("Grace", ReviewMode.ANCHORED, other),
                *codings("Ada", ReviewMode.ANCHORED),
            ],
            deciding_reviewer=None,
        )

        assert verdict.coding is None
        assert verdict.disagreements == (
            Disagreement(
                field=ReviewField.INTENT,
                values_by_reviewer={"Ada": "intentional", "Grace": "other"},
            ),
        )

    def test_reports_fields_no_one_has_coded(self) -> None:
        partial = [
            review
            for review in codings("Ada", ReviewMode.ANCHORED)
            if review.field != ReviewField.TIMING
        ]

        verdict = human_verdict(partial, deciding_reviewer=None)

        assert verdict.coding is None
        assert verdict.missing_fields == {ReviewField.TIMING}

    def test_dismissal_marks_not_a_risk(self) -> None:
        verdict = human_verdict(
            [dismissal("Ada", ReviewMode.ANCHORED)], deciding_reviewer=None
        )

        assert verdict.not_a_risk
        assert verdict.coding is None
        assert verdict.missing_fields == frozenset()

    def test_reports_dismissal_contested_in_another_mode(self) -> None:
        verdict = human_verdict(
            [
                dismissal("Ada", ReviewMode.BLIND),
                *codings("Grace", ReviewMode.ANCHORED),
            ],
            deciding_reviewer=None,
        )

        assert not verdict.not_a_risk
        assert verdict.disagreements == (
            Disagreement(
                field=ReviewField.VALIDITY,
                values_by_reviewer={"Ada": "not-a-risk", "Grace": "risk"},
            ),
        )

    def test_reports_dismissal_contested_by_another_reviewer(self) -> None:
        verdict = human_verdict(
            [
                dismissal("Ada", ReviewMode.ANCHORED),
                *codings("Grace", ReviewMode.ANCHORED),
            ],
            deciding_reviewer=None,
        )

        assert not verdict.not_a_risk
        assert verdict.disagreements == (
            Disagreement(
                field=ReviewField.VALIDITY,
                values_by_reviewer={"Ada": "not-a-risk", "Grace": "risk"},
            ),
        )

    def test_rejects_a_value_outside_the_taxonomy(self) -> None:
        reviews = [
            review.model_copy(update={"value": "9.9"})
            if review.field == ReviewField.SUBDOMAIN
            else review
            for review in codings("Ada", ReviewMode.ANCHORED)
        ]

        with pytest.raises(ValueError, match=r"9\.9"):
            human_verdict(reviews, deciding_reviewer=None)


class TestDecidingReviewer:
    def test_settles_a_disagreement_with_their_answer(self) -> None:
        other = CODING.model_copy(update={"intent": Intent.OTHER})

        verdict = human_verdict(
            [
                *codings("Ada", ReviewMode.ANCHORED),
                *codings("Grace", ReviewMode.ANCHORED, other),
            ],
            deciding_reviewer="Ada",
        )

        assert verdict.coding == CODING
        assert verdict.disagreements == ()
        assert verdict.settled == (
            Disagreement(
                field=ReviewField.INTENT,
                values_by_reviewer={"Ada": "intentional", "Grace": "other"},
            ),
        )

    def test_takes_others_answers_on_fields_they_left_blank(self) -> None:
        other = CODING.model_copy(update={"intent": Intent.OTHER})
        partial = [
            review
            for review in codings("Ada", ReviewMode.ANCHORED)
            if review.field != ReviewField.SUBDOMAIN
        ]

        verdict = human_verdict(
            [*partial, *codings("Grace", ReviewMode.ANCHORED, other)],
            deciding_reviewer="Ada",
        )

        assert verdict.coding == CODING

    def test_leaves_a_disagreement_they_took_no_part_in(self) -> None:
        other = CODING.model_copy(update={"intent": Intent.OTHER})

        verdict = human_verdict(
            [
                *codings("Ada", ReviewMode.ANCHORED),
                *codings("Grace", ReviewMode.ANCHORED, other),
            ],
            deciding_reviewer="Hedy",
        )

        assert verdict.coding is None
        assert [d.field for d in verdict.disagreements] == [ReviewField.INTENT]
        assert verdict.settled == ()

    def test_their_dismissal_marks_not_a_risk(self) -> None:
        verdict = human_verdict(
            [
                dismissal("Ada", ReviewMode.ANCHORED),
                *codings("Grace", ReviewMode.ANCHORED),
            ],
            deciding_reviewer="Ada",
        )

        assert verdict.not_a_risk
        assert verdict.coding is None
        assert [d.field for d in verdict.settled] == [ReviewField.VALIDITY]

    def test_their_coding_overrides_a_dismissal(self) -> None:
        verdict = human_verdict(
            [
                dismissal("Ada", ReviewMode.ANCHORED),
                *codings("Grace", ReviewMode.ANCHORED),
            ],
            deciding_reviewer="Grace",
        )

        assert not verdict.not_a_risk
        assert verdict.coding == CODING
        assert verdict.disagreements == ()
        assert [d.field for d in verdict.settled] == [ReviewField.VALIDITY]
