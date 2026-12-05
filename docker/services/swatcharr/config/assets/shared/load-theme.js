/*
 * Copyright 2025-2026 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * load-theme.js: Load the stack's current palette from this app's own origin.
 */

(() => {
  const script = document.currentScript;

  if (!script) {
    return;
  }

  // App-specific add-ons use this identifier to leave other interfaces alone.
  document.documentElement.dataset.swatcharrApp = script.dataset.swatcharrApp;

  // The apps cache static content, so each page load must recheck the selection.
  const selection = new URL("../state/selected.css", script.src);

  // NZBGet treats query parameters as part of the filename on its static web route.
  if (script.dataset.swatcharrApp !== "nzbget") {
    selection.searchParams.set("v", Date.now().toString());
  }

  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = selection.href;

  // Apps add page styles to the head during navigation. Keep the theme after those rules.
  document.body.append(stylesheet);
})();
