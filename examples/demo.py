#!/usr/bin/env python3
"""Stream an OpenUI Lang dashboard into a native Tkinter window.

    python3 examples/demo.py            # GUI: watch it render as it streams
    python3 examples/demo.py --headless # terminal snapshots, no display needed
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openui_tk import StreamingParser, render_text  # noqa: E402

PROGRAM = """\
root = Stack([header, kpis, chartCard, tblCard, controls, note])
header = CardHeader("Sales dashboard", "Rendered by OpenUI Lang on Tkinter — no browser")
kpis = Stack([kpi1, kpi2, kpi3], "row")
kpi1 = Card([TextContent("Regions"), BoldText("" + @Count(regions))])
kpi2 = Card([TextContent("Total sales"), BoldText("" + @Sum(sales))])
kpi3 = Card([TextContent("Best region"), BoldText("North")])
chartCard = Card([InlineHeader("Sales by region"), chart])
chart = BarChart(regions, [Series("Sales", sales)])
tblCard = Card([InlineHeader("Detail"), tbl])
tbl = Table([Col("Region", regions), Col("Sales", sales, "number"), Col("Target", targets, "number")])
controls = Form([FormControl("Filter", Input($filter, "type to filter")), FormControl("Only above target", Checkbox($above, "yes")), applyBtn])
applyBtn = Button("Apply", @Set($applied, true))
note = $applied ? TextCallout("Filter applied — state round-tripped through Tk widgets") : TextContent("Toggle the checkbox, then press Apply.")
regions = ["North", "South", "East", "West"]
sales = [120, 75, 98, 64]
targets = [100, 100, 90, 80]
$filter = ""
$above = false
$applied = false
"""


def chunks(text: str, size: int = 90):
    for i in range(0, len(text), size):
        yield text[i:i + size]


def headless() -> None:
    parser = StreamingParser()
    for step, chunk in enumerate(chunks(PROGRAM), 1):
        tree = parser.feed(chunk)
        print(f"--- after chunk {step} ({len(parser.buffer)} chars) ---")
        print(render_text(tree))
    print("\n=== final ===")
    print(render_text(parser.finish()))


def gui() -> None:
    from openui_tk.render_tk import StreamingWindow

    window = StreamingWindow(title="OpenUI Lang → Tkinter (streaming)")
    for chunk in chunks(PROGRAM, 60):
        window.feed(chunk)
        window.root.update()
        time.sleep(0.12)
    window.mainloop()


if __name__ == "__main__":
    headless() if "--headless" in sys.argv else gui()
