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

    `mode` is the review mode the verdict was taken from, or None if no human has
    reviewed the risk.
    """

    mode: ReviewMode | None
    not_a_risk: bool
    coding: Coding | None
    missing_fields: frozenset[ReviewField]
    disagreements: tuple[Disagreement, ...]


def human_verdict(reviews: Iterable[Review]) -> Verdict:
    """Combine one risk's human reviews into a single verdict.

    Anchored reviews take precedence over blind ones. Reviewers working in the same
    mode must agree; where they do not, the field is reported as a disagreement rather
    than resolved.
    """
    human = [review for review in reviews if review.is_human]
    mode = _preferred_mode(human)
    if mode is None:
        return Verdict(
            mode=None,
            not_a_risk=False,
            coding=None,
            missing_fields=frozenset(AXIS_FIELDS),
            disagreements=(),
        )
    chosen = [review for review in human if review.mode == mode]

    dismissers = {
        review.reviewer
        for review in chosen
        if review.field == ReviewField.VALIDITY and review.value == NOT_A_RISK
    }
    coders = {review.reviewer for review in chosen if review.field in AXIS_FIELDS}
    if dismissers and not coders - dismissers:
        return Verdict(
            mode=mode,
            not_a_risk=True,
            coding=None,
            missing_fields=frozenset(),
            disagreements=(),
        )

    disagreements: list[Disagreement] = []
    if dismissers:
        disagreements.append(
            Disagreement(
                field=ReviewField.VALIDITY,
                values_by_reviewer={
                    reviewer: NOT_A_RISK if reviewer in dismissers else RISK
                    for reviewer in sorted(dismissers | coders)
                },
            )
        )

    values: dict[ReviewField, str] = {}
    missing: set[ReviewField] = set()
    for field in sorted(AXIS_FIELDS):
        values_by_reviewer = {
            review.reviewer: review.value for review in chosen if review.field == field
        }
        distinct = set(values_by_reviewer.values())
        if not distinct:
            missing.add(field)
        elif len(distinct) == 1:
            values[field] = distinct.pop()
        else:
            disagreements.append(
                Disagreement(
                    field=field,
                    values_by_reviewer=dict(sorted(values_by_reviewer.items())),
                )
            )

    return Verdict(
        mode=mode,
        not_a_risk=False,
        coding=_coding(values) if values.keys() == AXIS_FIELDS else None,
        missing_fields=frozenset(missing),
        disagreements=tuple(disagreements),
    )


def _preferred_mode(reviews: Iterable[Review]) -> ReviewMode | None:
    modes = {review.mode for review in reviews}
    for mode in (ReviewMode.ANCHORED, ReviewMode.BLIND):
        if mode in modes:
            return mode
    return None


def _coding(values: dict[ReviewField, str]) -> Coding:
    return Coding(
        entity=Entity(values[ReviewField.ENTITY]),
        intent=Intent(values[ReviewField.INTENT]),
        timing=Timing(values[ReviewField.TIMING]),
        subdomain=Subdomain(values[ReviewField.SUBDOMAIN]),
    )
