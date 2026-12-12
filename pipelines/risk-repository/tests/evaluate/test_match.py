from risk_repository.evaluate.match import _category_names


class TestCategoryNames:
    def test_gives_a_top_level_risk_no_subcategory(self) -> None:
        assert _category_names(["Harms"]) == ("Harms", "(none)")

    def test_joins_everything_below_the_outermost_group(self) -> None:
        path = ["Harms", "Toxicity", "Slurs"]

        assert _category_names(path) == ("Harms", "Toxicity > Slurs")
