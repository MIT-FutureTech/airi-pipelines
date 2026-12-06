from pathlib import Path

from risk_repository.merge.plan import PlannedRisk
from risk_repository.merge.report import write_questions
from risk_repository.merge.text import TextCheck, TextQuestion, read_answers

SENTENCE = TextQuestion(
    source_readable_id="Doe2025.01",
    check=TextCheck.FULL_SENTENCE,
    text="Models obey hidden text.",
)
QUOTE = TextQuestion(
    source_readable_id="Doe2025.01",
    check=TextCheck.QUOTE_ADDS,
    text="A quote long enough to add to the description of the risk it supports.",
)
RISK = PlannedRisk(
    ev_id="75.01.00",
    parent_ev_id=None,
    quick_ref="Doe2025",
    source_readable_id="Doe2025.01",
    name="Prompt injection",
    description="Models obey hidden text",
    description_page=4,
    additional_evidence=(),
    is_leaf=True,
    coding=None,
    questions=(SENTENCE, QUOTE),
)


class TestWriteQuestions:
    def test_writes_answers_that_read_back(self, tmp_path: Path) -> None:
        path = tmp_path / "questions.csv"

        write_questions([RISK], {SENTENCE.key: True, QUOTE.key: False}, path)

        assert read_answers(path) == {SENTENCE.key: True, QUOTE.key: False}

    def test_leaves_unanswered_questions_blank(self, tmp_path: Path) -> None:
        path = tmp_path / "questions.csv"

        write_questions([RISK], {SENTENCE.key: True}, path)

        assert read_answers(path) == {SENTENCE.key: True}
        assert path.read_text().splitlines()[2].endswith(",")
