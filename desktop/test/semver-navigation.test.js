"use strict";

/** Navigation must not treat a lookalike origin as the app's own page. */

const assert = require("assert");
const { isAppOrigin } = require("../electron/navigation");
const { compare, isNewer, isPrerelease, normalize, parse } = require("../electron/semver");

const app = "https://liguijiang.com/desktop/index.html";

assert.strictEqual(isAppOrigin("https://liguijiang.com/docs.html", app), true);
assert.strictEqual(isAppOrigin("http://liguijiang.com/docs.html", app), false);
assert.strictEqual(isAppOrigin("https://liguijiang.com.evil.test/", app), false);
assert.strictEqual(isAppOrigin("javascript:alert(1)", app), false);
assert.strictEqual(isAppOrigin("", app), false);
assert.strictEqual(isAppOrigin(null, app), false);

assert.strictEqual(normalize("v1.2.3"), "1.2.3");
assert.strictEqual(normalize(" 1.2.3 "), "1.2.3");
assert.strictEqual(parse("1.2"), null);
assert.strictEqual(parse("abc"), null);
assert.strictEqual(parse(null), null);

assert.strictEqual(compare("1.2.3", "1.2.2") > 0, true);
assert.strictEqual(compare("1.2.3", "1.2.3") === 0, true);
assert.strictEqual(isNewer("1.3.0", "1.2.9"), true);
assert.strictEqual(isNewer("1.2.9", "1.3.0"), false);
assert.strictEqual(isNewer("abc", "1.0.0"), false);

assert.strictEqual(isPrerelease("1.2.3-beta.1"), true);
assert.strictEqual(isPrerelease("1.2.3"), false);
assert.strictEqual(isPrerelease(null), false);

console.log("semver and navigation checks passed");
