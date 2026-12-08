import { copyFile, lstat, mkdir, realpath, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

if (!process.argv[2]) throw new Error("Provide a new release directory.");
const repository = await realpath(fileURLToPath(new URL("..", import.meta.url)));
const release = resolve(process.argv[2]);
const output = join(release, ".vercel", "output");
const staticFiles = join(output, "static");
const files = ["index.html", "styles.css", "preview.js", "report.json"];

await mkdir(release);
await mkdir(staticFiles, { recursive: true });
for (const file of files) {
  const source = join(repository, "preview", file);
  if ((await realpath(source)) !== source || !(await lstat(source)).isFile()) {
    throw new Error(`Expected an ordinary preview file: ${file}`);
  }
  await copyFile(source, join(staticFiles, file));
}
await writeFile(join(output, "config.json"), JSON.stringify({
  version: 3,
  routes: [{ src: "^/$", dest: "/index.html" }],
}));
console.log(release);
