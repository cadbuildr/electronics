import React from "react";
import ReactDOM from "react-dom/client";
import { type KernelDag } from "@cadbuildr/cad-kernel-r3f";
import {
  initializeCadPyodideRuntime,
  runCadPythonCode,
  type PyodideLike,
} from "@cadbuildr/cad-pyodide-runtime";
import {
  CadbuildrProvider,
  CadbuildrViewer,
  type SerializedMeshPayload,
} from "@cadbuildr/sdk-react";

import { BuiltViewer } from "./BuiltViewer";
import examplesFile from "./examples.json";
import { resolveKernelApiBaseUrl } from "./kernelApiEnv";
import { LOCAL_PCB_URL_SEGMENT } from "./pcbLocal";
import {
  FOUNDATION_WHEEL_URL,
  KEYLESS_TOKEN,
  ON_CADBUILDR_SITE,
  builtFileUrl,
  keylessFetch,
  loadBuiltManifest,
  loadBuiltMesh,
  siteUrl,
  type BuiltManifest,
} from "./site";
import "./styles.css";

const DEMO_LOG = "[pcb-demo]";

function demoLog(message: string, detail?: Record<string, unknown> | null): void {
  if (detail != null) console.info(DEMO_LOG, message, detail);
  else console.info(DEMO_LOG, message);
}
function demoWarn(message: string, detail?: unknown): void {
  console.warn(DEMO_LOG, message, detail);
}
function demoError(message: string, detail?: unknown): void {
  console.error(DEMO_LOG, message, detail);
}

function summarizeDag(dag: KernelDag | null): Record<string, unknown> | null {
  if (!dag) return null;
  const dagObj = dag.DAG && typeof dag.DAG === "object" ? (dag.DAG as Record<string, unknown>) : {};
  const ser =
    dag.serializableNodes && typeof dag.serializableNodes === "object"
      ? (dag.serializableNodes as Record<string, unknown>)
      : {};
  return {
    version: dag.version,
    rootNodeId: dag.rootNodeId,
    dagNodeCount: Object.keys(dagObj).length,
    serializableTypeCount: Object.keys(ser).length,
  };
}

const FOUNDATION_IMPORT_PATH =
  (import.meta.env.VITE_FOUNDATION_IMPORT_PATH as string | undefined) ?? "cadbuildr.foundation";
/** Pure-Python libraries the package imports while it builds some boards (screws, standoffs, seals). */
const PCB_EXTRA_REQUIREMENTS = ["cadbuildr-stdlib>=0.6.1,<0.7.0"];
const FOUNDATION_DAG_UTILS_PATH = `${FOUNDATION_IMPORT_PATH}.dag_utils`;

const PCB_IMPORT_PATH =
  (import.meta.env.VITE_PCB_IMPORT_PATH as string | undefined) ?? "cadbuildr.electronics";
const PCB_PACKAGE_REQUIREMENT =
  (import.meta.env.VITE_PCB_PACKAGE_REQUIREMENT as string | undefined) ?? "";

function resolvePcbWheelUrl(): string {
  const fromEnv = (import.meta.env.VITE_PCB_PACKAGE_WHEEL_URL as string | undefined)?.trim();
  if (fromEnv) return fromEnv;
  if (typeof window === "undefined") return "";
  return siteUrl(`${LOCAL_PCB_URL_SEGMENT}/${__PCB_WHEEL_FILE__}`);
}

/** The maker packages the board examples import, served next to the page. */
function makerWheelUrls(): string[] {
  return __MAKER_WHEEL_FILES__.map((file) => siteUrl(`${LOCAL_PCB_URL_SEGMENT}/${file}`));
}

/** Foundation / kernel STLs are Z-up; R3F is Y-up — lay the board flat. */
const MESH_SCENE_POSITION: [number, number, number] = [0, 0, 0];
const CAD_Z_UP_TO_Y_UP: [number, number, number] = [-Math.PI / 2, 0, 0];
const SCENE_BG = "#141a1c";

// Publishable keyId used when no `VITE_CADBUILDR_SDK_KEY_ID` is provided. This
// is the electronics project's public keyId (the `<keyId>` half of an
// `cbsdk_<keyId>_<secret>` partner key) — it is origin-locked to
// `https://cadbuildr.github.io` and carries no secret, so it is safe to ship in
// the static bundle. Override with the env var / repo secret for a different key.
const DEFAULT_SDK_KEY_ID = "a6d0604231520821";

type DemoMode = "components" | "boards";

/**
 * The examples live in src/examples.json so the site build can also write
 * them as Python files (scripts/examples.mjs) and build each one's mesh.
 */
type DemoEntry = {
  id: string;
  mode: DemoMode;
  title: string;
  description: string;
  /** Camera distance hint — small parts want a tight framing. */
  camera: [number, number, number];
  python: string;
};

