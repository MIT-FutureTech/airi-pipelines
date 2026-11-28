from collections.abc import Container, Iterable, Mapping

from pydantic import BaseModel

MAX_EV_ID_COMPONENT = 99


class TreeNode(BaseModel, frozen=True):
    """One risk or group in a paper's hierarchy, before excluded nodes are pruned.

    `order` sorts siblings: nodes are numbered in ascending order of it.
    """

    node_id: str
    parent_id: str | None
    order: tuple[int, ...]
    excluded: bool


class PlacedNode(BaseModel, frozen=True):
    """A surviving node and where it sits once excluded nodes are pruned.

    `path` numbers the node and its ancestors among their surviving siblings, from 1.
    """

    node_id: str
    parent_id: str | None
    path: tuple[int, ...]
    is_leaf: bool


def emptied_groups(nodes: Iterable[TreeNode], *, keep: Container[str]) -> set[str]:
    """The IDs of groups whose children are all excluded, except those in `keep`.

    A group counts as emptied when its children are excluded or emptied themselves.
    """
    listed = list(nodes)
    children: dict[str, list[str]] = {}
    for node in listed:
        if node.parent_id is not None:
            children.setdefault(node.parent_id, []).append(node.node_id)
    gone = {node.node_id for node in listed if node.excluded}
    emptied: set[str] = set()
    changed = True
    while changed:
        changed = False
        for node in listed:
            if (
                node.node_id in children
                and node.node_id not in gone
                and node.node_id not in keep
                and all(child in gone for child in children[node.node_id])
            ):
                gone.add(node.node_id)
                emptied.add(node.node_id)
                changed = True
    return emptied


def place_nodes(nodes: Iterable[TreeNode]) -> list[PlacedNode]:
    """Prune excluded nodes and number the survivors, in depth-first order.

    A pruned node's surviving children move up to its nearest surviving ancestor, and
    a node whose children were all pruned becomes a leaf.
    """
    by_id = {node.node_id: node for node in nodes}
    children: dict[str | None, list[TreeNode]] = {}
    for node in by_id.values():
        if not node.excluded:
            parent_id = _surviving_ancestor_id(node, by_id)
            children.setdefault(parent_id, []).append(node)
    for siblings in children.values():
        siblings.sort(key=lambda node: node.order)

    placed: list[PlacedNode] = []

    def visit(parent_id: str | None, parent_path: tuple[int, ...]) -> None:
        for position, node in enumerate(children.get(parent_id, []), start=1):
            path = (*parent_path, position)
            placed.append(
                PlacedNode(
                    node_id=node.node_id,
                    parent_id=parent_id,
                    path=path,
                    is_leaf=node.node_id not in children,
                )
            )
            visit(node.node_id, path)

    visit(None, ())
    return placed


def _surviving_ancestor_id(node: TreeNode, by_id: Mapping[str, TreeNode]) -> str | None:
    seen = {node.node_id}
    parent_id = node.parent_id
    while parent_id is not None:
        if parent_id in seen:
            raise ValueError(f"Risk hierarchy has a cycle through {parent_id}")
        seen.add(parent_id)
        parent = by_id[parent_id]
        if not parent.excluded:
            return parent_id
        parent_id = parent.parent_id
    return None


def ev_id(paper_id: int, path: tuple[int, ...]) -> str:
    """The production identifier for the node at `path` in the given paper.

    Depth-1 nodes keep production's `PP.CC.00` form, and every deeper level appends a
    component: `PP.CC.SS`, `PP.CC.SS.TT` and so on.
    """
    if not path:
        raise ValueError("A node's path must have at least one component")
    if max(path) > MAX_EV_ID_COMPONENT:
        raise ValueError(f"Path {path} has a component too large for two digits")
    components = [*path, 0] if len(path) == 1 else list(path)
    return ".".join(f"{number:02d}" for number in [paper_id, *components])
