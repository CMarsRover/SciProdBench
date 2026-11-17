import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(__dirname, "..");
const staticDir = path.resolve(frontendDir, "..", "static");
const publicDir = path.resolve(frontendDir, "public");
const metaPath = path.join(os.tmpdir(), `eulerflow-esbuild-${process.pid}.json`);

function findEsbuildBinary() {
  const scopedDir = path.join(frontendDir, "node_modules", "@esbuild");
  if (fs.existsSync(scopedDir)) {
    for (const pkg of fs.readdirSync(scopedDir)) {
      const candidate = path.join(scopedDir, pkg, "bin", "esbuild");
      if (fs.existsSync(candidate)) {
        return candidate;
      }
    }
  }

  return path.join(frontendDir, "node_modules", ".bin", "esbuild");
}

function toOutputPath(metaKey) {
  return path.isAbsolute(metaKey)
    ? metaKey
    : path.resolve(frontendDir, metaKey);
}

function toAssetUrl(filePath) {
  return `/${path.relative(staticDir, filePath).split(path.sep).join("/")}`;
}

fs.rmSync(staticDir, { recursive: true, force: true });
fs.mkdirSync(staticDir, { recursive: true });

if (fs.existsSync(publicDir)) {
  fs.cpSync(publicDir, staticDir, { recursive: true });
}

const esbuildBin = findEsbuildBinary();
const result = spawnSync(
  esbuildBin,
  [
    "src/main.tsx",
    "--bundle",
    `--outdir=${staticDir}`,
    "--format=esm",
    "--splitting",
    "--jsx=automatic",
    "--loader:.css=css",
    "--minify",
    "--target=es2020",
    "--entry-names=assets/index-[hash]",
    "--chunk-names=assets/chunk-[hash]",
    "--asset-names=assets/[name]-[hash]",
    `--metafile=${metaPath}`,
    '--define:process.env.NODE_ENV="production"',
  ],
  {
    cwd: frontendDir,
    stdio: "inherit",
  },
);

if (result.status !== 0) {
  process.exit(result.status ?? 1);
}

const meta = JSON.parse(fs.readFileSync(metaPath, "utf8"));
fs.rmSync(metaPath, { force: true });

const entry = Object.entries(meta.outputs).find(
  ([, output]) => output.entryPoint === "src/main.tsx",
);

if (!entry) {
  throw new Error("Failed to locate frontend entry output");
}

const [entryKey, entryOutput] = entry;
const jsUrl = toAssetUrl(toOutputPath(entryKey));
const cssUrl = entryOutput.cssBundle
  ? toAssetUrl(toOutputPath(entryOutput.cssBundle))
  : null;

const cssTag = cssUrl
  ? `    <link rel="stylesheet" crossorigin href="${cssUrl}">\n`
  : "";

const html = `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <link rel="icon" type="image/svg+xml" href="/north_star_researcher_logo.svg" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <meta
      name="description"
      content="欧拉 EulerFlow，面向科学研究的文献调研、推理整理与模拟计算工作台。"
    />
    <title>欧拉 EulerFlow</title>
    <script type="module" crossorigin src="${jsUrl}"></script>
${cssTag}  </head>
  <body>
    <div id="root"></div>
  </body>
</html>
`;

fs.writeFileSync(path.join(staticDir, "index.html"), html);
console.log(`Frontend built to ${path.relative(frontendDir, staticDir)}`);
