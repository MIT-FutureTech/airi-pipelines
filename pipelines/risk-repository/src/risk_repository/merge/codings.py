from collections.abc import Iterable
from enum import StrEnum

from pydantic import BaseModel

from risk_repository.classify import Entity, Intent, Subdomain, Timing
from risk_repository.classify_pending.reviews import (
    AXIS_FIELDS,
    PIPELINE_REVIEWER_PREFIX,
    ReviewField,
)

NOT_A_RISK = "not-a-risk"
RISK = "risk"


class ReviewMode(StrEnum):
    BLIND = "blind"
    ANCHORED = "anchored"


class Review(BaseModel, frozen=True):
    """One reviewer's answer on one field of one risk."""

    risk_id: str
    reviewer: str
    field: ReviewField
    value: str
    mode: ReviewMode

    @property
    def is_human(self) -> bool:
        return not self.reviewer.startswith(PIPELINE_REVIEWER_PREFIX)


class Coding(BaseModel, frozen=True):
    entity: Entity
    intent: Intent
    timing: Timing
    subdomain: Subdomain

    @property
    def domain(self) -> str:
        """The code of the subdomain's domain: `3` for `3.1`, `X` for `X.1`."""
        return self.subdomain.split(".")[0]


class Disagreement(BaseModel, frozen=True):
    field: ReviewField
    values_by_reviewer: dict[str, str]


class Verdict(BaseModel, frozen=True):
    """What human reviewers concluded about one risk.

    `settled` lists the disagreements that the deciding reviewer's answer settled.
    """

    reviewed: bool
    not_a_risk: bool
    coding: Coding | None
    missing_fields: frozenset[ReviewField]
    disagreements: tuple[Disagreement, ...]
    settled: tuple[Disagreement, ...]


def human_verdict(
    reviews: Iterable[Review], *, deciding_reviewer: str | None
) -> Verdict:
    """Combine one risk's human reviews into a single verdict.

    Every human reviewer must agree, whichever mode they reviewed in. Where they do
    not, the deciding reviewer's answer settles the field if they gave one; otherwise
    the field is reported as a disagreement.
    """
    human = [review for review in reviews if review.is_human]
    if not human:
        return Verdict(
            reviewed=False,
            not_a_risk=False,
            coding=None,
            missing_fields=frozenset(AXIS_FIELDS),
            disagreements=(),
            settled=(),
        )
    dismissers = {
        review.reviewer
        for review in human
        if review.field == ReviewField.VALIDITY and review.value == NOT_A_RISK
    }
    coders = {review.reviewer for review in human if review.field in AXIS_FIELDS}
    if dismissers and not coders - dismissers:
        return _dismissed(settled=())

    disagreements: list[Disagreement] = []
    settled: list[Disagreement] = []
    if dismissers:
        validity = Disagreement(
            field=ReviewField.VALIDITY,
            values_by_reviewer={
                reviewer: NOT_A_RISK if reviewer in dismissers else RISK
                for reviewer in sorted(dismissers | coders)
            },
        )
        if deciding_reviewer in dismissers:
            return _dismissed(settled=(validity,))
        if deciding_reviewer in coders:
            settled.append(validity)
        else:
            disagreements.append(validity)

    values: dict[ReviewField, str] = {}
    missing: set[ReviewField] = set()
    for field in sorted(AXIS_FIELDS):
        values_by_reviewer = {
            review.reviewer: review.value for review in human if review.field == field
        }
        distinct = set(values_by_reviewer.values())
        if not distinct:
            missing.add(field)
        elif len(distinct) == 1:
            values[field] = distinct.pop()
        else:
            disagreement = Disagreement(
                field=field,
                values_by_reviewer=dict(sorted(values_by_reviewer.items())),
            )
            if (
                deciding_reviewer is not None
                and deciding_reviewer in values_by_reviewer
            ):
                values[field] = values_by_reviewer[deciding_reviewer]
                settled.append(disagreement)
            else:
                disagreements.append(disagreement)

    return Verdict(
        reviewed=True,
        not_a_risk=False,
        coding=_coding(values) if values.keys() == AXIS_FIELDS else None,
        missing_fields=frozenset(missing),
        disagreements=tuple(disagreements),
        settled=tuple(settled),
    )


def _dismissed(*, settled: tuple[Disagreement, ...]) -> Verdict:
    return Verdict(
        reviewed=True,
        not_a_risk=True,
        coding=None,
        missing_fields=frozenset(),
        disagreements=(),
        settled=settled,
    )


def _coding(values: dict[ReviewField, str]) -> Coding:
    return Coding(
        entity=Entity(values[ReviewField.ENTITY]),
        intent=Intent(values[ReviewField.INTENT]),
        timing=Timing(values[ReviewField.TIMING]),
        subdomain=Subdomain(values[ReviewField.SUBDOMAIN]),
    )
