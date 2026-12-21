// Sandbox entrypoint: copy PREDICTED.json into the output directory.
// The output directory is MAKEFUN_OUTPUT_DIR when set, else /output.
import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const outputDir = process.env.MAKEFUN_OUTPUT_DIR || "/output";
mkdirSync(outputDir, { recursive: true });
copyFileSync(join(root, "PREDICTED.json"), join(outputDir, "PREDICTED.json"));
