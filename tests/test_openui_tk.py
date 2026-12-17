import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openui_tk import Program, StreamingParser, parse, prompt, render_text  # noqa: E402


def program(src, **kw):
    return Program(parse(src), **kw)


class ParserTests(unittest.TestCase):
    def test_forward_references_and_root(self):
        tree = program('root = Stack([header])\nheader = CardHeader("Hi", "sub")').root
        self.assertEqual(tree.name, "Stack")
        self.assertEqual(tree.children[0].args, ["Hi", "sub"])

    def test_table_column_pluck(self):
        src = """
        root = Stack([tbl])
        data = Query("list_tickets", {}, {rows: [{title: "A", status: "open"}, {title: "B", status: "done"}]})
        tbl = Table([Col("Title", data.rows.title), Col("Status", data.rows.status)])
        """
        text = render_text(program(src).root)
        self.assertIn("| Title | Status", text)
        self.assertIn("| A | open", text)
        self.assertIn("| B | done", text)

    def test_query_uses_tool_provider(self):
        src = 'root = TextContent("" + data.total)\ndata = Query("stats", {}, {total: 0})'
        tree = program(src, tool_provider=lambda tool, params: {"total": 42}).root
        self.assertEqual(tree.args, ["42"])

    def test_builtins_and_expressions(self):
        src = """
        root = Stack([a, b, c])
        a = TextContent("" + @Count([1, 2, 3]))
        b = TextContent("" + @Sum([10, 20, 12]))
        c = TextContent(@Filter(rows, "status", "==", "open").title[0])
        rows = [{title: "x", status: "done"}, {title: "y", status: "open"}]
        """
        text = render_text(program(src).root)
        self.assertIn("TextContent(3)", text)
        self.assertIn("TextContent(42)", text)
        self.assertIn("TextContent(y)", text)

    def test_state_ternary_and_set_action(self):
        src = """
        root = Stack([msg, btn])
        msg = $on ? TextContent("ON") : TextContent("OFF")
        btn = Button("Toggle", @Set($on, true))
        $on = false
        """
        prog = program(src)
        self.assertIn("OFF", render_text(prog.root))
        button = prog.root.children[1]
        button.args[1].run()
        self.assertTrue(prog.get_state("$on"))
        self.assertIn("ON", render_text(prog.root))

    def test_each(self):
        src = 'root = Stack(@Each(["a", "b"], "item", TextContent(item)))'
        text = render_text(program(src).root)
        self.assertIn("TextContent(a)", text)
        self.assertIn("TextContent(b)", text)

    def test_unknown_component_degrades(self):
        tree = program('root = Stack([FancyWidget("hello")])').root
        self.assertIn("FancyWidget(hello)", render_text(tree))

    def test_prompt_lists_components(self):
        text = prompt()
        for name in ("Stack", "Table", "BarChart", "FormControl", "Button"):
            self.assertIn(name, text)


class StreamingTests(unittest.TestCase):
    PROGRAM = (
        'root = Stack([header, tbl])\n'
        'header = CardHeader("Tickets")\n'
        'tbl = Table([Col("Title", ["A", "B"])])\n'
    )

    def test_partial_input_renders_partial_ui(self):
        parser = StreamingParser()
        tree = parser.feed('root = Stack([header, tbl])\nheader = CardHeader("Tick')
        self.assertIsNotNone(tree)
        self.assertEqual(tree.name, "Stack")  # tbl is a placeholder, header repaired

    def test_every_prefix_is_safe(self):
        parser = StreamingParser()
        for i in range(0, len(self.PROGRAM), 7):
            parser.feed(self.PROGRAM[i:i + 7])  # must never raise
        final = parser.finish()
        text = render_text(final)
        self.assertIn("Tickets", text)
        self.assertIn("| A", text)


if __name__ == "__main__":
    unittest.main()
