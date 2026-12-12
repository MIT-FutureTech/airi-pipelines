import csv
from pathlib import Path

import pytest

from risk_repository.merge.evidence import EvidenceItem
from risk_repository.merge.text import (
    AnswerKey,
    CleanedText,
    TextCheck,
    TextQuestion,
    clean_text,
    read_answers,
    repeats_name,
    says_more,
    strip_heading_code,
    strip_name_heading,
)

READABLE_ID = "Doe2025.01"
LONG_QUOTE = (
    "Attackers can slip instructions into documents that a model later reads, "
    "steering what it does without the user noticing."
)


def clean(
    name: str = "Prompt injection",
    description: str = "",
    supporting_quote: str = "",
    evidence: tuple[EvidenceItem, ...] = (),
    answers: dict[AnswerKey, bool] | None = None,
) -> CleanedText:
    return clean_text(
        source_readable_id=READABLE_ID,
        name=name,
        description=description,
        supporting_quote=supporting_quote,
        page=7,
        evidence=evidence,
        answers=answers or {},
    )


def question(check: TextCheck, text: str) -> TextQuestion:
    return TextQuestion(source_readable_id=READABLE_ID, check=check, text=text)


class TestStripHeadingCode:
    @pytest.mark.parametrize(
        "text",
        [
            "4. Sexual intercourse",
            "14. Sexual intercourse",
            "3.4 Sexual intercourse",
            "4.1.3 Sexual intercourse",
            "1.2. Sexual intercourse",
            "T11. Sexual intercourse",
            "AITech-7.1: Sexual intercourse",
            "AISubtech-11.1.2: Sexual intercourse",
            "OB-016: Sexual intercourse",
            "CT-DETR-2: Sexual intercourse",
            "T-RR-1: Sexual intercourse",
            "III/D/2. Sexual intercourse",
            "II/1. Sexual intercourse",
            "IV. Sexual intercourse",
            "Domain 6: Sexual intercourse",
            "#4 Sexual intercourse",
            "#4 (Sexual intercourse)",
            "  4.\nSexual intercourse ",
        ],
    )
    def test_strips_a_code(self, text: str) -> None:
        assert strip_heading_code(text) == "Sexual intercourse"

    @pytest.mark.parametrize(
        "text",
        [
            "1.5 million workers lost their jobs",
            "2024 elections",
            "3D printing of weapons",
            "Definition: a harm",
            "Article 5 of the Act",
            "(Sexual intercourse)",
            "4.",
        ],
    )
    def test_keeps_text_without_a_code(self, text: str) -> None:
        assert strip_heading_code(text) == text

    def test_keeps_later_lines(self) -> None:
        assert strip_heading_code("1. Harms\n- Privacy") == "Harms\n- Privacy"


class TestStripNameHeading:
    @pytest.mark.parametrize(
        ("text", "stripped"),
        [
            ("Privacy invasion: Robots record.", "Robots record."),
            ("Privacy Invasion (Section 7.2): Robots record.", "Robots record."),
            ("Privacy invasion. Robots record.", "Robots record."),
            ("Privacy invasion\nRobots record.", "Robots record."),
            ("Privacy Invasion The robots record.", "The robots record."),
            ("Privacy-invasion: Robots record.", "Robots record."),
        ],
    )
    def test_strips_a_heading(self, text: str, stripped: str) -> None:
        assert strip_name_heading(text, "Privacy Invasion") == stripped

    @pytest.mark.parametrize(
        "text",
        [
            "Privacy invasion happens when robots record what they see.",
            "Privacy Invasion Risks represent what robots record.",
            "Privacy Invasion (Section 7) examines what robots record.",
            "Privacy invasion",
            "Robots record what they see. Privacy invasion: a harm.",
        ],
    )
    def test_keeps_a_passage_without_one(self, text: str) -> None:
        assert strip_name_heading(text, "Privacy Invasion") == text


