import { cp, mkdir, copyFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const appRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const projectRoot = path.resolve(appRoot, "..");
const publicRoot = path.join(appRoot, "public");

await mkdir(path.join(publicRoot, "assets"), { recursive: true });
await cp(path.join(projectRoot, "assets", "images"), path.join(publicRoot, "assets", "images"), { recursive: true, force: true });
await cp(path.join(projectRoot, "assets", "fonts"), path.join(publicRoot, "assets", "fonts"), { recursive: true, force: true });
await cp(path.join(projectRoot, "assets", "css", "titkul-tailwind.css"), path.join(publicRoot, "assets", "css", "titkul-tailwind.css"), { recursive: true, force: true });
await cp(path.join(projectRoot, "assets", "css", "titkul-landing-intro.css"), path.join(publicRoot, "assets", "css", "titkul-landing-intro.css"), { recursive: true, force: true });
await cp(path.join(projectRoot, "assets", "css", "titkul-live.css"), path.join(publicRoot, "assets", "css", "titkul-live.css"), { recursive: true, force: true });
await copyFile(
  path.join(projectRoot, "assets", "css", "font-awesome.css"),
  path.join(publicRoot, "assets", "css", "font-awesome.css"),
);
await mkdir(path.join(publicRoot, "deliverables", "titkul-ui-redesign"), { recursive: true });
await copyFile(
  path.join(projectRoot, "deliverables", "titkul-ui-redesign", "tailwind.css"),
  path.join(publicRoot, "deliverables", "titkul-ui-redesign", "tailwind.css"),
);

console.log("Synced public website CSS, fonts, and images into the isolated React app.");
