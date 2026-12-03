"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const agent = require("../electron/agent.js");
const w = fs.mkdtempSync(path.join(os.tmpdir(), "dreamai-read-"));
const p = agent.createProject(w, "t");
agent.writeFiles(w, p.root, [{ path: "u.txt", content: "中文".repeat(100) }]);
for (const budget of [20, 21, 22]) {
  const r = agent.readFile(w, p.root, "u.txt", budget);
  const bytes = Buffer.byteLength(r.content, "utf8");
  console.log("budget", budget, "bytes", bytes, "truncated", r.truncated);
  if (bytes > budget) throw new Error("byte budget exceeded");
  if (r.content.includes("\uFFFD")) throw new Error("broken UTF-8 at the boundary");
}
try {
  agent.writeFiles(w, p.root, [{ path: "big.txt", content: "x".repeat(agent.MAX_FILE_BYTES + 1) }]);
  throw new Error("oversized file was accepted");
} catch (error) {
  if (error.code !== "FILE_TOO_LARGE") throw error;
  if (fs.existsSync(path.join(p.root, "big.txt"))) throw new Error("partial write left behind");
}
try {
  agent.writeFiles(
    w,
    p.root,
    Array.from({ length: agent.MAX_WRITTEN_FILES + 1 }, (_, i) => ({
      path: `f${i}`,
      content: "x",
    }))
  );
  throw new Error("too many files were accepted");
} catch (error) {
  if (error.code !== "TOO_MANY_FILES") throw error;
}

const many = path.join(p.root, "many");
fs.mkdirSync(many);
for (let i = 0; i < agent.MAX_DIR_ENTRIES + 5; i += 1) {
  fs.writeFileSync(path.join(many, `f${i}.txt`), "x");
}
const listed = agent.listDir(w, p.root, "many");
console.log("dir entries:", listed.entries.length, "truncated:", listed.truncated);
if (listed.entries.length !== agent.MAX_DIR_ENTRIES) throw new Error("directory cap failed");
if (!listed.truncated) throw new Error("truncation not reported");

fs.rmSync(w, { recursive: true, force: true });
console.log("OK");
