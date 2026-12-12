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

  //
  // Scope add-ons to the app that loaded this stylesheet.
  //
  document.documentElement.dataset.swatcharrApp = script.dataset.swatcharrApp;
  if (script.dataset.swatcharrInstance === "sonarr-anime") {
    document.documentElement.dataset.swatcharrInstance = "sonarr-anime";
  }

  const filename = script.dataset.swatcharrSelection || "selected.css";
  const selection = new URL(`../state/${filename}`, script.src);

  //
  // NZBGet requires a plain filename. Other apps can recheck the cached selection.
  //
  if (script.dataset.swatcharrApp === "nzbget") {
    //
    // Force a revalidation without a query string on NZBGet's static route.
    //
    fetch(selection, { cache: "no-cache" })
      .then((response) => {
        if (response.ok) {
          attach();
        }
      })
      .catch(() => {});
    return;
  }

  selection.searchParams.set("v", Date.now().toString());
  attach();

  function attach() {
    const stylesheet = document.createElement("link");
    stylesheet.rel = "stylesheet";
    stylesheet.href = selection.href;

    //
    // Place the theme after styles the app adds during navigation.
    //
    document.body.append(stylesheet);
  }
})();