const EXAMPLES = examplesFile.examples as unknown as DemoEntry[];
// Boards are full assemblies; components are single parts shown solo.
const BOARDS = EXAMPLES.filter((example) => example.mode === "boards");
const COMPONENTS = EXAMPLES.filter((example) => example.mode === "components");

function buildFoundationCompatibilityScript(foundationImportPath: string): string {
  return `
from importlib import import_module
import sys
import types

foundation = import_module(${JSON.stringify(foundationImportPath)})
_submodules = ("gen", "gen.models", "gen.runtime", "dag_utils", "utils", "helpers", "constants")
for _prefix in ("cad_package", "cadbuildr"):
    legacy_alias = _prefix + ".foundation"
    sys.modules[legacy_alias] = foundation
    _root = sys.modules.get(_prefix)
    if _root is None:
        _root = types.ModuleType(_prefix)
        _root.__path__ = []
        sys.modules[_prefix] = _root
    setattr(_root, "foundation", foundation)
    for _suffix in _submodules:
        try:
            _mod = import_module(${JSON.stringify(foundationImportPath)} + "." + _suffix)
        except ModuleNotFoundError:
            continue
        sys.modules[legacy_alias + "." + _suffix] = _mod
`.trim();
}

/** Pyodide runtime patches `builtins.show`; rebind foundation exports so `from … import show` still captures the DAG. */
function buildFoundationShowRebindScript(foundationImportPath: string): string {
  return `
import builtins
from importlib import import_module

_root = import_module(${JSON.stringify(foundationImportPath)})
_dag_utils = import_module(${JSON.stringify(foundationImportPath)} + ".dag_utils")
_hook = builtins.show
_root.show = _hook
_dag_utils.show = _hook
`.trim();
}

function buildPcbInstallScript(args: {
  packageRequirement: string;
  wheelUrl?: string;
  importPath: string;
}): string {
  return `
import importlib
import micropip

wheel_url = ${JSON.stringify(args.wheelUrl ?? "")}
package_requirement = ${JSON.stringify(args.packageRequirement)}
import_path = ${JSON.stringify(args.importPath)}
install_errors = []

for _extra in ${JSON.stringify([...PCB_EXTRA_REQUIREMENTS, ...makerWheelUrls()])}:
    try:
        await micropip.install(_extra, deps=False)
    except Exception as error:
        install_errors.append(f"{_extra} install failed: {error}")

try:
    importlib.import_module(import_path)
    _needs_install = False
except Exception:
    _needs_install = True

if _needs_install and wheel_url:
    try:
        await micropip.install(wheel_url, deps=False)
    except Exception as error:
        install_errors.append(f"wheel install failed: {error}")

if _needs_install and package_requirement:
    try:
        await micropip.install(package_requirement, deps=False)
    except Exception as error:
        install_errors.append(f"package install failed: {error}")

try:
    importlib.import_module(import_path)
except Exception as error:
    message = "\\n".join(install_errors) if install_errors else "No install attempt was made."
    raise RuntimeError(
        "Failed to import PCB package '" + import_path + "'. "
        + message
        + "\\nLocal dev: run uv build in the Python package directory (parent of github-io/). "
        + "Production: copy the wheel to public/local-pcb/ or set VITE_PCB_PACKAGE_WHEEL_URL."
    ) from error
`.trim();
}

