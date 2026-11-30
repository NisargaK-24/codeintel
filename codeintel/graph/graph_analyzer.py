from typing import Any, Dict, List, Optional, Set, Tuple
import networkx as nx

from codeintel.graph.dependency_graph import DependencyGraph
from codeintel.models.graph import EdgeType, SymbolMetrics

PRIMITIVE_BUILTINS = {
    # Python builtins & standard primitives
    "len", "str", "int", "float", "bool", "list", "dict", "set", "tuple", "bytes",
    "print", "range", "enumerate", "zip", "max", "min", "any", "all", "sum", "sorted",
    "getattr", "setattr", "hasattr", "delattr", "isinstance", "issubclass", "callable",
    "type", "id", "hash", "repr", "iter", "next", "open", "round", "abs", "pow", "divmod",
    "map", "filter", "format", "vars", "dir", "help", "input", "super", "object",
    "pathlib.Path", "Path", "Exception", "ValueError", "TypeError", "KeyError", "RuntimeError",
    "AttributeError", "IndexError", "FileNotFoundError", "NotADirectoryError", "OSError",
    "append", "extend", "insert", "remove", "pop", "clear", "index", "count", "sort", "reverse",
    "keys", "values", "items", "get", "update", "split", "join", "strip", "replace",
    # JS / TS builtins
    "console.log", "console.error", "console.warn", "console.info", "Math.max", "Math.min",
    "Math.floor", "Math.round", "Math.ceil", "JSON.stringify", "JSON.parse", "Object.keys",
    "Object.values", "Object.entries", "Object.assign", "Array.isArray", "Promise.resolve",
    "Promise.all", "String", "Number", "Boolean", "Array", "Object", "Function", "Symbol",
    "require", "import", "setTimeout", "clearTimeout", "setInterval", "clearInterval", "push"
}


def is_builtin_symbol(name: str) -> bool:
    """Check if symbol represents a standard library language primitive or built-in function."""
    base = name.split(".")[-1].split(":")[-1]
    if "(" in base or ")" in base:
        return True
    return (
        base in PRIMITIVE_BUILTINS or
        name in PRIMITIVE_BUILTINS or
        any(name.endswith(f".{b}") for b in PRIMITIVE_BUILTINS)
    )