class TestRepeatsName:
    @pytest.mark.parametrize(
        "text",
        [
            "labour and markets.",
            "LABOUR AND MARKETS",
            "Markets",
            "Labour & markets",
        ],
    )
    def test_finds_a_repeat(self, text: str) -> None:
        assert repeats_name(text, "Labour and Markets")

    @pytest.mark.parametrize("text", ["Labour market disruption", "Markets labour"])
    def test_finds_text_that_says_more(self, text: str) -> None:
        assert not repeats_name(text, "Labour markets")


class TestSaysMore:
    def test_finds_a_quote_that_adds(self) -> None:
        assert says_more(LONG_QUOTE, "Hidden instructions in documents.")

    def test_rejects_a_short_quote(self) -> None:
        assert not says_more("Section 4: Prompt injection", "Hidden instructions.")

    def test_rejects_a_quote_holding_the_description(self) -> None:
        assert not says_more(LONG_QUOTE, "Attackers can slip instructions")

    def test_rejects_a_quote_the_description_holds(self) -> None:
        assert not says_more(LONG_QUOTE, f"{LONG_QUOTE} More detail.")

    def test_rejects_a_quote_that_differs_only_in_wording(self) -> None:
        reworded = LONG_QUOTE.replace("noticing", "knowing")

        assert not says_more(LONG_QUOTE, reworded)


class TestCleanName:
    def test_strips_a_code(self) -> None:
        assert clean(name="AITech-1.1: Prompt injection").name == "Prompt injection"

    def test_joins_lines(self) -> None:
        assert clean(name="Prompt\n injection").name == "Prompt injection"


class TestCleanDescription:
    def test_strips_a_code_and_capitalizes(self) -> None:
        cleaned = clean(description=f"2. {LONG_QUOTE.lower()}")

        assert cleaned.description == LONG_QUOTE[0] + LONG_QUOTE.lower()[1:]

    def test_leaves_long_text_as_written(self) -> None:
        assert clean(description=LONG_QUOTE).description == LONG_QUOTE

    def test_empties_a_description_that_repeats_the_name(self) -> None:
        assert clean(description="1. Prompt Injection").description == ""

    def test_strips_a_heading_that_repeats_the_name(self) -> None:
        cleaned = clean(description=f"Prompt injection: {LONG_QUOTE}")

        assert cleaned.description == LONG_QUOTE

    def test_falls_back_to_the_quote(self) -> None:
        assert clean(supporting_quote=LONG_QUOTE).description == LONG_QUOTE

    def test_falls_back_to_the_quote_past_a_repeat_of_the_name(self) -> None:
        cleaned = clean(description="Prompt injection", supporting_quote=LONG_QUOTE)

        assert cleaned.description == LONG_QUOTE

    def test_empties_a_quote_that_repeats_the_name(self) -> None:
        assert clean(supporting_quote="3. Prompt injection").description == ""


class TestShortDescription:
    def test_asks_whether_it_is_a_sentence(self) -> None:
        cleaned = clean(description="hidden instructions in documents.")

        assert cleaned.questions == (
            question(TextCheck.FULL_SENTENCE, "Hidden instructions in documents."),
        )

    def test_drops_the_period_without_an_answer(self) -> None:
        cleaned = clean(description="Hidden instructions in documents.")

        assert cleaned.description == "Hidden instructions in documents"

    def test_drops_trailing_commas(self) -> None:
        assert clean(description="explicit content,").description == "Explicit content"

    def test_joins_lines(self) -> None:
        assert clean(description="Explicit\ncontent").description == "Explicit content"

    def test_keeps_the_lines_of_a_long_description(self) -> None:
        description = f"{LONG_QUOTE}\n- A second point"

        assert clean(description=description).description == description

    def test_adds_a_period_to_a_sentence(self) -> None:
        sentence = question(TextCheck.FULL_SENTENCE, "Models obey hidden text")

        cleaned = clean(
            description="Models obey hidden text", answers={sentence.key: True}
        )

        assert cleaned.description == "Models obey hidden text."

    def test_matches_an_answer_despite_case_and_punctuation(self) -> None:
        sentence = question(TextCheck.FULL_SENTENCE, "Models obey hidden text.")

        cleaned = clean(
            description="models obey hidden text", answers={sentence.key: True}
        )

        assert cleaned.description == "Models obey hidden text."

    def test_ignores_an_answer_about_other_text(self) -> None:
        sentence = question(TextCheck.FULL_SENTENCE, "Models obey hidden text.")

        cleaned = clean(
            description="Models obey hidden prompts.", answers={sentence.key: True}
        )

        assert cleaned.description == "Models obey hidden prompts"


