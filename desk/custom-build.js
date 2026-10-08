// Builds desk/src from stock Helpdesk's desk/src with desk/src_override laid on top.
// Run before every build and dev server (package.json prebuild / predev).
import fs from "fs-extra";
import path from "path";
import { execSync } from "child_process";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

const helpdeskDeskPath = path.resolve(__dirname, "../../helpdesk/desk");
const srcPath = path.resolve(__dirname, "./src");
const overridePath = path.resolve(__dirname, "./src_override");

// Start clean: copySync only overlays, so files Helpdesk removed or moved would linger.
fs.removeSync(srcPath);
fs.copySync(path.join(helpdeskDeskPath, "src"), srcPath);
console.log("Copied Helpdesk desk/src");

fs.ensureDirSync(overridePath);
fs.copySync(overridePath, srcPath, { filter: (file) => path.basename(file) !== ".gitkeep" });
console.log("Applied desk/src_override");

execSync("yarn install", { stdio: "inherit" });
