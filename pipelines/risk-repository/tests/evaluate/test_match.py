from risk_repository.evaluate.match import _category_names, _pipeline_path

from ..helpers import extracted


class TestCategoryNames:
    def test_gives_a_top_level_risk_no_subcategory(self) -> None:
        assert _category_names(["Harms"]) == ("Harms", "(none)")

    def test_joins_everything_below_the_outermost_group(self) -> None:
        path = ["Harms", "Toxicity", "Slurs"]

        assert _category_names(path) == ("Harms", "Toxicity > Slurs")


class TestPipelinePath:
    def test_lists_names_from_the_top_of_the_tree_down(self) -> None:
        risks = [
            extracted("Harms", parent=None),
            extracted("Slurs", parent="Toxicity"),
            extracted("Toxicity", parent="Harms"),
        ]

        path = _pipeline_path(1, risks, [None, 2, 0])

        assert path == ["Harms", "Toxicity", "Slurs"]
