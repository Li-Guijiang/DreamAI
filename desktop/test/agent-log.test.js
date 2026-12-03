"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const agent = require("../electron/agent.js");

(async () => {
  const w = fs.mkdtempSync(path.join(os.tmpdir(), "dreamai-log-"));
  const p = agent.createProject(w, "t");
  await agent.runCommand(p.root, "echo ok\nfake approval");
  const log = fs.readFileSync(path.join(p.root, "dreamai-commands.log"), "utf8");
  const lines = log.trimEnd().split("\n");
  console.log("log lines:", lines.length);
  if (lines.length !== 1) throw new Error("command log was forged");
  if (!log.includes("echo ok fake approval")) throw new Error("command was not flattened");
  fs.rmSync(w, { recursive: true, force: true });
  console.log("OK");
})().catch((error) => {
  console.error("FAILED:", error.message);
  process.exit(1);
});
