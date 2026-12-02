"""Open-source KiCad boards you can pull in by name.

Each :class:`OpenBoard` pins one ``.kicad_pcb`` in a public git repository
(commit + path) with its licence. Nothing is vendored: :func:`fetch_board`
downloads just that file (a blob-less, depth-1 git fetch) into a local cache
the first time, and :func:`open_board` imports it::

    from cadbuildr.electronics.kicad import open_board
    pcb = open_board("olimex-esp32-poe").pcb

Adding a board is one entry in :data:`OPEN_BOARDS` (keep it OSHW-licensed
and pinned to a commit). ``compare`` names the library board class drawn
from the vendor's mechanical drawing, when there is one, so
``python -m cadbuildr.electronics.kicad compare <name>`` can cross-check it.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from ..errors import ElectronicsError


@dataclass(frozen=True)
class OpenBoard:
    name: str
    title: str
    repo: str  # https git URL
    commit: str
    path: str  # file inside the repo
    license: str
    compare: str = ""  # library board class to cross-check, if any
    note: str = ""

    @property
    def url(self) -> str:
        base = self.repo.removesuffix(".git")
        return f"{base}/blob/{self.commit}/{self.path.replace(' ', '%20')}"


_SABOGALC = "https://github.com/sabogalc/KiCad-Arduino-Boards"
_SABOGALC_SHA = "0a25ca25953efb3fb045616e7c676a554ceaabc1"
_EASY = "https://github.com/Hanqaqa/Easyduino"
_EASY_SHA = "53b14b66d64f25c55f88971c1c1b51656126bd30"
_RECREATED = (
    "KiCad 8 re-creation of the Arduino layout (placement traced from the "
    "original Eagle files) with a USB-C port in place of the original USB connector"
)

OPEN_BOARDS: dict[str, OpenBoard] = {
    b.name: b
    for b in [
        OpenBoard(
            "arduino-uno", "Arduino Uno R3 (KiCad re-creation, USB-C)", _SABOGALC, _SABOGALC_SHA,
            "KiCad Projects/Uno/Arduino Uno/Arduino UNO.kicad_pcb", "WTFPL", "ArduinoUno", _RECREATED,
        ),
        OpenBoard(
            "arduino-uno-smd", "Arduino Uno R3 SMD (KiCad re-creation, USB-C)", _SABOGALC,
            _SABOGALC_SHA, "KiCad Projects/Uno/Arduino Uno SMD/Arduino Uno SMD.kicad_pcb",
            "WTFPL", "ArduinoUno", _RECREATED,
        ),
        OpenBoard(
            "arduino-uno-r4-minima", "Arduino Uno R4 Minima (KiCad re-creation)", _SABOGALC,
            _SABOGALC_SHA, "KiCad Projects/Uno/Arduino UNO R4 Minima/Arduino UNO R4 Minima.kicad_pcb",
            "WTFPL", "ArduinoUno",
        ),
        OpenBoard(
            "arduino-mega-2560", "Arduino Mega 2560 (KiCad re-creation, USB-C)", _SABOGALC,
            _SABOGALC_SHA, "KiCad Projects/Arduino Mega 2560/Arduino Mega 2560.kicad_pcb",
            "WTFPL", "ArduinoMega", _RECREATED,
        ),
        OpenBoard(
            "arduino-nano", "Arduino Nano (KiCad re-creation, USB-C)", _SABOGALC, _SABOGALC_SHA,
            "KiCad Projects/Arduino Nano/Arduino Nano.kicad_pcb", "WTFPL", "ArduinoNano", _RECREATED,
        ),
        OpenBoard(
            "arduino-leonardo", "Arduino Leonardo (KiCad re-creation, USB-C)", _SABOGALC,
            _SABOGALC_SHA, "KiCad Projects/Arduino Leonardo/Arduino Leonardo.kicad_pcb", "WTFPL",
        ),
        OpenBoard(
            "arduino-micro", "Arduino Micro (KiCad re-creation, USB-C)", _SABOGALC, _SABOGALC_SHA,
            "KiCad Projects/Arduino Micro/Arduino Micro.kicad_pcb", "WTFPL",
        ),
        OpenBoard(
            "olimex-esp32-poe", "Olimex ESP32-POE rev M2", "https://github.com/OLIMEX/ESP32-POE",
            "deb38a377d50eadb04ddc7118a17a5ae58b1ee53",
            "HARDWARE/ESP32-PoE-hardware-revision-M2/ESP32-PoE_Rev_M2.kicad_pcb", "Apache-2.0",
        ),
        OpenBoard(
            "olimex-esp32-poe-rev-l", "Olimex ESP32-POE rev L (KiCad 5 file)",
            "https://github.com/OLIMEX/ESP32-POE", "deb38a377d50eadb04ddc7118a17a5ae58b1ee53",
            "HARDWARE/ESP32-PoE-hardware-revision-L/ESP32-PoE_Rev_L.kicad_pcb", "Apache-2.0",
        ),
        OpenBoard(
            "olimex-esp32-evb", "Olimex ESP32-EVB rev L", "https://github.com/OLIMEX/ESP32-EVB",
            "a3ec2f448109cb8f35ce7cb21a027bb7c837ab61",
            "HARDWARE/REV-L/ESP32-EVB_Rev_L.kicad_pcb", "Apache-2.0",
        ),
        OpenBoard(
            "easyduino-uno", "Easyduino ATmega328P (Uno form factor, USB-C)", _EASY, _EASY_SHA,
            "Atmega328p Arduino Uno/Easyduino_Atmega.kicad_pcb", "CERN-OHL-P-2.0", "ArduinoUno",
        ),
        OpenBoard(
            "easyduino-nano", "Easyduino ATmega328P Nano (USB-C)", _EASY, _EASY_SHA,
            "Atmega328p Arduino Nano/Easyduino_Atmega_Nano.kicad_pcb", "CERN-OHL-P-2.0",
        ),
        OpenBoard(
            "easyduino-esp32", "Easyduino ESP32 devboard", _EASY, _EASY_SHA,
            "ESP32/Easyduino_ESP32.kicad_pcb", "CERN-OHL-P-2.0",
        ),
        OpenBoard(
            "easyduino-esp32-s3", "Easyduino ESP32-S3 devboard", _EASY, _EASY_SHA,
            "ESP32S3/Easyduino_ESP32S3.kicad_pcb", "CERN-OHL-P-2.0",
        ),
        OpenBoard(
            "easyduino-rp2040", "Easyduino RP2040 (Pico-style)", _EASY, _EASY_SHA,
            "Raspberry Pi Pico 2040/Easyduino_RP2040.kicad_pcb", "CERN-OHL-P-2.0",
        ),
        OpenBoard(
            "easyduino-stm32", "Easyduino STM32F103 (Blue Pill style)", _EASY, _EASY_SHA,
            "STM32F103 Bluepill/Easyduino_STM32F103.kicad_pcb", "CERN-OHL-P-2.0",
        ),
    ]
}


def cache_dir() -> Path:
    root = os.environ.get("CADBUILDR_KICAD_CACHE") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "cadbuildr", "kicad"
    )
    return Path(root)


def _board(name: str) -> OpenBoard:
    try:
        return OPEN_BOARDS[name]
    except KeyError:
        raise ElectronicsError(
            f"unknown open board {name!r}; known: {', '.join(sorted(OPEN_BOARDS))} "
            "(or pass a .kicad_pcb path to import_kicad_pcb)"
        ) from None


def fetch_board(name: str, *, refresh: bool = False) -> Path:
    """Local path of an open board's ``.kicad_pcb``, downloading it once.

    Uses ``git`` (depth 1, blob-less, one file). Set
    ``$CADBUILDR_KICAD_CACHE`` to move the cache."""
    b = _board(name)
    dest = cache_dir() / b.name / Path(b.path).name
    if dest.exists() and not refresh:
        return dest
    if shutil.which("git") is None:
        raise ElectronicsError(f"fetching {name!r} needs git on PATH (or download {b.url})")
    work = cache_dir() / b.name / "repo"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    def git(*args: str) -> None:
        r = subprocess.run(
            ["git", "-C", str(work), *args], capture_output=True, text=True,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"},
        )
        if r.returncode != 0:
            raise ElectronicsError(f"git {' '.join(args[:2])} failed for {name!r}: {r.stderr.strip()[-400:]}")

    git("init", "-q")
    git("remote", "add", "origin", b.repo)
    git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", b.commit)
    git("checkout", "-q", "FETCH_HEAD", "--", b.path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(work / b.path, dest)
    shutil.rmtree(work, ignore_errors=True)
    return dest


def open_board(name: str, **kwargs: Any):
    """Fetch (once) and import an open board: returns the
    :class:`~.build.KicadImport` (``.pcb`` is the board)."""
    from .build import import_kicad_pcb

    b = _board(name)
    kwargs.setdefault("name", b.title)
    return import_kicad_pcb(fetch_board(name), **kwargs)


def library_board(name: str) -> Optional[Any]:
    """The hand-modelled library board an open board cross-checks, if any."""
    cls_name = _board(name).compare
    if not cls_name:
        return None
    from .. import boards

    return getattr(boards, cls_name)()


__all__ = ["OpenBoard", "OPEN_BOARDS", "fetch_board", "open_board", "cache_dir", "library_board"]
