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

// A model spec must not be able to request an unbounded document.
const huge = docs.normalize({
  type: "md",
  sections: Array.from({ length: 1000 }, (_, i) => ({
    heading: `h${i}`,
    paragraphs: Array.from({ length: 1000 }, (_, j) => `p${j}`),
  })),
  slides: Array.from({ length: 1000 }, () => ({ bullets: ["x"] })),
  sheets: Array.from({ length: 1000 }, () => ({ headers: ["a"], rows: [["b"]] })),
  title: "t",
});
console.log(
  "bounded spec:",
  huge.sections.length,
  huge.slides.length,
  huge.sheets.length,
  huge.sections[0].paragraphs.length
);
if (huge.sections.length !== 200) throw new Error("section cap failed");
if (huge.slides.length !== 200) throw new Error("slide cap failed");
if (huge.sheets.length !== 50) throw new Error("sheet cap failed");
if (huge.sections[0].paragraphs.length !== 500) throw new Error("paragraph cap failed");
if (huge.sections[0].heading.length > 20000) throw new Error("field cap failed");

console.log("OK");
