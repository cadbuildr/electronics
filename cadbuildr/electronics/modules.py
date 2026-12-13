"""Off-the-shelf electronics modules as *mechanical integration* parts + metadata.

Each module is one foundation ``Part``: the PCB plate, its mounting holes and a
keep-out block for the populated components (what brackets, pockets and mass
properties need). Electrical metadata feeds :mod:`cadbuildr.electronics.power`.

``verify`` lists every dimension not yet confirmed against a primary drawing —
design reviews surface them so nothing unverified ships to print silently.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cadbuildr.foundation import (
    Box,
    Circle,
    Extrusion,
    Part,
    Point,
    Sketch,
    make_anchor,
)


@dataclass(frozen=True)
class ModuleSpec:
    key: str
    part_number: str
    description: str
    board: tuple[float, float]  # x, y (mm)
    board_t: float  # PCB thickness
    keepout_h: float  # component height above the board (mm)
    holes: tuple[tuple[float, float], ...] = ()  # centred coordinates
    hole_d: float = 2.7
    mass_g: float = 0.0
    supply: str | None = None  # rail it draws from: "5V", "VBAT", "3V3", ...
    current_typ_a: float = 0.0
    current_peak_a: float = 0.0
    price_usd: float | None = None
    source: str = ""
    verify: tuple[str, ...] = field(default=())
    shape: str = "box"  # box | round (Ø = board[0])
    keepout: tuple[float, float] | None = (
        None  # component block footprint (x, y), centred; default: the board
    )
    #                                             inside its hole rows (e.g. a camera's lens block)


def _grid(dx, dy):
    return ((-dx / 2, -dy / 2), (dx / 2, -dy / 2), (-dx / 2, dy / 2), (dx / 2, dy / 2))


MODULES: dict[str, ModuleSpec] = {
    m.key: m
    for m in [
        ModuleSpec(
            "rpi_zero_2w",
            "Raspberry Pi Zero 2 W",
            "Compute: quad A53, Wi-Fi/BT, runs the ONNX policy",
            (65.0, 30.0),
            1.4,
            4.5,
            _grid(58.0, 23.0),
            2.75,
            mass_g=11,
            supply="5V",
            current_typ_a=0.35,
            current_peak_a=0.6,
            price_usd=15,
            source="https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-product-brief.pdf",
            verify=("mass_g",),
        ),
        ModuleSpec(
            "waveshare_bus_servo_a",
            "Waveshare Bus Servo Adapter (A)",
            "USB/UART ↔ STS/SCS half-duplex bus",
            (42.0, 33.0),
            1.6,
            10.0,
            _grid(36.0, 27.0),
            2.5,
            mass_g=8,
            supply="5V",
            current_typ_a=0.05,
            current_peak_a=0.1,
            price_usd=10.6,
            source="https://www.waveshare.com/wiki/Bus_Servo_Adapter_(A)",
            verify=(
                "holes",
                "mass_g",
                "keepout_h",
                "servo pass-through current rating",
            ),
        ),
        ModuleSpec(
            "adafruit_bno085",
            "Adafruit BNO085 (4754)",
            "9-DoF IMU with sensor fusion (SPI / UART-RVC)",
            (25.6, 22.7),
            1.6,
            3.0,
            _grid(20.3, 17.8),
            2.5,
            mass_g=2.5,
            supply="3V3",
            current_typ_a=0.02,
            current_peak_a=0.03,
            price_usd=29.5,
            source="https://www.adafruit.com/product/4754",
            verify=("holes",),
        ),
        ModuleSpec(
            "pololu_d36v28f5",
            "Pololu D36V28F5",
            "5 V 3.2 A step-down regulator (logic rail)",
            (
                17.8,
                20.3,
            ),  # 0.7 × 0.8 in, 8.8 mm overall with the header (pololu.com/product/3782)
            1.6,
            7.2,
            (),
            mass_g=3,
            supply="VBAT",
            price_usd=12,
            source="https://www.pololu.com/product/3782",
            verify=("board", "mounting"),
        ),
        ModuleSpec(
            "adafruit_max98357a",
            "Adafruit MAX98357A (3006)",
            "I²S 3 W class-D mono amplifier",
            (17.8, 19.3),
            1.6,
            3.0,
            (),
            mass_g=2,
            supply="5V",
            current_typ_a=0.1,
            current_peak_a=0.65,
            price_usd=6,
            source="https://www.adafruit.com/product/3006",
            verify=("board", "mounting"),
        ),
        ModuleSpec(
            "speaker_28mm",
            "28 mm 8 Ω 1 W speaker",
            "Mini speaker (the quack)",
            (28.0, 28.0),
            0.0,
            5.0,
            (),
            mass_g=5,
            price_usd=2,
            shape="round",
            verify=("depth", "mass_g"),
        ),
        ModuleSpec(
            "speaker_20mm",
            "20 mm 8 Ω 0.5 W speaker",
            "Mini speaker (the quack) — small enough for the bay's rear zone",
            (20.0, 20.0),
            0.0,
            4.5,
            (),
            mass_g=3,
            price_usd=2,
            shape="round",
            verify=("depth", "mass_g", "SPL vs the 28 mm part"),
        ),
        ModuleSpec(
            "rpi_camera_3",
            "Raspberry Pi Camera Module 3",
            "12 MP autofocus camera (CSI)",
            (25.0, 24.0),
            1.0,
            11.5,
            ((-10.5, -6.25), (10.5, -6.25), (-10.5, 6.25), (10.5, 6.25)),
            2.2,
            mass_g=4,
            supply="5V",
            current_typ_a=0.25,
            current_peak_a=0.3,
            price_usd=25,
            source="https://datasheets.raspberrypi.com/camera/camera-module-3-product-brief.pdf",
            verify=("keepout_h (lens)",),
        ),
        ModuleSpec(
            "ss10_switch",
            "SS-10 microswitch (lever)",
            "Foot contact switch",
            (20.0, 6.4),
            0.0,
            10.0,
            ((-4.75, 0.0), (4.75, 0.0)),
            2.3,
            mass_g=2,
            price_usd=1,
            verify=("holes", "board"),
        ),
        ModuleSpec(
            "robotis_u2d2",
            "ROBOTIS U2D2",
            "USB to Dynamixel TTL/RS-485 interface (no servo power)",
            (48.0, 18.0),
            0.0,
            14.9,
            (),
            mass_g=9,
            supply="5V",
            current_typ_a=0.05,
            current_peak_a=0.1,
            price_usd=32,
            source="https://emanual.robotis.com/docs/en/parts/interface/u2d2/",
            verify=("mounting",),
        ),
        ModuleSpec(
            "robotis_u2d2_power_hub",
            "ROBOTIS U2D2 Power Hub Board",
            "Dynamixel power distribution (3.5-24 V in, TTL/RS-485 ports)",
            (46.0, 32.0),
            1.6,
            12.0,
            _grid(40.0, 26.0),
            2.7,
            mass_g=12,
            price_usd=19,
            source="https://emanual.robotis.com/docs/en/parts/interface/u2d2_power_hub/",
            verify=("board", "holes", "keepout_h", "mass_g"),
        ),
        ModuleSpec(
            "pololu_d24v150f6",
            "Pololu D24V150F6",
            "6 V 15 A step-down regulator (servo rail)",
            (33.0, 43.0),
            1.6,
            12.0,
            (),
            mass_g=19,
            supply="VBAT",
            price_usd=45,
            source="https://www.pololu.com/product/2885",
            verify=("board", "mounting", "mass_g"),
        ),
        ModuleSpec(
            "pololu_d24v150f5",
            "Pololu D24V150F5",
            "5 V 15 A step-down regulator (servo rail for 5 V-rated servos, e.g. Dynamixel X330)",
            (31.8, 43.2),  # 1.25 × 1.7 in, 11 mm overall (pololu.com/product/2881)
            1.6,
            9.4,
            (),
            mass_g=19,
            supply="VBAT",
            price_usd=45,
            source="https://www.pololu.com/product/2881",
            verify=("board", "mounting", "mass_g"),
        ),
        ModuleSpec(
            "pack_2s_18650",
            "2S 18650 holder + 2× Molicel P30B + 2S BMS",
            "7.2 V nominal (8.4 V full), 3 Ah, 30 A cells",
            (77.0, 40.0),
            0.0,
            20.0,
            (),
            mass_g=115,
            price_usd=26,
            source="https://www.molicel.com/wp-content/uploads/INR18650P30B_1.9_Product-Data-Sheet-of-INR-18650-P30B-80111.pdf",
            verify=("holder dims", "BMS current rating"),
        ),
    ]
}


def module(key: str) -> ModuleSpec:
    try:
        return MODULES[key]
    except KeyError:
        raise KeyError(f"Unknown module '{key}'. Known: {sorted(MODULES)}") from None


class ModulePart(Part):
    """Board plate (z ∈ [0, t]) + mounting holes + component keep-out above it."""

    def __init__(
        self, spec: ModuleSpec | str, name: str | None = None, color: str = "#1f6f3f"
    ):
        spec = module(spec) if isinstance(spec, str) else spec
        super().__init__()
        object.__setattr__(self, "spec", spec)
        self.name.value = name or spec.part_number
        bx, by = spec.board
        t = spec.board_t
        if spec.shape == "round":
            s = Sketch(self.xy())
            self.add_operation(
                Extrusion(
                    Circle(Point(s, 0.0, 0.0), bx / 2), start=0.0, end=spec.keepout_h
                )
            )
        else:
            if t > 0:
                self.add_operation(
                    Box(
                        Point(Sketch(self.xy().get_parallel_plane(t / 2)), 0.0, 0.0),
                        bx,
                        by,
                        t,
                    )
                )
            inset = 3.0 if spec.holes else 0.0
            kx, ky = max(bx - 2 * inset - 2 * spec.hole_d, 1.0), max(
                by - 2 * inset, 1.0
            )
            if spec.keepout is not None:
                kx, ky = spec.keepout
            if spec.keepout_h > 0:
                z = t + spec.keepout_h / 2
                self.add_operation(
                    Box(
                        Point(Sketch(self.xy().get_parallel_plane(z)), 0.0, 0.0),
                        kx,
                        ky,
                        spec.keepout_h,
                    )
                )
            for hx, hy in spec.holes:
                self.add_operation(
                    Extrusion(
                        Circle(Point(Sketch(self.xy()), hx, hy), spec.hole_d / 2),
                        start=-0.1,
                        end=t + 0.1,
                        cut=True,
                    )
                )
        self.paint(color, 0.0)
        # Anchors: bottom (mount face, −Z), top of the keep-out, and each mounting hole (bottom face, −Z).
        self.add_anchor(make_anchor("bottom", (0.0, 0.0, 0.0), z_down=True))
        self.add_anchor(make_anchor("top", (0.0, 0.0, t + spec.keepout_h)))
        for i, (hx, hy) in enumerate(spec.holes):
            self.add_anchor(make_anchor(f"hole_{i}", (hx, hy, 0.0), z_down=True))
