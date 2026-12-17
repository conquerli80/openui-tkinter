"""Headless text rendering of a Node tree.

Used for tests, CI snapshots, and the terminal demo — the same tree the
Tkinter renderer draws as native widgets.
"""
from __future__ import annotations

from typing import Any

from .parser import Binding, Node


def _scalar(value: Any) -> str:
    if isinstance(value, Binding):
        return value.state
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def render_text(node: Any, indent: int = 0) -> str:
    pad = "  " * indent
    if node is None:
        return f"{pad}(empty)"
    if not isinstance(node, Node):
        return f"{pad}{_scalar(node)}"
    if node.name == "Table":
        return _render_table(node, indent)
    if node.name in ("BarChart", "LineChart", "PieChart"):
        return _render_chart(node, indent)
    scalars = [_scalar(a) for a in node.args if not isinstance(a, (Node, list))]
    head = node.name + (f"({', '.join(scalars)})" if scalars else "")
    lines = [pad + head]
    for child in node.children:
        lines.append(render_text(child, indent + 1))
    return "\n".join(lines)


def _render_table(node: Node, indent: int) -> str:
    pad = "  " * indent
    cols = [c for c in node.children if c.name == "Col"]
    headers = [str(c.args[0]) if c.args else "" for c in cols]
    columns = [c.args[1] if len(c.args) > 1 and isinstance(c.args[1], list) else [] for c in cols]
    rows = max((len(c) for c in columns), default=0)
    lines = [pad + "Table", pad + "  | " + " | ".join(headers)]
    for r in range(rows):
        cells = [_scalar(col[r]) if r < len(col) else "" for col in columns]
        lines.append(pad + "  | " + " | ".join(cells))
    return "\n".join(lines)


def _render_chart(node: Node, indent: int) -> str:
    pad = "  " * indent
    labels = node.args[0] if node.args and isinstance(node.args[0], list) else []
    lines = [pad + node.name]
    if node.name == "PieChart":
        values = node.args[1] if len(node.args) > 1 and isinstance(node.args[1], list) else []
        series = [("value", values)]
    else:
        series = [
            (str(s.args[0]) if s.args else "series",
             s.args[1] if len(s.args) > 1 and isinstance(s.args[1], list) else [])
            for s in node.children if s.name == "Series"
        ]
    for name, values in series:
        peak = max((abs(v) for v in values if isinstance(v, (int, float))), default=0) or 1
        lines.append(f"{pad}  {name}:")
        for i, value in enumerate(values):
            label = labels[i] if i < len(labels) else i
            bar = "█" * max(1, round(abs(value) / peak * 24)) if isinstance(value, (int, float)) else ""
            lines.append(f"{pad}    {label}: {bar} {_scalar(value)}")
    return "\n".join(lines)
