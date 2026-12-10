"""A small reader for KiCad's s-expression files (``.kicad_pcb``, any version).

``parse(text)`` returns nested Python lists: ``(a b (c "d"))`` becomes
``["a", "b", ["c", "d"]]``. Quoted strings and bare atoms both come back as
``str``; KiCad's ``|...|`` blocks (the base64 data of embedded files) come
back as one string with the bars stripped and whitespace removed.
"""

from __future__ import annotations

from typing import Any, Iterator, Optional

from ..errors import ElectronicsError


class KicadFormatError(ElectronicsError):
    """The file is not a readable KiCad s-expression document."""


Node = list  # [head, *children]; children are str or Node


def _tokens(text: str) -> Iterator[str | tuple[str, str]]:
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in " \t\r\n":
            i += 1
        elif ch == "(" or ch == ")":
            yield ch
            i += 1
        elif ch == '"':
            j = i + 1
            buf: list[str] = []
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    nxt = text[j + 1]
                    buf.append({"n": "\n", "t": "\t", "r": "\r"}.get(nxt, nxt))
                    j += 2
                else:
                    buf.append(text[j])
                    j += 1
            if j >= n:
                raise KicadFormatError("unterminated string in KiCad file")
            yield ("str", "".join(buf))
            i = j + 1
        elif ch == "|":
            j = text.find("|", i + 1)
            if j < 0:
                raise KicadFormatError("unterminated |data| block in KiCad file")
            yield ("str", "".join(text[i + 1 : j].split()))
            i = j + 1
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n()"':
                j += 1
            yield text[i:j]
            i = j


def parse(text: str) -> Node:
    """Parse the first s-expression of ``text`` into nested lists."""
    stack: list[Node] = []
    root: Optional[Node] = None
    for tok in _tokens(text):
        if tok == "(":
            node: Node = []
            if stack:
                stack[-1].append(node)
            stack.append(node)
        elif tok == ")":
            if not stack:
                raise KicadFormatError("unbalanced ')' in KiCad file")
            done = stack.pop()
            if not stack:
                root = done
                break
        else:
            if not stack:
                raise KicadFormatError("KiCad file must start with '('")
            stack[-1].append(tok[1] if isinstance(tok, tuple) else tok)
    if root is None:
        raise KicadFormatError("truncated KiCad file (unbalanced parentheses)")
    return root


def head(node: Any) -> str:
    return (
        node[0] if isinstance(node, list) and node and isinstance(node[0], str) else ""
    )


def children(node: Node, key: str) -> list[Node]:
    """Every child list of ``node`` whose head is ``key``."""
    return [c for c in node[1:] if isinstance(c, list) and head(c) == key]


def child(node: Node, key: str) -> Optional[Node]:
    """The first child list of ``node`` whose head is ``key`` (or ``None``)."""
    for c in node[1:]:
        if isinstance(c, list) and head(c) == key:
            return c
    return None


def value(node: Node, key: str, default: Any = None) -> Any:
    """The first atom of child ``key``: ``(thickness 1.6)`` -> ``"1.6"``."""
    c = child(node, key)
    return c[1] if c is not None and len(c) > 1 else default


def xy(node: Optional[Node]) -> tuple[float, float]:
    """``(start 1 2)`` -> ``(1.0, 2.0)``."""
    if node is None or len(node) < 3:
        raise KicadFormatError(f"expected an (x y) pair, got {node!r}")
    return float(node[1]), float(node[2])


def flags(node: Node) -> set[str]:
    """Bare atoms among ``node``'s children (``hide``, ``locked``...)."""
    return {c for c in node[1:] if isinstance(c, str)}


__all__ = [
    "KicadFormatError",
    "parse",
    "head",
    "children",
    "child",
    "value",
    "xy",
    "flags",
]
