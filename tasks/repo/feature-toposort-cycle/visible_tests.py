from graph import Graph
import toposort as ts


def test_cycle_raises_cycle_error():
    g = Graph([("a", "b"), ("b", "c"), ("c", "a")])
    try:
        ts.toposort(g)
    except ts.CycleError as exc:
        assert exc.cycle[0] == exc.cycle[-1]
    else:
        raise AssertionError("expected CycleError")


def test_smallest_ready_node_first():
    g = Graph([("b", "c"), ("a", "c")])
    g.add_node("d")
    assert ts.toposort(g) == ["a", "b", "c", "d"]
