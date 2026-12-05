/*
  Copyright 2025-2026 Scott Gigawatt

  SPDX-License-Identifier: Apache-2.0

  load-theme.js: Load the current stack palette through the Stash UI plugin.
*/

(() => {
  // Stash sets the document base to its configured path, including behind a reverse proxy.
  const selection = new URL("plugin/plundarrAppearance/assets/state/selected.css", document.baseURI);

  // Stash serves plugin assets as cacheable files. Recheck the selection on each page load.
  selection.searchParams.set("v", String(Date.now()));
  const stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = selection.href;
  document.head.append(stylesheet);
})();
