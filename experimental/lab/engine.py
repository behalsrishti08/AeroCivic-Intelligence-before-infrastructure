"""Graph engine. Uses LangGraph (StateGraph) when importable; otherwise a minimal local engine with the same subset of the API
(add_node, add_edge, add_conditional_edges, compile, invoke). Which engine ran is always reported in the result (`engine`)."""
START, END = "__start__", "__end__"
try:
    from langgraph.graph import StateGraph as _LGStateGraph, START as _LG_START, END as _LG_END
    ENGINE = "langgraph"; START, END = _LG_START, _LG_END
except Exception:
    _LGStateGraph = None; ENGINE = "local-shim"

class _Compiled:
    def __init__(self, nodes, edges, cond, max_steps): self.n, self.e, self.c, self.max = nodes, edges, cond, max_steps
    def invoke(self, state):
        cur = self.e[START]; steps = 0
        while cur != END:
            steps += 1
            if steps > self.max: raise RuntimeError("graph step limit exceeded")
            upd = self.n[cur](state) or {}; state = {**state, **upd}
            cur = self.c[cur][1](state) if cur in self.c else self.e[cur]
        return state

class LocalStateGraph:
    def __init__(self, schema=None): self.nodes, self.edges, self.cond = {}, {}, {}
    def add_node(self, name, fn): self.nodes[name] = fn
    def add_edge(self, a, b): self.edges[a] = b
    def add_conditional_edges(self, a, fn, mapping=None): self.cond[a] = (mapping, fn)
    def compile(self, max_steps=50): return _Compiled(self.nodes, self.edges, self.cond, max_steps)

def new_graph(schema=None):
    return _LGStateGraph(schema or dict) if _LGStateGraph else LocalStateGraph()

def compile_graph(g, max_steps=50):
    """Compile with a hard step limit on either engine."""
    if _LGStateGraph is not None and not isinstance(g, LocalStateGraph):
        app = g.compile()
        class _W:
            def invoke(self, state): return app.invoke(state, {"recursion_limit": max_steps})
        return _W()
    return g.compile(max_steps=max_steps)

def info():
    """Which interpreter and graph engine this process is really using (shown in the UI footer/status)."""
    import sys
    try:
        from importlib.metadata import version; lv = version("langgraph")
    except Exception: lv = None
    return dict(engine=ENGINE, python=sys.version.split()[0], executable=sys.executable, langgraph_version=lv)
