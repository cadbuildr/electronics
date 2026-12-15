// Writes each example of src/examples.json as .examples/<id>.py, the files
// `cadbuildr artifact build` turns into the meshes the page shows.
import fs from "node:fs";

const { examples } = JSON.parse(
  fs.readFileSync(new URL("../src/examples.json", import.meta.url), "utf8")
);
const out = new URL("../.examples/", import.meta.url);
fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out, { recursive: true });
for (const example of examples) {
  fs.writeFileSync(new URL(`${example.id}.py`, out), `${example.python.trimEnd()}\n`);
}
console.log(`Wrote ${examples.length} examples to github-io/.examples/`);
