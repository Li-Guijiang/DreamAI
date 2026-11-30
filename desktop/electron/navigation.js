"use strict";

/** Whether a URL belongs to the app's own origin.
 *
 * A string prefix check is not enough: with an app origin of
 * https://liguijiang.com, both https://liguijiang.com.evil.com and
 * https://liguijiang.com@evil.com start with that string but lead elsewhere.
 * Parsing both sides and comparing origins closes both cases while still
 * allowing every path on the official site.
 *
 * @param {unknown} url
 * @param {unknown} appUrl
 * @returns {boolean}
 */
function isAppOrigin(url, appUrl) {
  try {
    return new URL(String(url)).origin === new URL(String(appUrl)).origin;
  } catch {
    return false;
  }
}

module.exports = { isAppOrigin };
