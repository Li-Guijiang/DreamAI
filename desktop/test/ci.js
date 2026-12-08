"use strict";

/**
 * Desktop checks that need no native module and no running Electron shell.
 * Called from CI with `node desktop/test/ci.js`.
 *
 * Each suite runs in its own child process: several of them are asynchronous
 * and call `process.exit(1)` on failure, so requiring them in-process would
 * let the runner finish before their assertions completed.
 */

const path = require("path");
const { spawnSync } = require("child_process");

// Deliberately excluded:
//  - documents.test.js needs docx/exceljs/pptxgenjs, which CI does not install;
//    the pure helpers it exercises are covered by documents-filenames.test.js.
//  - e2e.js, doc-e2e.js and code-real.js drive a live Electron window.
//  - sample.js is a fixture, not a test.
const suites = [
  "local-tools.test.js",
  "documents-filenames.test.js",
  "filename-parity.test.js",
  "agent-read.test.js",
  "agent-log.test.js",
  "update.test.js",
  "update-schedule.test.js",
  "update-feed.test.js",
  "update-service.test.js",
  "protocol.test.js",
  "navigation.test.js",
];

for (const suite of suites) {
  console.log(`--- ${suite}`);
  const result = spawnSync(process.execPath, [path.join(__dirname, suite)], {
    stdio: "inherit",
  });
  if (result.error) {
    console.error(`desktop ci: cannot run ${suite}: ${result.error.message}`);
    process.exit(1);
  }
  if (result.status !== 0) {
    console.error(`desktop ci: FAILED at ${suite} (exit ${result.status})`);
    process.exit(1);
  }
}
console.log("desktop ci: OK");
