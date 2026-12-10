"""A tiny directed graph used by the build scheduler."""


class Graph:
    def __init__(self, edges=()):
        self._succ = {}
        for u, v in edges:
            self.add_edge(u, v)

    def add_node(self, node):
        self._succ.setdefault(node, set())

    def add_edge(self, u, v):
        """Add the dependency u -> v (u must come before v)."""
        self.add_node(u)
        self.add_node(v)
        self._succ[u].add(v)

    def nodes(self):
        """All nodes in insertion order."""
        return list(self._succ)

    def successors(self, node):
        """Direct successors of node (an unordered set copy)."""
        return set(self._succ[node])

    def has_edge(self, u, v):
        return u in self._succ and v in self._succ[u]

    def __len__(self):
        return len(self._succ)

    def __contains__(self, node):
        return node in self._succ
