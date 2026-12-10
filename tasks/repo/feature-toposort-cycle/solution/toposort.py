"""Topological ordering of a Graph (Kahn's algorithm)."""
import heapq


class CycleError(ValueError):
    """Raised by toposort when the graph contains a cycle."""

    def __init__(self, cycle):
        super().__init__("cycle detected: " + " -> ".join(map(repr, cycle)))
        self.cycle = cycle


def in_degrees(graph):
    indeg = {n: 0 for n in graph.nodes()}
    for n in graph.nodes():
        for s in graph.successors(n):
            indeg[s] += 1
    return indeg


def find_cycle(graph):
    """Return one cycle [n0, ..., nk, n0] or None if the graph is acyclic."""
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {n: WHITE for n in graph.nodes()}
    for root in sorted(graph.nodes()):
        if color[root] != WHITE:
            continue
        color[root] = GRAY
        path = [root]
        pos = {root: 0}
        stack = [iter(sorted(graph.successors(root)))]
        while stack:
            for s in stack[-1]:
                if color[s] == GRAY:
                    return path[pos[s]:] + [s]
                if color[s] == WHITE:
                    color[s] = GRAY
                    pos[s] = len(path)
                    path.append(s)
                    stack.append(iter(sorted(graph.successors(s))))
                    break
            else:
                stack.pop()
                color[path.pop()] = BLACK
    return None


def toposort(graph):
    """Return the nodes of graph so that every edge u -> v has u before v."""
    indeg = in_degrees(graph)
    ready = [n for n in graph.nodes() if indeg[n] == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        node = heapq.heappop(ready)
        order.append(node)
        for s in graph.successors(node):
            indeg[s] -= 1
            if indeg[s] == 0:
                heapq.heappush(ready, s)
    if len(order) != len(graph):
        raise CycleError(find_cycle(graph))
    return order


def levels(graph):
    """Group nodes into stages that can run in parallel (longest-path layering)."""
    depth = {}
    for node in toposort(graph):
        depth.setdefault(node, 0)
        for s in graph.successors(node):
            depth[s] = max(depth.get(s, 0), depth[node] + 1)
    out = {}
    for node, d in depth.items():
        out.setdefault(d, []).append(node)
    return [sorted(out[d]) for d in sorted(out)]
