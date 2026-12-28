# electronics demo (github-io)

Showcase for the **`cadbuildr.electronics`** library, drawn with
[`@cadbuildr/sdk-react`](https://www.npmjs.com/package/@cadbuildr/sdk-react).
The examples are in `src/examples.json`. Each is shown one of two ways:

1. **Built when the site is published.** The site workflow writes every
   example as a Python file, and the CADbuildr CLI turns each into a mesh, a
   GLB, a STEP zip and a thumbnail, with a `manifest.json` that lists them.
   From the repository root, in an environment that has the package installed:

   ```bash
   node github-io/scripts/examples.mjs
   cadbuildr artifact build github-io/.examples/*.py -o /tmp/electronics-built
   python github-io/scripts/site_files.py /tmp/electronics-built github-io/public/cadbuildr --budget-mb 44
   ```

   The last step keeps the site inside what a CADbuildr project site holds
   (50 MB, 10 MB a file): the largest examples are left out when they do not
   fit. The page reads `cadbuildr/manifest.json` and draws the example's
   `mesh.json`. Nothing else is downloaded.

2. **In the browser, when an example has no built mesh.** The page starts
   Pyodide, installs `cadbuildr.foundation` and this package's wheel, runs the
   example, posts the DAG to **kernel-api** and draws the answer.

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

The page loads the wheel of the package version in `pyproject.toml`
(`vite.config.ts` reads it), and the build stops if that wheel is missing. The
board examples come from the maker packages (`cadbuildr-vendor-arduino`,
`-espressif`, `-raspberrypi`): the workflow stages their wheels in the same
folder. To show another maker's board, add its package to that step.

Set a repo secret `CADBUILDR_SDK_KEY_ID` to use a dedicated publishable key
on GitHub Pages (the build falls back to the bundled origin-locked demo key).
On the `cadbuildr.io` site the viewer calls kernel-api without a key.
