"""A small, dependency-free reader for KiCad's s-expression files.

``parse(text)`` turns ``(a "b c" (d 1.5))`` into nested Python lists of
strings: ``["a", "b c", ["d", "1.5"]]``. Atoms stay strings (KiCad mixes
names, numbers and flags freely); :class:`Node` helpers convert on access.
Works for every board format from KiCad 4 (2016) to KiCad 10.
"""

from __future__ import annotations

import re
from typing import Iterator, Optional, Union

Sexp = Union[str, list]

_TOKEN = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')
_ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}


def _unquote(tok: str) -> str:
    body = tok[1:-1]
    if "\\" not in body:
        return body
    return re.sub(r"\\(.)", lambda m: _ESCAPES.get(m.group(1), m.group(1)), body)


def parse(text: str) -> list:
    """Parse one top-level s-expression (the whole file)."""
    stack: list[list] = [[]]
    for m in _TOKEN.finditer(text):
        tok = m.group(0)
        if tok == "(":
            stack.append([])
        elif tok == ")":
            if len(stack) < 2:
                raise ValueError(f"unbalanced ')' at offset {m.start()}")
            done = stack.pop()
            stack[-1].append(done)
        elif tok[0] == '"':
            stack[-1].append(_unquote(tok))
        else:
            stack[-1].append(tok)
    if len(stack) != 1 or not stack[0]:
        raise ValueError("unbalanced s-expression (missing ')')")
    return stack[0][0]


class Node:
    """Read-only view over one parsed list ``[head, *items]``."""

    __slots__ = ("raw",)

    def __init__(self, raw: list):
        self.raw = raw

    @property
    def head(self) -> str:
        return self.raw[0] if self.raw and isinstance(self.raw[0], str) else ""

    @property
    def args(self) -> list[str]:
        """The atom (non-list) items after the head."""
        return [x for x in self.raw[1:] if isinstance(x, str)]

    def arg(self, i: int = 0, default: Optional[str] = None) -> Optional[str]:
        a = self.args
        return a[i] if i < len(a) else default

    def num(self, i: int = 0, default: float = 0.0) -> float:
        try:
            return float(self.arg(i))
        except (TypeError, ValueError):
            return default

    def children(self, head: Optional[str] = None) -> Iterator["Node"]:
        for x in self.raw[1:]:
            if isinstance(x, list) and (head is None or (x and x[0] == head)):
                yield Node(x)

    def child(self, head: str) -> Optional["Node"]:
        return next(self.children(head), None)

    def value(self, head: str, i: int = 0, default: Optional[str] = None) -> Optional[str]:
        c = self.child(head)
        return c.arg(i, default) if c is not None else default

    def xy(self, head: str) -> Optional[tuple[float, float]]:
        c = self.child(head)
        if c is None:
            return None
        return (c.num(0), c.num(1))

    def flags(self) -> set[str]:
        return set(self.args)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Node({self.head!r}, {len(self.raw) - 1} items)"


__all__ = ["parse", "Node", "Sexp"]
