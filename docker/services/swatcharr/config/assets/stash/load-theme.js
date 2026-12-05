/*
 * Copyright 2025-2026 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * load-theme.js: Load the current stack palette through the Stash UI plugin.
 */

(() => {
  //
  // Respect the Stash base path when served through a reverse proxy.
  //
  const selection = new URL("plugin/swatcharr/assets/state/selected.css", document.baseURI);

  //
  // Refresh the cached plugin stylesheet when the page loads.
  //
  selection.searchParams.set("v", String(Date.now()));
  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = selection.href;
  document.head.append(stylesheet);
})();
