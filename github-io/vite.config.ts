import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

import { LOCAL_PCB_URL_SEGMENT, LOCAL_PCB_WHEEL_FILE } from "./src/pcbLocal";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

/** Dev-only: stream the wheel from `../dist/` (run `uv build` in the pcb package dir). */
function serveLocalPcbWheelFromDist(): Plugin {
  return {
    name: "serve-local-pcb-wheel-from-dist",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const pathname = req.url?.split("?")[0] ?? "";
        const tail = `/${LOCAL_PCB_URL_SEGMENT}/${LOCAL_PCB_WHEEL_FILE}`;
        if (!pathname.endsWith(tail)) {
          next();
          return;
        }
        const wheelPath = path.resolve(__dirname, "..", "dist", LOCAL_PCB_WHEEL_FILE);
        if (!fs.existsSync(wheelPath)) {
          res.statusCode = 404;
          res.setHeader("Content-Type", "text/plain; charset=utf-8");
          res.end(
            `Missing PCB wheel at ${wheelPath}.\nRun: uv build in the Python package directory (parent of github-io/)`
          );
          return;
        }
        res.setHeader("Content-Type", "application/octet-stream");
        fs.createReadStream(wheelPath).pipe(res);
      });
    },
  };
}

/** Build: stop when the wheel the page will ask for is not in `public/` (a stale name in `src/pcbLocal.ts`). */
function requirePcbWheelInPublic(): Plugin {
  return {
    name: "require-pcb-wheel-in-public",
    apply: "build",
    buildStart() {
      const wheelPath = path.resolve(__dirname, "public", LOCAL_PCB_URL_SEGMENT, LOCAL_PCB_WHEEL_FILE);
      if (!fs.existsSync(wheelPath) && !process.env.VITE_PCB_PACKAGE_WHEEL_URL) {
        this.error(`Missing ${wheelPath}. Build the wheel into public/local-pcb/ and keep src/pcbLocal.ts on the package version.`);
      }
    },
  };
}

export default defineConfig({
  // Relative, so one build is served at a domain root (cadbuildr.io) or under a path (GitHub Pages).
  base: (process.env.VITE_APP_BASE_PATH as string | undefined) ?? "./",
  plugins: [react(), serveLocalPcbWheelFromDist(), requirePcbWheelInPublic()],
  server: {
    host: "0.0.0.0",
    port: 3008,
  },
  build: {
    outDir: "dist",
  },
});