class TestQuote:
    def test_adds_a_quote_that_says_more_as_first_evidence(self) -> None:
        cleaned = clean(
            description="Hidden instructions in documents.",
            supporting_quote=f"4.2 {LONG_QUOTE}",
        )

        assert cleaned.quote == EvidenceItem(text="", page=7, quote=LONG_QUOTE)
        assert question(TextCheck.QUOTE_ADDS, LONG_QUOTE) in cleaned.questions

    def test_strips_a_heading_that_repeats_the_name(self) -> None:
        cleaned = clean(
            description="Hidden instructions in documents.",
            supporting_quote=f"Prompt injection (Section 4): {LONG_QUOTE}",
        )

        assert cleaned.quote == EvidenceItem(text="", page=7, quote=LONG_QUOTE)

    def test_drops_a_quote_a_person_rejected(self) -> None:
        adds = question(TextCheck.QUOTE_ADDS, LONG_QUOTE)

        cleaned = clean(
            description="Hidden instructions in documents.",
            supporting_quote=LONG_QUOTE,
            answers={adds.key: False},
        )

        assert cleaned.quote is None

    def test_drops_a_quote_that_is_only_a_label(self) -> None:
        cleaned = clean(description=LONG_QUOTE, supporting_quote="Injection attacks")

        assert cleaned.quote is None
        assert cleaned.questions == ()

    def test_does_not_repeat_the_quote_it_fell_back_to(self) -> None:
        assert clean(supporting_quote=LONG_QUOTE).quote is None

    def test_does_not_repeat_existing_evidence(self) -> None:
        cleaned = clean(
            description="Hidden instructions in documents.",
            supporting_quote=LONG_QUOTE,
            evidence=(EvidenceItem(text="", page=3, quote=f"As noted, {LONG_QUOTE}"),),
        )

        assert cleaned.quote is None


class TestReadAnswers:
    def write(self, path: Path, *rows: tuple[str, str, str]) -> Path:
        with path.open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["Source_ReadableId", "Name", "Check", "Text", "Answer"])
            for check, text, answer in rows:
                writer.writerow([READABLE_ID, "Prompt injection", check, text, answer])
        return path

    def test_reads_yes_and_no(self, tmp_path: Path) -> None:
        path = self.write(
            tmp_path / "answers.csv",
            ("full sentence", "Models obey hidden text.", "yes"),
            ("quote adds to description", LONG_QUOTE, " No "),
        )

        assert read_answers(path) == {
            question(TextCheck.FULL_SENTENCE, "Models obey hidden text.").key: True,
            question(TextCheck.QUOTE_ADDS, LONG_QUOTE).key: False,
        }

    def test_skips_blank_answers(self, tmp_path: Path) -> None:
        path = self.write(tmp_path / "answers.csv", ("full sentence", "Text", ""))

        assert read_answers(path) == {}

    def test_rejects_another_answer(self, tmp_path: Path) -> None:
        path = self.write(tmp_path / "answers.csv", ("full sentence", "Text", "maybe"))

        with pytest.raises(ValueError, match="'maybe' is not yes or no"):
            read_answers(path)
