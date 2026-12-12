"use strict";

/** Update URLs come from the network; a bad manifest must fail closed. */

const assert = require("assert");
const { installerUrl } = require("../electron/installer");
const { validateManifest } = require("../electron/update-feed");

const good = {
  version: "1.4.0",
  file: "DreamAI-Setup-1.4.0.exe",
  sha256: "a".repeat(64),
  size: 1024,
  notes: "test",
};

assert.strictEqual(validateManifest(good).version, "1.4.0");

// The download URL is built from the manifest file name against a fixed host.
const url = installerUrl(validateManifest(good));
assert.strictEqual(url.protocol, "https:");
assert.strictEqual(url.hostname, "liguijiang.com");
assert.ok(url.pathname.endsWith(good.file));

for (const bad of [null, undefined, 0, 3.5, true, [], {}, "", "  ", "x"]) {
  assert.throws(() => installerUrl(bad), (error) => error instanceof Error, `installerUrl(${bad})`);
}

// Absolute URLs to other hosts, and traversal, must not redirect the download.
assert.throws(() => installerUrl({ ...good, file: "https://evil.test/x.exe" }), /无效/);
assert.throws(() => installerUrl({ ...good, file: "../../evil.exe" }), /无效/);

console.log("installer URL checks passed");
