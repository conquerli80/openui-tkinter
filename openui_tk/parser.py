"""OpenUI Lang parser + evaluator (pure Python, zero dependencies).

Implements the core of the OpenUI Lang specification as documented at
openui.com: assignment statements (one per line, forward references
allowed), component calls with positional arguments, $state variables,
Query/Mutation data statements, @built-in functions, member access with
column pluck, ternary/binary/unary expressions, and tolerant streaming
parsing of partial programs.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


class ParseError(ValueError):
    pass


# --------------------------------------------------------------------------
# Tokenizer
# --------------------------------------------------------------------------
_TOKEN_RE = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<comment>//[^\n]*)
  | (?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
  | (?P<number>-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)
  | (?P<state>\$[A-Za-z_][A-Za-z0-9_]*)
  | (?P<builtin>@[A-Za-z_][A-Za-z0-9_]*)
  | (?P<ident>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op>==|!=|>=|<=|&&|\|\||[()\[\]{},:?.=<>+\-*/%!])
    """,
    re.VERBOSE,
)


@dataclass
class Token:
    kind: str
    value: str
    pos: int


def tokenize(src: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    while i < len(src):
        m = _TOKEN_RE.match(src, i)
        if not m:
            raise ParseError(f"unexpected character {src[i]!r} at {i}")
        i = m.end()
        kind = m.lastgroup
        if kind in ("ws", "comment"):
            continue
        tokens.append(Token(kind, m.group(), m.start()))
    tokens.append(Token("eof", "", len(src)))
    return tokens


def _unescape(s: str) -> str:
    body = s[1:-1]
    return (
        body.replace('\\"', '"')
        .replace("\\'", "'")
        .replace("\\n", "\n")
        .replace("\\t", "\t")
        .replace("\\\\", "\\")
    )


# --------------------------------------------------------------------------
# AST: plain tuples, e.g. ("call", "Stack", [args]), ("ref", "header")
# --------------------------------------------------------------------------
class Parser:
    def __init__(self, src: str):
        self.tokens = tokenize(src)
        self.i = 0

    def peek(self, ahead: int = 0) -> Token:
        return self.tokens[min(self.i + ahead, len(self.tokens) - 1)]

    def next(self) -> Token:
        tok = self.tokens[self.i]
        self.i += 1
        return tok

    def expect(self, value: str) -> Token:
        tok = self.next()
        if tok.value != value:
            raise ParseError(f"expected {value!r}, got {tok.value!r} at {tok.pos}")
        return tok

    def parse_program(self) -> dict[str, Any]:
        """Return {statement_name: expr_ast}. $state names keep the $."""
        stmts: dict[str, Any] = {}
        while self.peek().kind != "eof":
            name_tok = self.next()
            if name_tok.kind not in ("ident", "state"):
                raise ParseError(
                    f"expected statement name, got {name_tok.value!r} at {name_tok.pos}"
                )
            self.expect("=")
            stmts[name_tok.value] = self.parse_expr()
        return stmts

    # expression grammar, lowest precedence first
    def parse_expr(self) -> Any:
        return self.parse_ternary()

    def parse_ternary(self) -> Any:
        cond = self.parse_or()
        if self.peek().value == "?":
            self.next()
            yes = self.parse_expr()
            self.expect(":")
            no = self.parse_expr()
            return ("ternary", cond, yes, no)
        return cond

    def _binary(self, sub: Callable[[], Any], ops: set[str]) -> Any:
        left = sub()
        while self.peek().value in ops:
            op = self.next().value
            right = sub()
            left = ("bin", op, left, right)
        return left

    def parse_or(self) -> Any:
        return self._binary(self.parse_and, {"||"})

    def parse_and(self) -> Any:
        return self._binary(self.parse_cmp, {"&&"})

    def parse_cmp(self) -> Any:
        return self._binary(self.parse_add, {"==", "!=", ">", "<", ">=", "<="})

    def parse_add(self) -> Any:
        return self._binary(self.parse_mul, {"+", "-"})

    def parse_mul(self) -> Any:
        return self._binary(self.parse_unary, {"*", "/", "%"})

    def parse_unary(self) -> Any:
        if self.peek().value in ("-", "!"):
            op = self.next().value
            return ("un", op, self.parse_unary())
        return self.parse_postfix()

    def parse_postfix(self) -> Any:
        node = self.parse_primary()
        while True:
            if self.peek().value == ".":
                self.next()
                attr = self.next()
                if attr.kind != "ident":
                    raise ParseError(f"expected attribute after '.', got {attr.value!r}")
                node = ("attr", node, attr.value)
            elif self.peek().value == "[":
                self.next()
                idx = self.parse_expr()
                self.expect("]")
                node = ("index", node, idx)
            else:
                return node

    def parse_primary(self) -> Any:
        tok = self.next()
        if tok.kind == "string":
            return ("lit", _unescape(tok.value))
        if tok.kind == "number":
            return ("lit", float(tok.value) if "." in tok.value or "e" in tok.value.lower() else int(tok.value))
        if tok.kind == "state":
            return ("state", tok.value)
        if tok.kind == "builtin":
            self.expect("(")
            return ("builtin", tok.value[1:], self.parse_args())
        if tok.value == "(":
            node = self.parse_expr()
            self.expect(")")
            return node
        if tok.value == "[":
            items = []
            if self.peek().value != "]":
                items.append(self.parse_expr())
                while self.peek().value == ",":
                    self.next()
                    if self.peek().value == "]":
                        break
                    items.append(self.parse_expr())
            self.expect("]")
            return ("list", items)
        if tok.value == "{":
            pairs = []
            if self.peek().value != "}":
                pairs.append(self._parse_pair())
                while self.peek().value == ",":
                    self.next()
                    if self.peek().value == "}":
                        break
                    pairs.append(self._parse_pair())
            self.expect("}")
            return ("object", pairs)
        if tok.kind == "ident":
            if tok.value == "true":
                return ("lit", True)
            if tok.value == "false":
                return ("lit", False)
            if tok.value == "null":
                return ("lit", None)
            if self.peek().value == "(":
                self.next()
                return ("call", tok.value, self.parse_args())
            return ("ref", tok.value)
        raise ParseError(f"unexpected token {tok.value!r} at {tok.pos}")

    def _parse_pair(self) -> tuple[str, Any]:
        key = self.next()
        if key.kind == "string":
            name = _unescape(key.value)
        elif key.kind == "ident":
            name = key.value
        else:
            raise ParseError(f"expected object key, got {key.value!r}")
        self.expect(":")
        return name, self.parse_expr()

    def parse_args(self) -> list[Any]:
        args: list[Any] = []
        if self.peek().value != ")":
            args.append(self.parse_expr())
            while self.peek().value == ",":
                self.next()
                if self.peek().value == ")":
                    break
                args.append(self.parse_expr())
        self.expect(")")
        return args


def parse(src: str) -> dict[str, Any]:
    return Parser(src).parse_program()


# --------------------------------------------------------------------------
# Evaluated UI tree
# --------------------------------------------------------------------------
@dataclass
class Node:
    """A component instance: name + evaluated positional args."""

    name: str
    args: list[Any] = field(default_factory=list)

    @property
    def children(self) -> list["Node"]:
        out: list[Node] = []
        for arg in self.args:
            if isinstance(arg, Node):
                out.append(arg)
            elif isinstance(arg, list):
                out.extend(a for a in arg if isinstance(a, Node))
        return out

    def text_args(self) -> list[str]:
        return [a for a in self.args if isinstance(a, str)]


@dataclass
class Binding:
    """A live $state reference kept unevaluated for form controls."""

    state: str


@dataclass
class Action:
    """An @Set/@Run/@OpenUrl action a Button can invoke."""

    kind: str
    run: Callable[[], Any]


# Components whose first argument may be a $state binding.
_BINDING_COMPONENTS = {"Input", "Select", "Checkbox", "Slider", "Switch"}


class Program:
    """An evaluated OpenUI Lang program with reactive $state."""

    def __init__(
        self,
        statements: dict[str, Any],
        tool_provider: Optional[Callable[[str, dict], Any]] = None,
        strict: bool = False,
        on_state_change: Optional[Callable[[str, Any], None]] = None,
    ):
        self.statements = statements
        self.tool_provider = tool_provider
        self.strict = strict
        self.on_state_change = on_state_change
        self.state: dict[str, Any] = {}
        self._cache: dict[str, Any] = {}
        self._resolving: set[str] = set()
        for name, expr in statements.items():
            if name.startswith("$"):
                self.state[name] = self.eval(expr, {})

    # -- public ------------------------------------------------------------
    @property
    def root(self) -> Optional[Node]:
        if "root" not in self.statements:
            return None
        value = self._resolve("root")
        return value if isinstance(value, Node) else None

    def set_state(self, name: str, value: Any) -> None:
        if not name.startswith("$"):
            name = "$" + name
        self.state[name] = value
        self._cache.clear()
        if self.on_state_change:
            self.on_state_change(name, value)

    def get_state(self, name: str) -> Any:
        if not name.startswith("$"):
            name = "$" + name
        return self.state.get(name)

    # -- evaluation --------------------------------------------------------
    def _resolve(self, name: str) -> Any:
        if name in self._cache:
            return self._cache[name]
        if name not in self.statements:
            if self.strict:
                raise ParseError(f"unknown reference {name!r}")
            return Node("Placeholder", [name])  # not streamed in yet
        if name in self._resolving:
            return Node("Placeholder", [name])  # cycle guard
        self._resolving.add(name)
        try:
            value = self.eval(self.statements[name], {})
        finally:
            self._resolving.discard(name)
        self._cache[name] = value
        return value

    def eval(self, node: Any, locals_: dict[str, Any]) -> Any:
        kind = node[0]
        if kind == "lit":
            return node[1]
        if kind == "list":
            return [self.eval(item, locals_) for item in node[1]]
        if kind == "object":
            return {k: self.eval(v, locals_) for k, v in node[1]}
        if kind == "ref":
            if node[1] in locals_:
                return locals_[node[1]]
            return self._resolve(node[1])
        if kind == "state":
            return self.state.get(node[1])
        if kind == "attr":
            return self._attr(self.eval(node[1], locals_), node[2])
        if kind == "index":
            base = self.eval(node[1], locals_)
            idx = self.eval(node[2], locals_)
            try:
                return base[idx]
            except (TypeError, KeyError, IndexError):
                return None
        if kind == "un":
            value = self.eval(node[2], locals_)
            return -value if node[1] == "-" else (not value)
        if kind == "ternary":
            branch = node[2] if self.eval(node[1], locals_) else node[3]
            return self.eval(branch, locals_)
        if kind == "bin":
            return self._binary(node[1], node[2], node[3], locals_)
        if kind == "call":
            return self._call(node[1], node[2], locals_)
        if kind == "builtin":
            return self._builtin(node[1], node[2], locals_)
        raise ParseError(f"cannot evaluate {kind!r}")

    @staticmethod
    def _attr(base: Any, attr: str) -> Any:
        if isinstance(base, dict):
            return base.get(attr)
        if isinstance(base, list):  # column pluck: rows.title -> [..]
            return [item.get(attr) if isinstance(item, dict) else None for item in base]
        return None

    def _binary(self, op: str, left_ast: Any, right_ast: Any, locals_: dict) -> Any:
        if op == "&&":
            return bool(self.eval(left_ast, locals_)) and bool(self.eval(right_ast, locals_))
        if op == "||":
            return bool(self.eval(left_ast, locals_)) or bool(self.eval(right_ast, locals_))
        left = self.eval(left_ast, locals_)
        right = self.eval(right_ast, locals_)
        if op == "+":
            if isinstance(left, str) or isinstance(right, str):
                return f"{_fmt(left)}{_fmt(right)}"
            return (left or 0) + (right or 0)
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            return left / right if right else 0
        if op == "%":
            return left % right if right else 0
        if op == "==":
            return left == right
        if op == "!=":
            return left != right
        if op == ">":
            return left > right
        if op == "<":
            return left < right
        if op == ">=":
            return left >= right
        if op == "<=":
            return left <= right
        raise ParseError(f"unknown operator {op!r}")

    def _call(self, name: str, arg_asts: list[Any], locals_: dict) -> Any:
        if name in ("Query", "Mutation"):
            return self._data_call(name, arg_asts, locals_)
        args: list[Any] = []
        for idx, ast in enumerate(arg_asts):
            if idx == 0 and name in _BINDING_COMPONENTS and ast[0] == "state":
                args.append(Binding(ast[1]))
            else:
                args.append(self.eval(ast, locals_))
        return Node(name, args)

    def _data_call(self, name: str, arg_asts: list[Any], locals_: dict) -> Any:
        tool = self.eval(arg_asts[0], locals_) if arg_asts else ""
        params = self.eval(arg_asts[1], locals_) if len(arg_asts) > 1 else {}
        default = self.eval(arg_asts[2], locals_) if len(arg_asts) > 2 else None
        if name == "Mutation":
            def run() -> Any:
                if self.tool_provider:
                    return self.tool_provider(tool, params if isinstance(params, dict) else {})
                return default
            return Action("mutation", run)
        if self.tool_provider:
            try:
                result = self.tool_provider(tool, params if isinstance(params, dict) else {})
                return default if result is None else result
            except Exception:
                return default  # render the default, like the web runtime
        return default

    def _builtin(self, name: str, arg_asts: list[Any], locals_: dict) -> Any:
        if name == "Set" and arg_asts and arg_asts[0][0] == "state":
            state_name = arg_asts[0][1]
            value_ast = arg_asts[1] if len(arg_asts) > 1 else ("lit", None)
            return Action("set", lambda: self.set_state(state_name, self.eval(value_ast, locals_)))
        if name == "Each" and len(arg_asts) >= 3:
            items = self.eval(arg_asts[0], locals_) or []
            var = self.eval(arg_asts[1], locals_)
            return [self.eval(arg_asts[2], {**locals_, var: item}) for item in items]
        args = [self.eval(ast, locals_) for ast in arg_asts]
        if name == "Count":
            return len(args[0]) if isinstance(args[0], (list, str, dict)) else 0
        if name == "Sum":
            vals = args[0] if isinstance(args[0], list) else []
            return sum(v for v in vals if isinstance(v, (int, float)))
        if name == "Avg":
            vals = [v for v in (args[0] if isinstance(args[0], list) else []) if isinstance(v, (int, float))]
            return sum(vals) / len(vals) if vals else 0
        if name == "Min":
            vals = [v for v in (args[0] if isinstance(args[0], list) else []) if isinstance(v, (int, float))]
            return min(vals) if vals else 0
        if name == "Max":
            vals = [v for v in (args[0] if isinstance(args[0], list) else []) if isinstance(v, (int, float))]
            return max(vals) if vals else 0
        if name == "Round":
            decimals = int(args[1]) if len(args) > 1 else 0
            if isinstance(args[0], list):
                return [round(v, decimals) for v in args[0]]
            return round(args[0], decimals)
        if name == "Filter" and len(args) >= 4:
            rows = args[0] if isinstance(args[0], list) else []
            field_name, op, value = args[1], args[2], args[3]
            return [r for r in rows if isinstance(r, dict) and _compare(r.get(field_name), op, value)]
        if name == "Sort" and len(args) >= 2:
            rows = list(args[0]) if isinstance(args[0], list) else []
            field_name = args[1]
            return sorted(rows, key=lambda r: (r.get(field_name) is None, r.get(field_name)))
        if name in ("Run", "OpenUrl", "ToAssistant", "Reset"):
            return Action(name.lower(), lambda: args)
        return None  # unknown @function: degrade, never crash the render


def _compare(left: Any, op: str, right: Any) -> bool:
    try:
        return {
            "==": left == right, "!=": left != right, ">": left > right,
            "<": left < right, ">=": left >= right, "<=": left <= right,
            "contains": right in left if left is not None else False,
        }[op]
    except TypeError:
        return False


def _fmt(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


# --------------------------------------------------------------------------
# Streaming: feed chunks, always get the best tree available so far
# --------------------------------------------------------------------------
def _repair(src: str) -> str:
    """Auto-close an incomplete trailing statement (open string/brackets)."""
    stack: list[str] = []
    in_string: Optional[str] = None
    i = 0
    while i < len(src):
        ch = src[i]
        if in_string:
            if ch == "\\":
                i += 1
            elif ch == in_string:
                in_string = None
        elif ch in "\"'":
            in_string = ch
        elif ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            if stack:
                stack.pop()
        i += 1
    closers = {"(": ")", "[": "]", "{": "}"}
    return src + (in_string or "") + "".join(closers[c] for c in reversed(stack))


class StreamingParser:
    """Incremental parser: partial input renders partial UI, never raises."""

    def __init__(self, tool_provider: Optional[Callable[[str, dict], Any]] = None):
        self.buffer = ""
        self.tool_provider = tool_provider
        self.program: Optional[Program] = None

    def feed(self, chunk: str) -> Optional[Node]:
        self.buffer += chunk
        self.program = self._parse_tolerant(self.buffer)
        return self.program.root if self.program else None

    def finish(self) -> Optional[Node]:
        self.program = Program(parse(self.buffer), tool_provider=self.tool_provider)
        return self.program.root

    def _parse_tolerant(self, src: str) -> Optional[Program]:
        candidates = [src, _repair(src)]
        lines = src.split("\n")
        for cut in range(len(lines) - 1, 0, -1):
            candidates.append("\n".join(lines[:cut]))
            candidates.append(_repair("\n".join(lines[:cut])))
        for candidate in candidates:
            try:
                return Program(parse(candidate), tool_provider=self.tool_provider)
            except (ParseError, RecursionError):
                continue
        return None
