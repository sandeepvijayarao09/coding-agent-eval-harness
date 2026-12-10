from graph import Graph
import toposort as ts


def _assert_valid_cycle(graph, cycle):
    assert isinstance(cycle, list) and len(cycle) >= 2, cycle
    assert cycle[0] == cycle[-1], cycle
    body = cycle[:-1]
    assert len(set(body)) == len(body), cycle
    for u, v in zip(cycle, cycle[1:]):
        assert graph.has_edge(u, v), (u, v, cycle)


def _cycle_error(graph):
    try:
        ts.toposort(graph)
    except ts.CycleError as exc:
        return exc
    raise AssertionError("expected CycleError")


def test_order_examples():
    g = Graph([("c", "a")])
    g.add_node("b")
    assert ts.toposort(g) == ["b", "c", "a"]
    g2 = Graph([(3, 1), (2, 1), (5, 4), (1, 4)])
    assert ts.toposort(g2) == [2, 3, 1, 5, 4]


def test_order_respects_edges_and_is_deterministic():
    edges = [("w%02d" % i, "w%02d" % j) for i in range(30) for j in range(i + 1, 30) if (i * 7 + j) % 5 == 0]
    g = Graph(edges)
    order = ts.toposort(g)
    pos = {n: i for i, n in enumerate(order)}
    assert sorted(order) == sorted(g.nodes())
    assert all(pos[u] < pos[v] for u, v in edges)
    assert order == ts.toposort(Graph(reversed(edges)))


def test_cycle_error_is_value_error_with_valid_cycle():
    g = Graph([("x", "y"), ("y", "z"), ("z", "x"), ("start", "x")])
    exc = _cycle_error(g)
    assert isinstance(exc, ValueError)
    _assert_valid_cycle(g, exc.cycle)
    assert set(exc.cycle) == {"x", "y", "z"}


def test_self_loop():
    g = Graph([("a", "a"), ("b", "a")])
    assert ts.find_cycle(g) == ["a", "a"]
    assert _cycle_error(g).cycle == ["a", "a"]


def test_two_node_cycle():
    g = Graph([("p", "q"), ("q", "p")])
    cycle = ts.find_cycle(g)
    _assert_valid_cycle(g, cycle)
    assert len(cycle) == 3


def test_find_cycle_none_for_dag():
    assert ts.find_cycle(Graph([("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")])) is None
    assert ts.find_cycle(Graph()) is None


def test_cycle_downstream_of_dag_part():
    g = Graph([("a", "b"), ("b", "c"), ("c", "d"), ("d", "e"), ("e", "c"), ("a", "f")])
    exc = _cycle_error(g)
    _assert_valid_cycle(g, exc.cycle)
    assert set(exc.cycle) == {"c", "d", "e"}


def test_cycle_in_second_component():
    g = Graph([(1, 2), (2, 3), (10, 11), (11, 12), (12, 10), (12, 13)])
    cycle = ts.find_cycle(g)
    _assert_valid_cycle(g, cycle)
    assert set(cycle) == {10, 11, 12}


def test_large_graphs_without_recursion():
    n = 12000
    chain = Graph([(i, i + 1) for i in range(n)])
    assert ts.toposort(chain) == list(range(n + 1))
    ring = Graph([(i, (i + 1) % n) for i in range(n)])
    cycle = ts.find_cycle(ring)
    _assert_valid_cycle(ring, cycle)
    assert len(cycle) == n + 1


def test_levels_still_work():
    g = Graph([("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")])
    assert ts.levels(g) == [["a"], ["b", "c"], ["d"]]
