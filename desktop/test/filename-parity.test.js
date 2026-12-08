"use strict";

/**
 * Two filename sanitisers live in the desktop process: one in documents.js for
 * generated files, one in local-tools.js for the local-tools panel. They
 * drifted once (the documents copy stripped control and bidi characters, the
 * local-tools copy did not), so this keeps them in step.
 *
 * documents.js requires the heavy docx/xlsx/pptx libraries at load time; they
 * are stubbed here the same way the other desktop tests do it.
 */

const Module = require("module");
const originalLoad = Module._load;

Module._load = function (request, parent, isMain) {
  if (request === "docx" || request === "exceljs" || request === "pptxgenjs") return {};
  return originalLoad.call(this, request, parent, isMain);
};

const documents = require("../electron/documents");
const localTools = require("../electron/local-tools");

const CASES = [
  "plain.txt",
  "报表.xlsx",
  "a/b:c",
  "CON",
  "con.md",
  "NUL",
  "file. ",
  "  spaced  ",
  "",
  "a\u202Eb.txt",
  "\u0000x",
  "a\u200fb",
  "报表\u202Etxt.exe",
];

for (const input of CASES) {
  const fromDocuments = documents.sanitizeName(input);
  const fromTools = localTools.sanitizeFilename(input);

  // Length limits differ by design (60 vs 80), so compare on the same prefix.
  const shortest = Math.min(fromDocuments.length, fromTools.length);
  if (fromDocuments.slice(0, shortest) !== fromTools.slice(0, shortest)) {
    throw new Error(
      `sanitisers disagree for ${JSON.stringify(input)}: ` +
        `${JSON.stringify(fromDocuments)} vs ${JSON.stringify(fromTools)}`,
    );
  }
  // Control characters and bidi overrides must never survive either one.
  if (/[\u0000-\u001f\u007f\u202a-\u202e]/.test(fromTools)) {
    throw new Error(`local-tools kept a control character for ${JSON.stringify(input)}`);
  }
}

console.log("OK");