class GraphAnalyzer:
    """Analyzes call hierarchies, connectivity, fan-in/fan-out, and dependency paths."""

    def __init__(self, dep_graph: DependencyGraph):
        self.dep_graph = dep_graph
        self.nx_graph = dep_graph.nx_graph
        self._call_subgraph: Optional[nx.DiGraph] = None

    @property
    def call_subgraph(self) -> nx.DiGraph:
        """Cached subgraph consisting strictly of CALLS edges."""
        if self._call_subgraph is None:
            g = nx.DiGraph()
            for u, v, d in self.nx_graph.edges(data=True):
                if d.get("edge_type") == EdgeType.CALLS.value:
                    g.add_edge(u, v)
            # Ensure all graph nodes are present
            for node in self.nx_graph.nodes:
                if not g.has_node(node):
                    g.add_node(node)
            self._call_subgraph = g
        return self._call_subgraph

    def get_direct_callers(self, symbol: str) -> List[str]:
        """Find immediate callers (predecessors in call subgraph)."""
        if not self.call_subgraph.has_node(symbol):
            return []
        return list(self.call_subgraph.predecessors(symbol))

    def get_direct_callees(self, symbol: str) -> List[str]:
        """Find immediate callees (successors in call subgraph)."""
        if not self.call_subgraph.has_node(symbol):
            return []
        return list(self.call_subgraph.successors(symbol))

    def get_transitive_callers(self, symbol: str) -> Set[str]:
        """Find all upstream ancestors that directly or indirectly call this symbol."""
        if not self.call_subgraph.has_node(symbol):
            return set()
        try:
            return nx.ancestors(self.call_subgraph, symbol)
        except Exception:
            return set()

    def get_transitive_callees(self, symbol: str) -> Set[str]:
        """Find all downstream descendants that this symbol directly or indirectly calls."""
        if not self.call_subgraph.has_node(symbol):
            return set()
        try:
            return nx.descendants(self.call_subgraph, symbol)
        except Exception:
            return set()

    def get_fan_in(self, symbol: str) -> int:
        """Count incoming call edges."""
        if not self.call_subgraph.has_node(symbol):
            return 0
        return self.call_subgraph.in_degree(symbol)

    def get_fan_out(self, symbol: str) -> int:
        """Count outgoing call edges."""
        if not self.call_subgraph.has_node(symbol):
            return 0
        return self.call_subgraph.out_degree(symbol)

    def get_dependency_paths(self, source: str, target: str, max_paths: int = 5) -> List[List[str]]:
        """Find simple directed paths from source to target in call graph."""
        if not self.call_subgraph.has_node(source) or not self.call_subgraph.has_node(target):
            return []
        try:
            paths = []
            for path in nx.all_simple_paths(self.call_subgraph, source=source, target=target, cutoff=10):
                paths.append(path)
                if len(paths) >= max_paths:
                    break
            return paths
        except Exception:
            return []

    def detect_cycles(self) -> List[List[str]]:
        """Find circular call loops."""
        try:
            return list(nx.simple_cycles(self.call_subgraph))
        except Exception:
            return []

    def get_symbol_metrics(self, symbol: str) -> SymbolMetrics:
        """Gather complete structural metrics for a given symbol."""
        direct_callers = self.get_direct_callers(symbol)
        direct_callees = self.get_direct_callees(symbol)
        transitive_callers = self.get_transitive_callers(symbol)
        transitive_callees = self.get_transitive_callees(symbol)

        # Check if in cycle
        is_in_cycle = False
        for cycle in self.detect_cycles():
            if symbol in cycle:
                is_in_cycle = True
                break

        return SymbolMetrics(
            symbol=symbol,
            fan_in=len(direct_callers),
            fan_out=len(direct_callees),
            direct_callers=direct_callers,
            direct_callees=direct_callees,
            transitive_callers_count=len(transitive_callers),
            transitive_callees_count=len(transitive_callees),
            is_in_cycle=is_in_cycle
        )

    def render_ascii_tree(self, symbol: str, depth: int = 4, visited: Optional[Set[str]] = None) -> str:
        """Render a formatted ASCII representation of downstream callees."""
        if visited is None:
            visited = set()

        lines = [f"{symbol}()"]
        visited.add(symbol)

        def _build_tree(node: str, current_depth: int, prefix: str):
            if current_depth > depth:
                return
            callees = self.get_direct_callees(node)
            for idx, callee in enumerate(callees):
                is_last = (idx == len(callees) - 1)
                branch = "\\-- " if is_last else "+-- "
                next_prefix = prefix + ("    " if is_last else "|   ")

                if callee in visited:
                    lines.append(f"{prefix}{branch}{callee}() [recursion/cycle]")
                else:
                    lines.append(f"{prefix}{branch}{callee}()")
                    visited.add(callee)
                    _build_tree(callee, current_depth + 1, next_prefix)

        _build_tree(symbol, 1, "")
        return "\n".join(lines)

    def get_top_central_hubs(self, code_index: Optional[Any] = None, limit: int = 25) -> List[Dict[str, Any]]:
        """
        Identify top architectural central hubs in the project, filtering out
        standard language built-in primitives (len, str, max, etc.) to show meaningful code.
        """
        all_call_nodes = list(self.call_subgraph.nodes)
        symbols_map = getattr(code_index, "symbols", {}) if code_index else {}

        scored = []
        for sym in all_call_nodes:
            if is_builtin_symbol(sym):
                continue
            fan_in = self.get_fan_in(sym)
            if fan_in <= 0:
                continue
            fan_out = self.get_fan_out(sym)
            is_internal = sym in symbols_map
            sym_obj = symbols_map.get(sym)
            kind = getattr(getattr(sym_obj, "kind", None), "value", "function") if sym_obj else "function"
            file_path = getattr(sym_obj, "file_path", "") if sym_obj else ""
            line = getattr(sym_obj, "line_number", 1) if sym_obj else 1

            # Priority boost for internal project symbols defined in codebase
            score = fan_in * (3.0 if is_internal else 1.0)
            scored.append({
                "symbol": sym,
                "name": sym.split(".")[-1],
                "fan_in": fan_in,
                "fan_out": fan_out,
                "score": score,
                "is_internal": is_internal,
                "kind": kind,
                "file_path": file_path,
                "line_number": line
            })

        scored.sort(key=lambda x: (x["score"], x["fan_in"]), reverse=True)
        return scored[:limit]

    def get_visual_subgraph(self, code_index: Optional[Any] = None, max_nodes: int = 25) -> Dict[str, Any]:
        """
        Construct structured nodes and REAL directed edges for rich interactive visualization.
        """
        hubs = self.get_top_central_hubs(code_index=code_index, limit=max_nodes)
        hub_symbols = {h["symbol"] for h in hubs}

        # Build real directed edges between the top nodes
        edges = []
        for u in hub_symbols:
            for v in hub_symbols:
                if u != v and self.call_subgraph.has_edge(u, v):
                    edges.append({
                        "source": u,
                        "target": v,
                        "type": "calls"
                    })

        # Also collect direct caller/callee links if sparse
        if len(edges) < max(2, len(hubs) // 2) and hubs:
            for h in hubs[:10]:
                u = h["symbol"]
                for callee in self.get_direct_callees(u)[:3]:
                    if not is_builtin_symbol(callee) and callee in hub_symbols:
                        if not any(e["source"] == u and e["target"] == callee for e in edges):
                            edges.append({"source": u, "target": callee, "type": "calls"})

        # Module-level dependency edges
        module_nodes_map: Dict[str, int] = {}
        module_edges_map: Dict[Tuple[str, str], int] = {}
        imports = getattr(code_index, "imports", []) if code_index else []

        for imp in imports:
            src_fp = getattr(imp, "file_path", "").replace("\\", "/")
            parts = src_fp.split("/")
            src_mod = parts[1] if len(parts) > 1 and parts[0] in ("codeintel", "src", "lib") else parts[0]
            raw_tgt = getattr(imp, "module", "")
            tgt_parts = raw_tgt.split(".")
            tgt_mod = tgt_parts[1] if len(tgt_parts) > 1 and tgt_parts[0] in ("codeintel", "src", "lib") else (tgt_parts[0] if tgt_parts else "")

            if src_mod and tgt_mod and src_mod != tgt_mod and not is_builtin_symbol(tgt_mod):
                module_nodes_map[src_mod] = module_nodes_map.get(src_mod, 0) + 1
                module_nodes_map[tgt_mod] = module_nodes_map.get(tgt_mod, 0) + 1
                key = (src_mod, tgt_mod)
                module_edges_map[key] = module_edges_map.get(key, 0) + 1

        top_modules = sorted(module_nodes_map.keys(), key=lambda m: module_nodes_map[m], reverse=True)[:15]
        top_mod_set = set(top_modules)

        mod_nodes = [{"id": m, "name": m, "count": module_nodes_map[m]} for m in top_modules]
        mod_edges = [
            {"source": s, "target": t, "weight": cnt}
            for (s, t), cnt in module_edges_map.items()
            if s in top_mod_set and t in top_mod_set
        ]

        return {
            "nodes": hubs,
            "edges": edges,
            "module_nodes": mod_nodes,
            "module_edges": mod_edges
        }
