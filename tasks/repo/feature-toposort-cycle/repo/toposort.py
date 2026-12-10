"""Topological ordering of a Graph (Kahn's algorithm)."""
from collections import deque


def in_degrees(graph):
    indeg = {n: 0 for n in graph.nodes()}
    for n in graph.nodes():
        for s in graph.successors(n):
            indeg[s] += 1
    return indeg


def toposort(graph):
    """Return the nodes of graph so that every edge u -> v has u before v."""
    indeg = in_degrees(graph)
    queue = deque(n for n in graph.nodes() if indeg[n] == 0)
    order = []
    while queue:
        node = queue.popleft()
        order.append(node)
        for s in graph.successors(node):
            indeg[s] -= 1
            if indeg[s] == 0:
                queue.append(s)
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
