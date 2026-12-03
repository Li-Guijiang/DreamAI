"use strict";

/**
 * Filename checks for document generation, without installing the heavy
 * docx/xlsx/pptx libraries. Only the exported pure helper is exercised.
 */

const Module = require("module");
const originalLoad = Module._load;

Module._load = function (request, parent, isMain) {
  if (request === "docx" || request === "exceljs" || request === "pptxgenjs") return {};
  return originalLoad.call(this, request, parent, isMain);
};
const docs = require("../electron/documents");
Module._load = originalLoad;

for (const reserved of ["CON", "con.md", "NUL", "COM1.txt", "LPT9"]) {
  const cleaned = docs.sanitizeName(reserved);
  console.log("reserved:", reserved, "->", cleaned);
  if (!cleaned.startsWith("_")) throw new Error(`reserved name not neutralised: ${reserved}`);
}

const cases = [
  ["file.", "file"],
  ["  spaced  ", "spaced"],
  ["normal", "normal"],
  ["", "Dream AI 文档"],
  ["a/b:c", "a-b-c"],
];
for (const [input, expected] of cases) {
  const actual = docs.sanitizeName(input);
  console.log("sanitize:", JSON.stringify(input), "->", JSON.stringify(actual));
  if (actual !== expected) throw new Error(`expected ${expected}, got ${actual}`);
}

console.log("OK");
