"""Native Tkinter renderer: OpenUI Lang tree -> real desktop widgets.

Tkinter ships with Python, so an OpenUI answer can render as a native
desktop window with zero installs — the stack OpenUI does not cover yet
(its Python packages are server-side only).
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Optional

from .parser import Action, Binding, Node, Program, StreamingParser

_PALETTE = ["#e4572e", "#2e86ab", "#f6ae2d", "#33658a", "#55dde0", "#7fb069", "#bc4b51", "#5b8e7d"]


class TkRenderer:
    """Draws a Node tree into a Tk container; re-render on state change."""

    def __init__(self, parent: tk.Misc, program: Optional[Program] = None):
        self.parent = parent
        self.program = program
        self.frame = ttk.Frame(parent)
        self.frame.pack(fill="both", expand=True, padx=10, pady=10)
        self.widget_count = 0

    def render(self, node: Optional[Node]) -> None:
        for child in self.frame.winfo_children():
            child.destroy()
        self.widget_count = 0
        if node is not None:
            self._build(node, self.frame).pack(fill="both", expand=True)

    # -- helpers -----------------------------------------------------------
    def _count(self, widget: tk.Misc) -> tk.Misc:
        self.widget_count += 1
        return widget

    def _label(self, parent: tk.Misc, text: Any, **kw: Any) -> ttk.Label:
        return self._count(ttk.Label(parent, text=str(text), wraplength=640, **kw))  # type: ignore[return-value]

    def _children(self, node: Node, parent: tk.Misc, direction: str = "column") -> None:
        for child in node.children:
            widget = self._build(child, parent)
            if direction == "row":
                widget.pack(side="left", fill="both", expand=True, padx=4, pady=4)
            else:
                widget.pack(fill="x", anchor="w", pady=2)

    # -- main dispatch -----------------------------------------------------
    def _build(self, node: Node, parent: tk.Misc) -> tk.Misc:
        name, args = node.name, node.args
        handler = getattr(self, f"_w_{name}", None)
        if handler is not None:
            return handler(node, parent)
        # Unknown component: degrade to a labelled box, never crash.
        frame = ttk.LabelFrame(parent, text=name)
        self._count(frame)
        texts = node.text_args()
        if texts:
            self._label(frame, " · ".join(texts)).pack(anchor="w")
        self._children(node, frame)
        return frame

    # layout ---------------------------------------------------------------
    def _w_Stack(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.Frame(parent))
        direction = args_direction(node)
        self._children(node, frame, direction)  # type: ignore[arg-type]
        return frame

    def _w_Card(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.LabelFrame(parent, text="", padding=8))
        self._children(node, frame)  # type: ignore[arg-type]
        return frame

    def _w_CardHeader(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.Frame(parent))
        if node.args:
            self._label(frame, node.args[0], font=("TkDefaultFont", 14, "bold")).pack(anchor="w")  # type: ignore[arg-type]
        if len(node.args) > 1 and node.args[1]:
            self._label(frame, node.args[1], foreground="#666666").pack(anchor="w")  # type: ignore[arg-type]
        return frame

    def _w_Separator(self, node: Node, parent: tk.Misc) -> tk.Misc:
        return self._count(ttk.Separator(parent, orient="horizontal"))

    def _w_Tabs(self, node: Node, parent: tk.Misc) -> tk.Misc:
        notebook = self._count(ttk.Notebook(parent))
        for item in node.children:
            page = ttk.Frame(notebook, padding=8)
            label = str(item.args[0]) if item.args else "Tab"
            notebook.add(page, text=label)  # type: ignore[attr-defined]
            self._children(item, page)
        return notebook

    def _w_Accordion(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.Frame(parent))
        for item in node.children:
            self._build(item, frame).pack(fill="x", pady=2)  # type: ignore[arg-type]
        return frame

    def _w_AccordionItem(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.Frame(parent))
        body = ttk.Frame(frame, padding=6)
        title = str(node.args[0]) if node.args else "Section"
        toggle = ttk.Button(frame, text=f"▸ {title}")

        def flip() -> None:
            if body.winfo_ismapped():
                body.pack_forget()
                toggle.configure(text=f"▸ {title}")
            else:
                body.pack(fill="x")
                toggle.configure(text=f"▾ {title}")

        toggle.configure(command=flip)
        toggle.pack(fill="x")
        self._children(node, body)
        return frame

    def _w_Steps(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.Frame(parent))
        for i, item in enumerate(node.children, 1):
            title = str(item.args[0]) if item.args else ""
            text = f" — {item.args[1]}" if len(item.args) > 1 and item.args[1] else ""
            self._label(frame, f"{i}. {title}{text}").pack(anchor="w")  # type: ignore[arg-type]
        return frame

    def _w_Carousel(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.Frame(parent))
        pages = node.children
        holder = ttk.Frame(frame)
        holder.pack(fill="both", expand=True)
        state = {"i": 0}

        def show() -> None:
            for child in holder.winfo_children():
                child.destroy()
            if pages:
                self._build(pages[state["i"] % len(pages)], holder).pack(fill="both", expand=True)

        nav = ttk.Frame(frame)
        nav.pack()
        ttk.Button(nav, text="‹ Prev", command=lambda: (state.update(i=state["i"] - 1), show())).pack(side="left")
        ttk.Button(nav, text="Next ›", command=lambda: (state.update(i=state["i"] + 1), show())).pack(side="left")
        show()
        return frame

    def _w_Modal(self, node: Node, parent: tk.Misc) -> tk.Misc:
        title = str(node.args[0]) if node.args else "Details"

        def open_dialog() -> None:
            dialog = tk.Toplevel(parent)
            dialog.title(title)
            body = ttk.Frame(dialog, padding=12)
            body.pack(fill="both", expand=True)
            self._children(node, body)
            ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=6)

        return self._count(ttk.Button(parent, text=title, command=open_dialog))

    # content --------------------------------------------------------------
    def _text_widget(self, node: Node, parent: tk.Misc, **kw: Any) -> tk.Misc:
        text = node.args[0] if node.args else ""
        return self._label(parent, text, **kw)

    def _w_TextContent(self, node: Node, parent: tk.Misc) -> tk.Misc:
        return self._text_widget(node, parent)

    def _w_Text(self, node: Node, parent: tk.Misc) -> tk.Misc:
        return self._text_widget(node, parent)

    def _w_BoldText(self, node: Node, parent: tk.Misc) -> tk.Misc:
        return self._text_widget(node, parent, font=("TkDefaultFont", 11, "bold"))

    def _w_InlineHeader(self, node: Node, parent: tk.Misc) -> tk.Misc:
        return self._text_widget(node, parent, font=("TkDefaultFont", 12, "bold"))

    def _w_MarkDownRenderer(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.Frame(parent))
        for line in str(node.args[0] if node.args else "").splitlines():
            stripped = line.strip()
            if stripped.startswith("## "):
                self._label(frame, stripped[3:], font=("TkDefaultFont", 12, "bold")).pack(anchor="w")  # type: ignore[arg-type]
            elif stripped.startswith("# "):
                self._label(frame, stripped[2:], font=("TkDefaultFont", 14, "bold")).pack(anchor="w")  # type: ignore[arg-type]
            elif stripped.startswith(("- ", "* ")):
                self._label(frame, "• " + stripped[2:].replace("**", "")).pack(anchor="w")  # type: ignore[arg-type]
            elif stripped:
                self._label(frame, stripped.replace("**", "")).pack(anchor="w")  # type: ignore[arg-type]
        return frame

    def _w_CodeBlock(self, node: Node, parent: tk.Misc) -> tk.Misc:
        code = str(node.args[0]) if node.args else ""
        widget = self._count(tk.Text(parent, height=min(12, code.count("\n") + 1),
                                      font=("TkFixedFont", 10), wrap="none"))
        widget.insert("1.0", code)  # type: ignore[attr-defined]
        widget.configure(state="disabled")  # type: ignore[attr-defined]
        return widget

    def _w_Callout(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(tk.Frame(parent, bg="#fff3e0", bd=1, relief="solid"))
        if node.args:
            tk.Label(frame, text=str(node.args[0]), bg="#fff3e0",
                     font=("TkDefaultFont", 11, "bold")).pack(anchor="w", padx=8, pady=(6, 0))
        if len(node.args) > 1:
            tk.Label(frame, text=str(node.args[1]), bg="#fff3e0", wraplength=620,
                     justify="left").pack(anchor="w", padx=8, pady=(0, 6))
        return frame

    def _w_TextCallout(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(tk.Frame(parent, bg="#e8f4fd", bd=1, relief="solid"))
        tk.Label(frame, text=str(node.args[0]) if node.args else "", bg="#e8f4fd",
                 wraplength=620, justify="left").pack(anchor="w", padx=8, pady=6)
        return frame

    def _w_Badge(self, node: Node, parent: tk.Misc) -> tk.Misc:
        return self._count(tk.Label(parent, text=f" {node.args[0] if node.args else ''} ",
                                     bg="#2e86ab", fg="white"))

    def _w_Progress(self, node: Node, parent: tk.Misc) -> tk.Misc:
        value = float(node.args[0]) if node.args and isinstance(node.args[0], (int, float)) else 0
        maximum = float(node.args[1]) if len(node.args) > 1 and isinstance(node.args[1], (int, float)) else 100
        bar = self._count(ttk.Progressbar(parent, maximum=maximum, value=value))
        return bar

    def _w_Image(self, node: Node, parent: tk.Misc) -> tk.Misc:
        alt = node.args[1] if len(node.args) > 1 else (node.args[0] if node.args else "image")
        return self._label(parent, f"🖼 {alt}", foreground="#888888")

    def _w_Placeholder(self, node: Node, parent: tk.Misc) -> tk.Misc:
        name = node.args[0] if node.args else "…"
        return self._label(parent, f"⏳ {name} streaming…", foreground="#aaaaaa")

    # data -----------------------------------------------------------------
    def _w_Table(self, node: Node, parent: tk.Misc) -> tk.Misc:
        cols = [c for c in node.children if c.name == "Col"]
        headers = [str(c.args[0]) if c.args else "" for c in cols]
        columns = [c.args[1] if len(c.args) > 1 and isinstance(c.args[1], list) else [] for c in cols]
        rows = max((len(c) for c in columns), default=0)
        tree = self._count(ttk.Treeview(parent, columns=headers, show="headings",
                                         height=max(1, min(rows, 12))))
        for header in headers:
            tree.heading(header, text=header)  # type: ignore[attr-defined]
            tree.column(header, width=140, anchor="w")  # type: ignore[attr-defined]
        for r in range(rows):
            tree.insert("", "end", values=[  # type: ignore[attr-defined]
                col[r] if r < len(col) else "" for col in columns
            ])
        return tree

    def _chart_canvas(self, parent: tk.Misc) -> tk.Canvas:
        canvas = tk.Canvas(parent, width=560, height=240, bg="white",
                           highlightthickness=1, highlightbackground="#dddddd")
        self._count(canvas)
        return canvas

    @staticmethod
    def _series(node: Node) -> list[tuple[str, list[float]]]:
        out = []
        for s in node.children:
            if s.name == "Series" and len(s.args) > 1 and isinstance(s.args[1], list):
                out.append((str(s.args[0]), [float(v) for v in s.args[1]
                                              if isinstance(v, (int, float))]))
        return out

    def _w_BarChart(self, node: Node, parent: tk.Misc) -> tk.Misc:
        canvas = self._chart_canvas(parent)
        labels = node.args[0] if node.args and isinstance(node.args[0], list) else []
        series = self._series(node)
        values = series[0][1] if series else []
        if values:
            peak = max(values) or 1
            slot = 520 / len(values)
            for i, value in enumerate(values):
                x0 = 20 + i * slot
                height = value / peak * 180
                canvas.create_rectangle(x0, 210 - height, x0 + slot * 0.65, 210,
                                        fill=_PALETTE[i % len(_PALETTE)], outline="")
                canvas.create_text(x0 + slot * 0.32, 200 - height, text=_num(value))
                canvas.create_text(x0 + slot * 0.32, 224,
                                   text=str(labels[i]) if i < len(labels) else i)
        return canvas

    def _w_LineChart(self, node: Node, parent: tk.Misc) -> tk.Misc:
        canvas = self._chart_canvas(parent)
        labels = node.args[0] if node.args and isinstance(node.args[0], list) else []
        for si, (name, values) in enumerate(self._series(node)):
            if len(values) < 2:
                continue
            peak, floor = max(values), min(values)
            span = (peak - floor) or 1
            points: list[float] = []
            for i, value in enumerate(values):
                x = 30 + i * (500 / (len(values) - 1))
                y = 205 - (value - floor) / span * 175
                points.extend([x, y])
                canvas.create_oval(x - 3, y - 3, x + 3, y + 3,
                                   fill=_PALETTE[si % len(_PALETTE)], outline="")
                if i < len(labels):
                    canvas.create_text(x, 224, text=str(labels[i]))
            canvas.create_line(*points, fill=_PALETTE[si % len(_PALETTE)], width=2)
            canvas.create_text(34, 14 + si * 16, anchor="w", text=name,
                               fill=_PALETTE[si % len(_PALETTE)])
        return canvas

    def _w_PieChart(self, node: Node, parent: tk.Misc) -> tk.Misc:
        canvas = self._chart_canvas(parent)
        labels = node.args[0] if node.args and isinstance(node.args[0], list) else []
        values = [float(v) for v in (node.args[1] if len(node.args) > 1 and isinstance(node.args[1], list) else [])
                  if isinstance(v, (int, float))]
        total = sum(values) or 1
        start = 90.0
        for i, value in enumerate(values):
            extent = -360 * value / total
            canvas.create_arc(30, 20, 230, 220, start=start, extent=extent,
                              fill=_PALETTE[i % len(_PALETTE)], outline="white")
            label = labels[i] if i < len(labels) else i
            canvas.create_rectangle(260, 30 + i * 22, 276, 46 + i * 22,
                                    fill=_PALETTE[i % len(_PALETTE)], outline="")
            canvas.create_text(284, 38 + i * 22, anchor="w",
                               text=f"{label}: {_num(value)} ({value / total:.0%})")
            start += extent
        return canvas

    # forms ----------------------------------------------------------------
    def _w_Form(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.Frame(parent))
        self._children(node, frame)  # type: ignore[arg-type]
        return frame

    def _w_FormControl(self, node: Node, parent: tk.Misc) -> tk.Misc:
        frame = self._count(ttk.Frame(parent))
        if node.args and isinstance(node.args[0], str):
            self._label(frame, node.args[0]).pack(side="left", padx=(0, 8))  # type: ignore[arg-type]
        for child in node.children:
            self._build(child, frame).pack(side="left", fill="x", expand=True)  # type: ignore[arg-type]
        return frame

    def _bound_var(self, node: Node) -> tuple[Optional[Binding], Any]:
        binding = node.args[0] if node.args and isinstance(node.args[0], Binding) else None
        current = self.program.get_state(binding.state) if binding and self.program else None
        return binding, current

    def _w_Input(self, node: Node, parent: tk.Misc) -> tk.Misc:
        binding, current = self._bound_var(node)
        var = tk.StringVar(value="" if current is None else str(current))
        entry = self._count(ttk.Entry(parent, textvariable=var))
        if binding and self.program:
            var.trace_add("write", lambda *_: self.program.set_state(binding.state, var.get()))  # type: ignore[union-attr]
        return entry

    def _w_Select(self, node: Node, parent: tk.Misc) -> tk.Misc:
        binding, current = self._bound_var(node)
        options = [str(o) for o in (node.args[1] if len(node.args) > 1 and isinstance(node.args[1], list) else [])]
        var = tk.StringVar(value=str(current) if current is not None else (options[0] if options else ""))
        combo = self._count(ttk.Combobox(parent, textvariable=var, values=options, state="readonly"))
        if binding and self.program:
            combo.bind("<<ComboboxSelected>>",  # type: ignore[attr-defined]
                       lambda _e: self.program.set_state(binding.state, var.get()))  # type: ignore[union-attr]
        return combo

    def _w_Checkbox(self, node: Node, parent: tk.Misc) -> tk.Misc:
        binding, current = self._bound_var(node)
        label = str(node.args[1]) if len(node.args) > 1 else ""
        var = tk.BooleanVar(value=bool(current))
        check = self._count(ttk.Checkbutton(parent, text=label, variable=var))
        if binding and self.program:
            var.trace_add("write", lambda *_: self.program.set_state(binding.state, var.get()))  # type: ignore[union-attr]
        return check

    def _w_Slider(self, node: Node, parent: tk.Misc) -> tk.Misc:
        binding, current = self._bound_var(node)
        low = float(node.args[1]) if len(node.args) > 1 and isinstance(node.args[1], (int, float)) else 0
        high = float(node.args[2]) if len(node.args) > 2 and isinstance(node.args[2], (int, float)) else 100
        var = tk.DoubleVar(value=float(current) if isinstance(current, (int, float)) else low)
        scale = self._count(ttk.Scale(parent, from_=low, to=high, variable=var))
        if binding and self.program:
            var.trace_add("write", lambda *_: self.program.set_state(binding.state, round(var.get(), 2)))  # type: ignore[union-attr]
        return scale

    def _w_Button(self, node: Node, parent: tk.Misc) -> tk.Misc:
        label = str(node.args[0]) if node.args else "Button"
        action = node.args[1] if len(node.args) > 1 else None

        def click() -> None:
            if isinstance(action, Action):
                action.run()
                if self.program is not None:
                    self.render(self.program.root)

        return self._count(ttk.Button(parent, text=label, command=click))


def args_direction(node: Node) -> str:
    for arg in node.args:
        if isinstance(arg, str) and arg in ("row", "column"):
            return arg
    return "column"


def _num(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


class StreamingWindow:
    """A window that re-renders as OpenUI Lang chunks stream in."""

    def __init__(self, title: str = "OpenUI on Tkinter",
                 tool_provider: Optional[Callable[[str, dict], Any]] = None):
        self.root = tk.Tk()
        self.root.title(title)
        self.root.geometry("760x860")
        self.parser = StreamingParser(tool_provider=tool_provider)
        self.renderer = TkRenderer(self.root)

    def feed(self, chunk: str) -> None:
        tree = self.parser.feed(chunk)
        self.renderer.program = self.parser.program
        self.renderer.render(tree)
        self.root.update_idletasks()

    def mainloop(self) -> None:
        self.root.mainloop()
