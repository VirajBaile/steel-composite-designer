"""Knowledge graph of the IRC codes the app designs to (IRC:22, IRC:SP:120, IRC:24, IRC:112, IRC:SP:143).

Nodes are codes, clauses, tables, figures, formulas, symbols and app modules; edges say how they relate (a clause
is part of another, cites or delegates to another, gives a formula, is used by a module). See docs/knowledge/README.md.

    from scd.knowledge import get_graph
    g = get_graph()
    g.for_module("uls_shear")                     # clauses behind a module
    g.resolve("IRC:24-2010 cl. 509.4.1.1")       # citation text -> node ids
"""
from .graph import KnowledgeGraph, get_graph

__all__ = ["KnowledgeGraph", "get_graph"]
