# electronics demo (github-io)

GitHub Pages–style showcase for the **`cadbuildr.electronics`** library. It runs
Python in the browser (Pyodide + `cadbuildr.foundation`), builds PCB examples,
posts the DAG to **kernel-api**, and renders the populated boards in R3F via
[`@cadbuildr/sdk-react`](https://www.npmjs.com/package/@cadbuildr/sdk-react).

## Run it

```bash
# 1) build the PCB wheel for micropip (the dev server serves ../dist/*.whl)
uv build

# 2) JS deps + dev server
cd github-io
npm install
npm run dev
```

Open the URL Vite prints (default **http://localhost:3008**). Kernel requests go
to **`https://kernel-api.cadbuildr.com`** by default; override with
`VITE_KERNEL_API_BASE_URL` (e.g. a local kernel-api). See `.env.example` for all
options.

## Auth

The demo uses `CadbuildrProvider`. By default it uses the **keyId browser flow**
(`VITE_CADBUILDR_SDK_KEY_ID`, origin-locked, no secret in the bundle) to mint a
short-lived token from the hub. For local dev against an open-mode kernel-api you
can instead set `VITE_CADBUILDR_SESSION_TOKEN` to any `cbv1.*` string.

## What's in the demo

- **Boards** tab — Arduino Uno, Arduino Nano, Raspberry Pi, Raspberry Pi Pico,
  ESP32 DevKitC. Each renders bare (drilled board) and reveals its components via
  the assembly tree.
- **Components** tab — individual parts (resistor, LED, headers, ICs, connectors,
  …) shown solo from a dropdown.

## Deploy

`.github/workflows/deploy-pages.yml` builds the wheel, stages it under
`github-io/public/local-pcb/` and builds the site with relative URLs, so the
same files work under `/electronics/` on GitHub Pages and at the root of
<https://cadbuildr--electronics.cadbuildr.io>.

- GitHub Pages gets the build as a Pages artifact.
- The build is also pushed to the `gh-pages` branch. `pyproject.toml` names
  that branch in `[tool.cadbuildr.project.site]`, and the CADbuildr site host
  publishes it on `cadbuildr.io`.

The page installs Foundation 0.4.2 from its wasm wheel (Foundation 0.4+ has a
compiled core, so PyPI has no wheel a browser can install) and
`cadbuildr-stdlib` from PyPI; see `src/site.ts` and `src/main.tsx`.

The wheel name is in `src/pcbLocal.ts`: change it when the package version in
`pyproject.toml` changes. The build stops if that wheel is missing.

Set a repo secret `CADBUILDR_SDK_KEY_ID` to use a dedicated publishable key
on GitHub Pages (the build falls back to the bundled origin-locked demo key).
On the `cadbuildr.io` site the viewer calls kernel-api without a key.
