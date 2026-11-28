import pytest

from risk_repository.export.labels import (
    CausalAxis,
    causal_label,
    domain_label,
    subdomain_label,
)


class TestCausalLabel:
    @pytest.mark.parametrize(
        ("axis", "name", "expected"),
        [
            (CausalAxis.ENTITY, "AI", "2 - AI"),
            (CausalAxis.INTENT, "Other", "3 - Other"),
            (CausalAxis.TIMING, "Not coded", "4 - Not coded"),
        ],
    )
    def test_numbers_each_value(
        self, axis: CausalAxis, name: str, expected: str
    ) -> None:
        assert causal_label(axis, name) == expected

    def test_rejects_a_value_from_another_axis(self) -> None:
        with pytest.raises(ValueError, match="Intent"):
            causal_label(CausalAxis.INTENT, "AI")


class TestDomainLabel:
    def test_labels_a_domain(self) -> None:
        assert domain_label("6") == "6. Socioeconomic and Environmental"

    def test_publishes_no_domain_for_unclassified_risks(self) -> None:
        assert domain_label("X") is None

    def test_rejects_an_unknown_domain(self) -> None:
        with pytest.raises(ValueError, match="'8'"):
            domain_label("8")


class TestSubdomainLabel:
    def test_labels_a_subdomain(self) -> None:
        assert subdomain_label("6.5") == "6.5 > Governance failure"

    def test_publishes_not_elsewhere_classified_as_zero(self) -> None:
        assert subdomain_label("6.X") == "6.0 > Socioeconomic & Environmental"

    def test_rejects_a_subdomain_with_no_published_label(self) -> None:
        with pytest.raises(ValueError, match=r"'5\.X'"):
            subdomain_label("5.X")
