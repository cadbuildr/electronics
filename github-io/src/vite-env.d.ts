/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Optional override for JSON/STL kernel-api origin (e.g. http://127.0.0.1:8087 for local kernel-api). */
  readonly VITE_KERNEL_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

/** Wheel filename of the package version in `pyproject.toml` (vite.config.ts). */
declare const __PCB_WHEEL_FILE__: string;
/** Wheels of the maker packages the examples import, in `public/local-pcb/` (vite.config.ts). */
declare const __MAKER_WHEEL_FILES__: string[];
