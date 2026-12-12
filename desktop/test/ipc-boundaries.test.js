"use strict";

/**
 * IPC and network payloads are untrusted. A malformed value must produce our
 * validation error, never a TypeError escaping into the main process.
 */

const assert = require("assert");
const { installerUrl } = require("../electron/installer");
const { categoryOf } = require("../electron/local-tools");
const { fetchManifest, validateManifest } = require("../electron/update-feed");

const ODD = [null, undefined, 0, 3.5, NaN, true, [], {}, "x", "  ", "a\nb", "\u0000"];

for (const value of ODD) {
  // A null options object used to throw synchronously, before the promise and
  // its fail() handler existed.
  const result = fetchManifest(value);
  assert.ok(result && typeof result.then === "function", "fetchManifest must return a promise");

  assert.throws(() => installerUrl(value), (error) => error instanceof Error && error.message !== "");

  assert.strictEqual(categoryOf(value), "其他");
}

assert.strictEqual(categoryOf("report.pdf"), "文档");
assert.strictEqual(categoryOf("photo.PNG"), "图片");

assert.throws(() => validateManifest(null), /无效/);
assert.throws(() => installerUrl(null), /缺少安装包地址/);

console.log("IPC boundary checks passed");
