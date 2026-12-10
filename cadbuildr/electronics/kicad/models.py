"""Find the STEP file behind a KiCad ``(model ...)`` reference.

KiCad model paths look like ``${KICAD9_3DMODEL_DIR}/Resistor_SMD.3dshapes/
R_0603_1608Metric.wrl``, ``${KIPRJMOD}/3d/part.step`` or (KiCad 9+)
``kicad-embed://part.step`` for a model stored inside the board file. This
module resolves them the way KiCad does, with no network access:

* ``${VAR}`` / ``$(VAR)`` from ``variables`` (``KIPRJMOD`` defaults to the
  board's folder), then the process environment;
* a ``.wrl`` / ``.wrz`` (render-only mesh) is swapped for a ``.step`` /
  ``.stp`` with the same stem, as KiCad's own STEP exporter does;
* when the expanded path does not exist, each of ``model_dirs`` is searched
  for ``<library>.3dshapes/<file>``, then ``<file>``, then a STEP file of
  the same name anywhere below it (a project's ``3d/`` folder often holds
  standard-library models under their library names);
* embedded models are decompressed (zstd) from the board file.
"""

from __future__ import annotations

import base64
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Optional

STEP_SUFFIXES = (".step", ".stp", ".STEP", ".STP", ".Step", ".Stp")
_VAR = re.compile(r"\$\{([^}]+)\}|\$\(([^)]+)\)")
EMBED = "kicad-embed://"


@dataclass
class ResolvedModel:
    """STEP text found for a model reference, plus where it came from."""

    text: str
    label: str  # file name for ImportStep
    source: str  # file path or "embedded:<name>"


def _zstd_decompress(data: bytes) -> Optional[bytes]:
    try:  # Python 3.14+
        from compression import zstd  # type: ignore[import-not-found]

        return zstd.decompress(data)
    except ImportError:
        pass
    try:
        import zstandard  # type: ignore[import-not-found]

        return zstandard.ZstdDecompressor().decompressobj().decompress(data)
    except ImportError:
        return None


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


class ModelResolver:
    """Resolves ``(model ...)`` paths of one board to STEP text."""

    def __init__(
        self,
        board_dir: Optional[Path],
        model_dirs: Iterable[str | os.PathLike] = (),
        variables: Optional[Mapping[str, str]] = None,
        embedded: Optional[Mapping[str, str]] = None,
    ):
        self.vars: dict[str, str] = {}
        if board_dir is not None:
            self.vars["KIPRJMOD"] = str(board_dir)
        self.vars.update(variables or {})
        self.model_dirs = [Path(d) for d in model_dirs]
        self.embedded = dict(embedded or {})
        self.notes: list[str] = []
        self._cache: dict[str, Optional[ResolvedModel]] = {}
        self._index: Optional[dict[str, Path]] = None

    def _by_name(self, stem: str) -> Optional[Path]:
        """A STEP file named ``stem`` anywhere under ``model_dirs``."""
        if self._index is None:
            self._index = {}
            for d in self.model_dirs:
                for f in sorted(d.rglob("*")):
                    if f.suffix in STEP_SUFFIXES and f.is_file():
                        self._index.setdefault(f.stem.lower(), f)
        return self._index.get(stem.lower())

    def expand(self, path: str) -> str:
        def sub(m: re.Match) -> str:
            name = m.group(1) or m.group(2)
            if name in self.vars:
                return self.vars[name]
            return os.environ.get(name, m.group(0))

        return _VAR.sub(sub, path)

    @staticmethod
    def _step_candidates(p: Path) -> list[Path]:
        if p.suffix in STEP_SUFFIXES:
            return [p] + [p.with_suffix(s) for s in STEP_SUFFIXES if s != p.suffix]
        return [p.with_suffix(s) for s in STEP_SUFFIXES]

    def _from_embedded(self, name: str) -> Optional[ResolvedModel]:
        data = self.embedded.get(name)
        if data is None:
            return None
        raw = base64.b64decode(data)
        if raw[:4] == b"\x28\xb5\x2f\xfd":  # zstd frame magic
            out = _zstd_decompress(raw)
            if out is None:
                self.notes.append(
                    "embedded 3D models need zstd: Python 3.14+ or `pip install zstandard`"
                )
                return None
            raw = out
        return ResolvedModel(_decode(raw), name, f"embedded:{name}")

    def resolve(self, path: str) -> Optional[ResolvedModel]:
        if path in self._cache:
            return self._cache[path]
        found = self._resolve(path)
        self._cache[path] = found
        return found

    def _resolve(self, path: str) -> Optional[ResolvedModel]:
        if path.startswith(EMBED):
            return self._from_embedded(path[len(EMBED) :])
        expanded = Path(self.expand(path))
        tries: list[Path] = []
        if "$" not in str(expanded):
            tries += self._step_candidates(expanded)
        parts = Path(path.replace("\\", "/")).parts
        rel = Path(*parts[-2:]) if len(parts) >= 2 else Path(parts[-1])
        for d in self.model_dirs:
            tries += self._step_candidates(d / rel)
            tries += self._step_candidates(d / rel.name)
        for cand in tries:
            if cand.is_file():
                return ResolvedModel(_decode(cand.read_bytes()), cand.name, str(cand))
        found = self._by_name(rel.stem) if self.model_dirs else None
        if found is not None:
            return ResolvedModel(_decode(found.read_bytes()), found.name, str(found))
        return None


__all__ = ["ModelResolver", "ResolvedModel", "STEP_SUFFIXES"]
