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
fs.rmSync(w, { recursive: true, force: true });
console.log("OK");
