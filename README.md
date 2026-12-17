# openui-tkinter — OpenUI Lang on Python/Tkinter

OpenUI already renders in React, Vue, Svelte, Angular, SwiftUI, Jetpack
Compose, Flutter, HarmonyOS, Rails, Laravel, Phoenix, .NET and Rust — but
on Python it is **server-side only** (`openui-server`, FastAPI examples).
There is no way for a Python desktop app to draw a streamed OpenUI Lang
answer as native UI.

This is that renderer. It is pure Python on top of **Tkinter, which ships
with Python** — so an LLM answer can become a native desktop window with
zero installs, no browser, no Electron.

![Streaming dashboard rendered as native Tk widgets](assets/demo.png)

## Install & run

```bash
git clone <this-repo> && cd openui-tkinter
python3 examples/demo.py            # GUI: dashboard renders as it streams
python3 examples/demo.py --headless # same program, terminal snapshots
python3 -m unittest discover -s tests -v
```

No dependencies. Python 3.10+ with Tkinter (bundled with standard
python.org / most distro builds).

## Use it

```python
from openui_tk.render_tk import StreamingWindow

window = StreamingWindow(title="My agent")
for chunk in llm_stream:        # OpenUI Lang tokens as they arrive
    window.feed(chunk)          # partial input renders partial UI
window.mainloop()
```

Or headless, for tests and snapshots:

```python
from openui_tk import Program, parse, render_text, prompt

print(prompt())                 # system-prompt fragment for your model
tree = Program(parse(source), tool_provider=my_tools).root
print(render_text(tree))
```

## What is implemented

**Language** — assignment statements with forward references, positional
component calls, `$state` declarations, `Query`/`Mutation` through a host
`tool_provider` (defaults render immediately), `@Count/@Sum/@Avg/@Min/
@Max/@Round/@Filter/@Sort/@Each/@Set`, member access with column pluck
(`data.rows.title`), indexing, ternary, arithmetic/comparison/logic
operators, string concatenation, comments.

**Streaming** — `StreamingParser.feed()` accepts arbitrary chunks, repairs
an incomplete trailing statement (open string/brackets), and renders
not-yet-arrived references as placeholders instead of crashing. Every
prefix of a program is safe to render.

**Components (36)** — Stack (row/column), Card, CardHeader, TextContent,
Text, BoldText, InlineHeader, MarkDownRenderer, CodeBlock, Callout,
TextCallout, Separator, Badge, Progress, Image, Table/Col (native
Treeview), BarChart/LineChart/PieChart (native Canvas), Series, Tabs/
TabItem (Notebook), Accordion/AccordionItem, Steps/StepsItem, Carousel,
Modal, Form/FormControl, Input/Select/Checkbox/Slider bound two-way to
`$state`, Button running `@Set`/Mutation actions. Unknown components
degrade to a labelled box with their children — never a crash.

**Prompt generation** — `openui_tk.prompt()` emits the component library
as model instructions, like the official runtimes.

## Honest limits

- A focused subset of the full 82-component GenUI library; the core
  layout/content/data/form set is covered, exotic components fall back
  gracefully.
- `Image` renders an alt-text placeholder (no network fetch by design).
- Markdown support is headings/lists/bold, not full CommonMark.
- Re-render rebuilds the widget tree on state change; fine for answer
  sized UIs, not a virtual-DOM diff.

## Layout

```
openui_tk/parser.py      tokenizer, parser, evaluator, streaming parser
openui_tk/library.py     component registry + prompt generation
openui_tk/render_tk.py   native Tkinter widgets + StreamingWindow
openui_tk/render_text.py headless text snapshots (tests/CI)
examples/demo.py         streaming sales dashboard (GUI + headless)
tests/                   10 unit tests
```

MIT licensed.
