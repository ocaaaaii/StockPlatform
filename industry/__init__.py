"""產業關聯模組 - Phase 3

用法:
    from industry import SupplyChainGraph
    g = SupplyChainGraph.load_default()
    g.upstream("NVDA")          # 上游
    g.downstream("2330")        # 下游
    g.by_theme("AI 伺服器")     # 該題材的所有節點
"""
from .graph import SupplyChainGraph, CompanyNode, ChainEdge

__all__ = ["SupplyChainGraph", "CompanyNode", "ChainEdge"]
