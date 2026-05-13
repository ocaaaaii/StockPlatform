"""
供應鏈圖譜核心 (SupplyChainGraph)
================================
基於 NetworkX 的有向圖：
    - 節點 (Node) = 公司，attributes 包含 name / industry / role / themes
    - 邊 (Edge)   = 供應關係，attributes 包含 relation / theme / note

「邊方向」採供應流向：A → B 代表 A 供應給 B (A 是 B 的上游)。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Iterable, Optional

import networkx as nx


# ---------------------------------------------------------------
# 資料類別
# ---------------------------------------------------------------
@dataclass
class CompanyNode:
    code: str
    name: str
    industry: str = ""
    role: str = ""
    themes: list[str] = None  # type: ignore[assignment]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["themes"] = self.themes or []
        return d


@dataclass
class ChainEdge:
    from_code: str
    to_code: str
    relation: str = "downstream"   # 'upstream' / 'downstream' / 'partner'
    theme: str = ""
    note: str = ""


# ---------------------------------------------------------------
# 圖譜
# ---------------------------------------------------------------
DEFAULT_JSON = Path(__file__).resolve().parent.parent / "data" / "supply_chain.json"


class SupplyChainGraph:
    """供應鏈圖譜封裝。"""

    def __init__(self) -> None:
        self.g: nx.DiGraph = nx.DiGraph()

    # ------------------------------------------------------------------
    # 載入
    # ------------------------------------------------------------------
    @classmethod
    def load_default(cls) -> "SupplyChainGraph":
        return cls.load_json(DEFAULT_JSON)

    @classmethod
    def load_json(cls, path: Path) -> "SupplyChainGraph":
        path = Path(path)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        sg = cls()
        # 節點
        for code, attrs in data.get("companies", {}).items():
            sg.add_company(CompanyNode(
                code=code,
                name=attrs.get("name", code),
                industry=attrs.get("industry", ""),
                role=attrs.get("role", ""),
                themes=list(attrs.get("themes", [])),
            ))
        # 邊
        for e in data.get("edges", []):
            sg.add_edge(ChainEdge(
                from_code=e["from"],
                to_code=e["to"],
                relation=e.get("relation", "downstream"),
                theme=e.get("theme", ""),
                note=e.get("note", ""),
            ))
        return sg

    # ------------------------------------------------------------------
    # 操作
    # ------------------------------------------------------------------
    def add_company(self, node: CompanyNode) -> None:
        self.g.add_node(
            node.code,
            name=node.name,
            industry=node.industry,
            role=node.role,
            themes=node.themes or [],
        )

    def add_edge(self, edge: ChainEdge) -> None:
        # 若節點不存在，先建一個空殼
        for c in (edge.from_code, edge.to_code):
            if c not in self.g:
                self.g.add_node(c, name=c, industry="", role="", themes=[])
        self.g.add_edge(
            edge.from_code, edge.to_code,
            relation=edge.relation,
            theme=edge.theme,
            note=edge.note,
        )

    # ------------------------------------------------------------------
    # 查詢
    # ------------------------------------------------------------------
    def node_count(self) -> int:
        return self.g.number_of_nodes()

    def edge_count(self) -> int:
        return self.g.number_of_edges()

    def companies(self) -> list[str]:
        return list(self.g.nodes())

    def info(self, code: str) -> Optional[dict[str, Any]]:
        if code not in self.g:
            return None
        return {"code": code, **dict(self.g.nodes[code])}

    def upstream(self, code: str, depth: int = 1) -> list[str]:
        """code 的上游 (供應商)：predecessors of `code`。"""
        if code not in self.g:
            return []
        if depth <= 1:
            return list(self.g.predecessors(code))
        # BFS 多層
        seen = set()
        frontier = {code}
        for _ in range(depth):
            nxt = set()
            for n in frontier:
                for p in self.g.predecessors(n):
                    if p not in seen and p != code:
                        nxt.add(p)
                        seen.add(p)
            frontier = nxt
            if not frontier:
                break
        return list(seen)

    def downstream(self, code: str, depth: int = 1) -> list[str]:
        """code 的下游 (客戶)：successors of `code`。"""
        if code not in self.g:
            return []
        if depth <= 1:
            return list(self.g.successors(code))
        seen = set()
        frontier = {code}
        for _ in range(depth):
            nxt = set()
            for n in frontier:
                for s in self.g.successors(n):
                    if s not in seen and s != code:
                        nxt.add(s)
                        seen.add(s)
            frontier = nxt
            if not frontier:
                break
        return list(seen)

    def neighbors(self, code: str, depth: int = 1) -> set[str]:
        """上下游聯集 (用於 highlight)。"""
        return set(self.upstream(code, depth)) | set(self.downstream(code, depth))

    def by_theme(self, theme: str) -> list[str]:
        """傳回 themes 命中該主題的所有公司代號。"""
        out: list[str] = []
        for code, attrs in self.g.nodes(data=True):
            themes = attrs.get("themes") or []
            if any(theme in t for t in themes):
                out.append(code)
        return out

    def all_themes(self) -> list[str]:
        themes: set[str] = set()
        for _, attrs in self.g.nodes(data=True):
            for t in (attrs.get("themes") or []):
                themes.add(t)
        # 加邊上的 theme 也算
        for _, _, attrs in self.g.edges(data=True):
            t = attrs.get("theme")
            if t:
                themes.add(t)
        return sorted(themes)

    # ------------------------------------------------------------------
    # 給視覺化用：節點座標 (spring layout)
    # ------------------------------------------------------------------
    def layout(self, seed: int = 42, k: Optional[float] = None) -> dict[str, tuple[float, float]]:
        """用 NetworkX 的 spring layout 算節點座標。"""
        pos = nx.spring_layout(self.g, seed=seed, k=k, iterations=80)
        return {n: (float(p[0]), float(p[1])) for n, p in pos.items()}

    def subgraph_around(self, code: str, depth: int = 1) -> "SupplyChainGraph":
        """擷取以 code 為中心、半徑 depth 的子圖。"""
        if code not in self.g:
            return SupplyChainGraph()
        nodes = {code} | set(self.upstream(code, depth)) | set(self.downstream(code, depth))
        sub = self.g.subgraph(nodes).copy()
        out = SupplyChainGraph()
        out.g = sub  # type: ignore[assignment]
        return out
