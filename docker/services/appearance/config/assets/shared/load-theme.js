/*
  Copyright 2025-2026 Scott Gigawatt

  SPDX-License-Identifier: Apache-2.0

  load-theme.js: Load the stack's current palette from this app's own origin.
*/

(() => {
  const script = document.currentScript;

  if (!script) {
    return;
  }

  // The apps cache static content, so each page load must recheck the selection.
  const selection = new URL("../state/selected.css", script.src);
  selection.searchParams.set("v", Date.now().toString());

  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = selection.href;
  document.head.appendChild(stylesheet);
})();
