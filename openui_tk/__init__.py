"""OpenUI Lang renderer for Python/Tkinter — native desktop, zero installs."""
from .library import COMPONENTS, prompt
from .parser import Action, Binding, Node, ParseError, Program, StreamingParser, parse
from .render_text import render_text

__all__ = [
    "Action", "Binding", "COMPONENTS", "Node", "ParseError", "Program",
    "StreamingParser", "parse", "prompt", "render_text",
]

__version__ = "0.1.0"
