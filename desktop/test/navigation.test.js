"use strict";

const assert = require("assert");
const { isAppOrigin } = require("../electron/navigation");

const APP = "https://liguijiang.com";

// 1. Every path on the official site is allowed.
assert.strictEqual(isAppOrigin(APP, APP), true);
assert.strictEqual(isAppOrigin(`${APP}/download.html`, APP), true);
assert.strictEqual(isAppOrigin(`${APP}/docs/adr`, APP), true);

// 2. A lookalike hostname is refused.
assert.strictEqual(isAppOrigin("https://liguijiang.com.evil.example", APP), false);
assert.strictEqual(isAppOrigin(`https://${APP.slice(8)}@evil.example/`, APP), false);

// 3. A different scheme or port is refused.
assert.strictEqual(isAppOrigin("http://liguijiang.com", APP), false);
assert.strictEqual(isAppOrigin("https://liguijiang.com:8443", APP), false);

// 4. Malformed values never allow navigation.
assert.strictEqual(isAppOrigin("not a url", APP), false);
assert.strictEqual(isAppOrigin(null, APP), false);
assert.strictEqual(isAppOrigin(APP, null), false);
