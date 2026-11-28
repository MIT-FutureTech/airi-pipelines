import pytest

from risk_repository.merge.tree import (
    PlacedNode,
    TreeNode,
    emptied_groups,
    ev_id,
    place_nodes,
)


def node(
    node_id: str,
    parent_id: str | None,
    *order: int,
    excluded: bool = False,
) -> TreeNode:
    return TreeNode(
        node_id=node_id,
        parent_id=parent_id,
        order=order,
        excluded=excluded,
    )


def paths(placed: list[PlacedNode]) -> dict[str, tuple[int, ...]]:
    return {node.node_id: node.path for node in placed}


class TestEmptiedGroups:
    def test_finds_a_group_whose_children_are_all_excluded(self) -> None:
        nodes = [
            node("a", None, 1),
            node("a1", "a", 1, 1, excluded=True),
            node("a2", "a", 1, 2, excluded=True),
            node("b", None, 2),
            node("b1", "b", 2, 1, excluded=True),
            node("b2", "b", 2, 2),
        ]

        assert emptied_groups(nodes, keep=set()) == {"a"}

    def test_finds_a_group_emptied_by_its_own_emptied_groups(self) -> None:
        nodes = [
            node("a", None, 1),
            node("a1", "a", 1, 1),
            node("a11", "a1", 1, 1, 1, excluded=True),
            node("a2", "a", 1, 2, excluded=True),
        ]

        assert emptied_groups(nodes, keep=set()) == {"a", "a1"}

    def test_spares_a_group_it_is_told_to_keep(self) -> None:
        nodes = [
            node("a", None, 1),
            node("a1", "a", 1, 1),
            node("a11", "a1", 1, 1, 1, excluded=True),
        ]

        assert emptied_groups(nodes, keep={"a1"}) == set()

    def test_ignores_leaves(self) -> None:
        assert emptied_groups([node("a", None, 1)], keep=set()) == set()


class TestPlaceNodes:
    def test_numbers_nodes_depth_first(self) -> None:
        placed = place_nodes(
            [
                node("b", None, 2),
                node("a1", "a", 1, 1),
                node("a", None, 1),
                node("a2", "a", 1, 2),
            ]
        )

        assert placed == [
            PlacedNode(node_id="a", parent_id=None, path=(1,), is_leaf=False),
            PlacedNode(node_id="a1", parent_id="a", path=(1, 1), is_leaf=True),
            PlacedNode(node_id="a2", parent_id="a", path=(1, 2), is_leaf=True),
            PlacedNode(node_id="b", parent_id=None, path=(2,), is_leaf=True),
        ]

    def test_closes_the_gap_left_by_an_excluded_sibling(self) -> None:
        placed = place_nodes(
            [
                node("a", None, 1),
                node("b", None, 2, excluded=True),
                node("c", None, 3),
            ]
        )

        assert paths(placed) == {"a": (1,), "c": (2,)}

    def test_parent_of_only_excluded_children_becomes_a_leaf(self) -> None:
        placed = place_nodes(
            [
                node("a", None, 1),
                node("a1", "a", 1, 1, excluded=True),
            ]
        )

        assert placed == [
            PlacedNode(node_id="a", parent_id=None, path=(1,), is_leaf=True),
        ]

    def test_children_of_excluded_node_move_to_nearest_surviving_ancestor(
        self,
    ) -> None:
        placed = place_nodes(
            [
                node("a", None, 1),
                node("a1", "a", 1, 1),
                node("a2", "a", 1, 2, excluded=True),
                node("a2x", "a2", 1, 2, 1),
                node("a2y", "a2", 1, 2, 2),
            ]
        )

        assert [(node.node_id, node.parent_id, node.path) for node in placed] == [
            ("a", None, (1,)),
            ("a1", "a", (1, 1)),
            ("a2x", "a", (1, 2)),
            ("a2y", "a", (1, 3)),
        ]

    def test_children_of_excluded_root_become_roots(self) -> None:
        placed = place_nodes(
            [
                node("a", None, 1, excluded=True),
                node("a1", "a", 1, 1),
            ]
        )

        assert placed == [
            PlacedNode(node_id="a1", parent_id=None, path=(1,), is_leaf=True),
        ]

    def test_rejects_a_cycle(self) -> None:
        with pytest.raises(ValueError, match="cycle"):
            place_nodes(
                [
                    node("a", "b", 1, excluded=True),
                    node("b", "a", 2, excluded=True),
                    node("c", "a", 3),
                ]
            )


class TestEvId:
    @pytest.mark.parametrize(
        ("path", "expected"),
        [
            ((1,), "75.01.00"),
            ((1, 3), "75.01.03"),
            ((1, 3, 2), "75.01.03.02"),
            ((1, 3, 2, 1, 4), "75.01.03.02.01.04"),
        ],
    )
    def test_formats_each_depth(self, path: tuple[int, ...], expected: str) -> None:
        assert ev_id(75, path) == expected

    def test_pads_small_paper_ids(self) -> None:
        assert ev_id(7, (1, 2)) == "07.01.02"

    def test_does_not_truncate_large_paper_ids(self) -> None:
        assert ev_id(101, (1,)) == "101.01.00"

    def test_rejects_a_component_wider_than_two_digits(self) -> None:
        with pytest.raises(ValueError, match="two digits"):
            ev_id(75, (1, 100))
