/**
 * What the page needs to know about where it is served, and the models that
 * were built when the site was published.
 *
 * The same build is published on GitHub Pages (under `/electronics/`) and on
 * `https://cadbuildr--electronics.cadbuildr.io` (at the root), so every URL of a
 * file that ships with the page is resolved against the page itself.
 */

import type { SerializedMeshPayload } from "@cadbuildr/sdk-react";

/** URL of a file that ships next to `index.html`. */
export function siteUrl(path: string): string {
  return new URL(path, document.baseURI).href;
}

/**
 * Foundation 0.4+ has a compiled core, so PyPI has no wheel a browser can
 * install. Each release is also built for Pyodide (wasm) and hosted here.
 */
export const FOUNDATION_VERSION =
  (import.meta.env.VITE_FOUNDATION_VERSION as string | undefined)?.trim() || "0.4.2";
export const FOUNDATION_WHEEL_URL =
  (import.meta.env.VITE_FOUNDATION_WHEEL_URL as string | undefined)?.trim() ||
  "https://storage.googleapis.com/cadbuildr-pyodide-wheels/cadbuildr-foundation/" +
    `cadbuildr_foundation-${FOUNDATION_VERSION}-cp39-abi3-emscripten_4_0_9_wasm32.whl`;

/**
 * kernel-api serves CADbuildr's own project sites
 * (`https://cadbuildr--<project>.cadbuildr.io`) without a key. An SDK key is
 * tied to the exact origins it lists, so the key built into the page is only
 * used elsewhere (GitHub Pages).
 */
export const ON_CADBUILDR_SITE = /^cadbuildr--[a-z0-9-]+\.cadbuildr\.io$/.test(window.location.hostname);

/**
 * `CadbuildrProvider` asks for a key or a token. On a CADbuildr project site
 * it gets this placeholder token and a fetch that leaves the header out.
 */
export const KEYLESS_TOKEN = "cadbuildr-site";
export const keylessFetch: typeof fetch = (input, init) => {
  const headers = new Headers(init?.headers);
  headers.delete("authorization");
  return fetch(input, { ...init, headers });
};

/** One example as `cadbuildr artifact build` wrote it; URLs are relative to the manifest. */
export type BuiltEntry = {
  id: string;
  artifacts: {
    mesh: { url: string };
    glb?: { url: string };
    step?: { url: string };
  };
};
export type BuiltManifest = { version: 1; entries: BuiltEntry[] };

const manifestUrl = (): string => siteUrl("cadbuildr/manifest.json");

/** URL of a file the manifest names. */
export function builtFileUrl(file: { url: string }): string {
  return new URL(file.url, manifestUrl()).href;
}

/**
 * The examples built when the site was published
 * (`cadbuildr artifact build`), or null when this copy of the site has none.
 */
export async function loadBuiltManifest(): Promise<BuiltManifest | null> {
  try {
    const response = await fetch(manifestUrl());
    if (!response.ok) return null;
    const manifest = (await response.json()) as Partial<BuiltManifest>;
    return manifest.version === 1 && Array.isArray(manifest.entries)
      ? (manifest as BuiltManifest)
      : null;
  } catch {
    return null;
  }
}

/** The mesh of a built example, in the shape kernel-api answers. */
export async function loadBuiltMesh(entry: BuiltEntry): Promise<SerializedMeshPayload> {
  const response = await fetch(builtFileUrl(entry.artifacts.mesh));
  if (!response.ok) throw new Error(`The built mesh answered ${response.status}.`);
  return (await response.json()) as SerializedMeshPayload;
}
