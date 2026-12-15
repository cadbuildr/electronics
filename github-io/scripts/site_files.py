"""Copy the built examples a project site can hold into the site.

A CADbuildr project site holds 50 MB in all and 10 MB a file. `cadbuildr
artifact build` writes every example; this copies them into the site smallest
first until the budget is used, and writes a manifest of the ones it copied.
An example left out is still on the page: it is built in the visitor's
browser instead, as it was before.

    python github-io/scripts/site_files.py BUILD_DIR SITE_DIR --budget-mb 40
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

FILE_LIMIT = 10 * 1024 * 1024


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "build", type=Path, help="Folder `cadbuildr artifact build` wrote."
    )
    parser.add_argument("site", type=Path, help="Folder of the site to copy into.")
    parser.add_argument("--budget-mb", type=float, required=True)
    parser.add_argument(
        "--thumbnails",
        type=Path,
        help="Also copy every example's thumbnail here, as <id>.png.",
    )
    args = parser.parse_args()

    manifest = json.loads((args.build / "manifest.json").read_text())
    entries = manifest["entries"]

    def files(entry: dict) -> list[int]:
        return [
            (args.build / a["url"]).stat().st_size for a in entry["artifacts"].values()
        ]

    if args.thumbnails:
        args.thumbnails.mkdir(parents=True, exist_ok=True)
        for entry in entries:
            thumbnail = entry["artifacts"].get("thumbnail")
            if thumbnail:
                shutil.copyfile(
                    args.build / thumbnail["url"],
                    args.thumbnails / f"{entry['id']}.png",
                )

    budget = args.budget_mb * 1024 * 1024
    kept: set[str] = set()
    used = 0
    for entry in sorted(entries, key=lambda e: sum(files(e))):
        sizes = files(entry)
        if max(sizes) > FILE_LIMIT or used + sum(sizes) > budget:
            continue
        used += sum(sizes)
        kept.add(entry["id"])

    shutil.rmtree(args.site, ignore_errors=True)
    args.site.mkdir(parents=True)
    for entry in entries:
        if entry["id"] in kept:
            shutil.copytree(args.build / entry["id"], args.site / entry["id"])
    manifest["entries"] = [e for e in entries if e["id"] in kept]
    if manifest.get("default") not in kept:
        manifest["default"] = (
            manifest["entries"][0]["id"] if manifest["entries"] else None
        )
    (args.site / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    left = [e["id"] for e in entries if e["id"] not in kept]
    print(
        f"Site gets {len(kept)} of {len(entries)} built examples, {used / 1048576:.1f} MB."
    )
    if left:
        print(
            "Built in the browser instead (too large for the site): " + ", ".join(left)
        )


if __name__ == "__main__":
    main()