function App() {
  const [mode, setMode] = React.useState<DemoMode>("boards");
  const [activeBoardId, setActiveBoardId] = React.useState<string>(BOARDS[0].id);
  const [activeComponentId, setActiveComponentId] = React.useState<string>(COMPONENTS[0].id);
  const [dag, setDag] = React.useState<KernelDag | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [runtimeReady, setRuntimeReady] = React.useState(false);
  // The examples built when the site was published: undefined until the page
  // knows, null when this copy of the site has none.
  const [built, setBuilt] = React.useState<BuiltManifest | null | undefined>(undefined);
  const [builtMesh, setBuiltMesh] = React.useState<{
    id: string;
    mesh: SerializedMeshPayload;
  } | null>(null);
  // Python is only downloaded once an example has to run in the browser.
  const [runtimeWanted, setRuntimeWanted] = React.useState(false);

  const pyodideRef = React.useRef<PyodideLike | null>(null);
  const runCounterRef = React.useRef(0);

  const isBoards = mode === "boards";

  const activeEntry = React.useMemo<DemoEntry>(() => {
    if (isBoards) {
      return BOARDS.find((b) => b.id === activeBoardId) ?? BOARDS[0];
    }
    return COMPONENTS.find((c) => c.id === activeComponentId) ?? COMPONENTS[0];
  }, [isBoards, activeBoardId, activeComponentId]);

  const pythonScript = activeEntry.python;

  const builtEntry = React.useMemo(
    () => built?.entries.find((entry) => entry.id === activeEntry.id) ?? null,
    [built, activeEntry.id]
  );
  const shownBuilt = builtEntry && builtMesh?.id === builtEntry.id ? builtMesh.mesh : null;

  React.useEffect(() => {
    let cancelled = false;
    void loadBuiltManifest().then((manifest) => {
      if (!cancelled) setBuilt(manifest);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  React.useEffect(() => {
    if (!builtEntry) return;
    let cancelled = false;
    setError(null);
    loadBuiltMesh(builtEntry)
      .then((mesh) => {
        if (!cancelled) setBuiltMesh({ id: builtEntry.id, mesh });
      })
      .catch((loadError) => {
        if (cancelled) return;
        // Without its built mesh the example runs in the browser instead.
        demoError("built mesh failed to load", loadError);
        setBuilt((current) =>
          current
            ? { ...current, entries: current.entries.filter((entry) => entry.id !== builtEntry.id) }
            : current
        );
      });
    return () => {
      cancelled = true;
    };
  }, [builtEntry]);

  React.useEffect(() => {
    if (built !== undefined && !builtEntry) setRuntimeWanted(true);
  }, [built, builtEntry]);

  const kernelApiBaseUrl = React.useMemo(() => resolveKernelApiBaseUrl(), []);
  // Auth: prefer a pre-minted sessionToken (local dev / SSR); otherwise use the
  // publishable keyId browser flow so the deployed GitHub Pages build mints a
  // short-lived cbv1 token from the hub (origin-locked) without baking a secret
  // into the static bundle.
  const sessionToken = React.useMemo(
    () => (import.meta.env.VITE_CADBUILDR_SESSION_TOKEN as string | undefined)?.trim() || undefined,
    []
  );
  const sdkKeyId = React.useMemo(
    () => (import.meta.env.VITE_CADBUILDR_SDK_KEY_ID as string | undefined)?.trim() || DEFAULT_SDK_KEY_ID,
    []
  );
  const hubBaseUrl = React.useMemo(
    () => (import.meta.env.VITE_CADBUILDR_HUB_BASE_URL as string | undefined)?.trim() || undefined,
    []
  );

  React.useEffect(() => {
    if (!runtimeWanted) return;
    let cancelled = false;
    async function bootstrapRuntime() {
      try {
        setError(null);
        demoLog("bootstrap: starting (Pyodide + foundation + PCB wheel)");
        const pyodide = await initializeCadPyodideRuntime({
          // The runtime installs `<name><version>`; a wheel URL with "*" installs that wheel.
          packages: { foundation: "*", foundationPackageName: FOUNDATION_WHEEL_URL },
          foundationImportPath: FOUNDATION_IMPORT_PATH,
          foundationDagUtilsPath: FOUNDATION_DAG_UTILS_PATH,
        });
        if (cancelled) return;
        await pyodide.runPythonAsync(buildFoundationCompatibilityScript(FOUNDATION_IMPORT_PATH));
        await pyodide.runPythonAsync(buildFoundationShowRebindScript(FOUNDATION_IMPORT_PATH));
        await pyodide.runPythonAsync(
          buildPcbInstallScript({
            packageRequirement: PCB_PACKAGE_REQUIREMENT,
            wheelUrl: resolvePcbWheelUrl(),
            importPath: PCB_IMPORT_PATH,
          })
        );
        if (cancelled) return;
        pyodideRef.current = pyodide;
        setRuntimeReady(true);
        demoLog("bootstrap: ready", { pcbWheelUrl: resolvePcbWheelUrl(), kernelApiBaseUrl });
      } catch (runtimeError) {
        if (cancelled) return;
        const message = runtimeError instanceof Error ? runtimeError.message : String(runtimeError);
        demoError("bootstrap failed", runtimeError);
        setError(message);
      }
    }
    void bootstrapRuntime();
    return () => {
      cancelled = true;
    };
  }, [runtimeWanted]);

  React.useEffect(() => {
    // A built example is drawn from its file; nothing to run.
    if (built === undefined || builtEntry) return;
    if (!runtimeReady || !pyodideRef.current) return;
    const runId = ++runCounterRef.current;
    let cancelled = false;
    async function runExample() {
      try {
        setError(null);
        setDag(null);
        demoLog("runExample: executing Python", { runId, entry: activeEntry.id });
        const result = await runCadPythonCode(pyodideRef.current as PyodideLike, pythonScript, {
          foundationImportPath: FOUNDATION_IMPORT_PATH,
          foundationDagUtilsPath: FOUNDATION_DAG_UTILS_PATH,
        });
        if (cancelled || runId !== runCounterRef.current) return;
        const nextDag = (result.dag as KernelDag | null) ?? null;
        demoLog("runExample: DAG captured", summarizeDag(nextDag));
        if (!nextDag) demoWarn("runExample: DAG is null — kernel mesh will not render");
        setDag(nextDag);
      } catch (runError) {
        if (cancelled || runId !== runCounterRef.current) return;
        const message = runError instanceof Error ? runError.message : String(runError);
        demoError("runExample: Python failed", runError);
        setError(message);
      }
    }
    void runExample();
    return () => {
      cancelled = true;
    };
  }, [activeEntry.id, pythonScript, runtimeReady, built, builtEntry]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <header className="sidebar-header">
          <h1>CADbuildr PCB Demo</h1>
          <p>
            Parametric PCBs from Python — boards drill their own footprints and seat every
            part in one call. Toggle the tree to peel the components off the board.
          </p>
        </header>

        <div className="tab-bar" role="tablist" aria-label="Demo mode">
          <button
            type="button"
            role="tab"
            aria-selected={isBoards}
            className={`tab ${isBoards ? "active" : ""}`}
            onClick={() => setMode("boards")}
          >
            Boards
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={!isBoards}
            className={`tab ${!isBoards ? "active" : ""}`}
            onClick={() => setMode("components")}
          >
            Components
          </button>
        </div>

        {isBoards ? (
          <section className="example-list">
            {BOARDS.map((board) => (
              <button
                key={board.id}
                type="button"
                className={`example-button ${board.id === activeBoardId ? "active" : ""}`}
                onClick={() => setActiveBoardId(board.id)}
              >
                <span className="example-title">{board.title}</span>
                <span className="example-description">{board.description}</span>
              </button>
            ))}
          </section>
        ) : (
          <section className="component-picker">
            <label className="picker-label" htmlFor="component-select">
              Pick a component
            </label>
            <select
              id="component-select"
              className="component-select"
              value={activeComponentId}
              onChange={(event) => setActiveComponentId(event.target.value)}
            >
              {COMPONENTS.map((component) => (
                <option key={component.id} value={component.id}>
                  {component.title}
                </option>
              ))}
            </select>
            <p className="component-description">{activeEntry.description}</p>
          </section>
        )}

        <section className="code-card">
          <h2>Python</h2>
          <pre>{pythonScript}</pre>
        </section>
      </aside>

      <main className="canvas-panel">
        {error ? (
          <div className="canvas-overlay-error" role="alert">
            <pre>{error}</pre>
          </div>
        ) : null}
        {builtEntry || built === undefined ? (
          shownBuilt && builtEntry ? (
            <>
              <BuiltViewer
                modelKey={builtEntry.id}
                meshPayload={shownBuilt}
                background={SCENE_BG}
                cameraPosition={activeEntry.camera}
                fov={42}
                meshPosition={MESH_SCENE_POSITION}
                meshRotation={CAD_Z_UP_TO_Y_UP}
                treeTitle={isBoards ? activeEntry.title : undefined}
              />
              <nav className="built-downloads" aria-label="Download this model">
                {builtEntry.artifacts.step ? (
                  <a href={builtFileUrl(builtEntry.artifacts.step)} download>
                    STEP
                  </a>
                ) : null}
                {builtEntry.artifacts.glb ? (
                  <a href={builtFileUrl(builtEntry.artifacts.glb)} download>
                    GLB
                  </a>
                ) : null}
              </nav>
            </>
          ) : error ? null : (
            <div className="canvas-status" role="status">
              Loading the model…
            </div>
          )
        ) : (
          <CadbuildrProvider
            baseUrl={kernelApiBaseUrl}
            hubBaseUrl={hubBaseUrl}
            projectKey="electronics"
            {...(sessionToken
              ? { sessionToken }
              : ON_CADBUILDR_SITE
                ? { sessionToken: KEYLESS_TOKEN, fetchImpl: keylessFetch }
                : { keyId: sdkKeyId })}
          >
            <CadbuildrViewer
              dag={dag}
              background={SCENE_BG}
              cameraPosition={activeEntry.camera}
              fov={42}
              meshPosition={MESH_SCENE_POSITION}
              meshRotation={CAD_Z_UP_TO_Y_UP}
              showTree={isBoards}
              treeTitle={activeEntry.title}
              defaultHiddenNodeNames={isBoards ? ["components"] : undefined}
              loading={!runtimeReady}
              loadingLabel={!runtimeReady ? "Loading Python runtime…" : "Rendering…"}
              onRender={(meta) => {
                demoLog("CadbuildrViewer: render ready", meta);
                setError(null);
              }}
              onError={(meshError) => {
                demoError("CadbuildrViewer: render failed", meshError);
                setError(meshError.message);
              }}
            />
          </CadbuildrProvider>
        )}
      </main>
    </div>
  );
}

// Avoid StrictMode here: in dev it double-mounts effects and fires duplicate kernel-api renders.
ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(<App />);
