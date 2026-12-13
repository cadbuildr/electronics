# Developing cadbuildr-electronics

## Install from a clone

```bash
uv sync --all-extras --dev
uv run --no-sync pytest -q
```

## Visual verification

The library is checked by actually *rendering* it. `scripts/render.py` sends a
part's DAG to a local **kernel-api** (the same replicad/OpenCascade kernel the
web viewer uses — no GPU, no display, no cloud auth) and rasterizes the colored
mesh to a PNG. Full setup in
[`docs/VISUAL_VERIFICATION.md`](VISUAL_VERIFICATION.md):

```bash
# kernel-api running locally on :8087 (see the doc), then:
python scripts/render.py --target arduino -o /tmp/arduino.png
python scripts/render.py --gallery        -o /tmp/pcb_gallery
```

Checked-in reference renders (regenerate any time):

![component gallery](gallery/components.png)

| Arduino Uno | Raspberry Pi |
|---|---|
| ![Arduino](gallery/arduino_uno.png) | ![Raspberry Pi](gallery/raspberry_pi.png) |

## GitHub Pages demo (Vite + R3F)

A static browser demo (`kernel-api` + Pyodide) lives in `github-io/`. It builds
PCB examples in-browser and renders them via
[`@cadbuildr/sdk-react`](https://www.npmjs.com/package/@cadbuildr/sdk-react):

```bash
uv build                                   # produce the wheel for micropip
cd github-io && npm install && npm run dev # http://localhost:3008
```

See `../github-io/README.md` for auth, the wheel pipeline, and the GitHub Pages
deploy workflow.
