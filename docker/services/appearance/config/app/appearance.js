/*
 * Copyright 2025-2026 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * appearance.js: Preview palettes and save the stack-wide theme selection.
 */

"use strict";

const picker = document.querySelector("#picker");
const palettes = document.querySelector("#palettes");
const apply = document.querySelector("#apply");
const current = document.querySelector("#current");
const status = document.querySelector("#status");
const sample = document.querySelector("#sample");
const choices = [...picker.querySelectorAll("input[name=theme]")];
const appButtons = [...document.querySelectorAll("button[data-app]")];
const offline = window.location.protocol === "file:";
const names = { default: "App default", nord: "Nord", dracula: "Dracula", hotline: "Hotline" };

// These fictional libraries let operators compare app colors without reading media records.
const libraries = {
  radarr: {
    name: "Radarr",
    section: "Movies",
    titles: [
      ["Northern Lights", "2024"],
      ["Signal Coast", "2021"],
      ["After the Tide", "2019"]
    ]
  },
  sonarr: {
    name: "Sonarr",
    section: "Series",
    titles: [
      ["Harbor Watch", "3 seasons"],
      ["The Cartographers", "2 seasons"],
      ["Night Passage", "1 season"]
    ]
  }
};

let active = null;
let selected = "default";
let app = "radarr";

function message(text, error = false) {
  status.dataset.error = String(error);
  status.textContent = text;
}

function updateControls() {
  current.textContent = active === null ? "" : "Current: " + names[active];
  apply.disabled = palettes.disabled || selected === active;
}

// Build a small, inert library sample. Choosing an app affects only this illustration.
function renderSample() {
  const library = libraries[app];
  sample.dataset.app = app;
  picker.querySelector('[data-palette="default"]').dataset.app = app;
  sample.dataset.palette = selected;
  document.querySelector("#app-name").textContent = library.name;
  document.querySelector("#nav-library").textContent = library.section;
  document.querySelector("#library-title").textContent = library.section;
  document.querySelector("#palette-name").textContent = names[selected];
  const titles = document.querySelector("#titles");

  titles.replaceChildren();
  for (const [title, detail] of library.titles) {
    const row = document.createElement("div");
    row.className = "sample-row";
    const name = document.createElement("span");
    name.textContent = title;
    const metadata = document.createElement("small");
    metadata.textContent = detail;
    row.append(name, metadata);
    titles.append(row);
  }

  for (const button of appButtons) {
    button.setAttribute("aria-pressed", String(button.dataset.app === app));
  }
}

async function requestTheme(options = {}) {
  const response = await fetch("/api/theme", { cache: "no-store", ...options });
  // A readable but unrecognized selection can be repaired by applying a listed theme.
  if (response.status === 409 && !options.method) {
    return null;
  }

  if (!response.ok) {
    throw new Error("Could not access the stack preference.");
  }

  const result = await response.json();
  if (!result || typeof result.theme !== "string" || !Object.hasOwn(names, result.theme)) {
    throw new Error("The server returned an unknown palette.");
  }

  return result.theme;
}

async function initialize() {
  // The local file preview never contacts a stack or writes a preference to disk.
  if (offline) {
    document.querySelector("#local-tag").hidden = false;
    document.querySelector("#intro").textContent =
      "Try each palette here. Your running stack won’t change.";
    apply.textContent = "Apply to preview";
  }

  try {
    active = offline ? "default" : await requestTheme();
    selected = active ?? "default";

    if (active === null) {
      message(
        "The saved theme is unrecognized. Choose a palette and apply it to replace the selection.",
        true
      );
    }

    choices.find((radio) => radio.value === selected).checked = true;
    palettes.disabled = false;
  } catch {
    message(
      "Couldn’t load the current theme. Check the Appearance service and reload this page.",
      true
    );
  }

  renderSample();
  updateControls();
}

picker.addEventListener("change", (event) => {
  selected = event.target.value;
  message("");
  renderSample();
  updateControls();
});

for (const button of appButtons) {
  button.addEventListener("click", () => {
    app = button.dataset.app;
    renderSample();
  });
}

picker.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (apply.disabled) {
    return;
  }

  palettes.disabled = true;
  updateControls();
  message(offline ? "" : "Saving the stack theme…");
  try {
    active = offline
      ? selected
      : await requestTheme({
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ theme: selected })
        });

    message(
      offline ? "Applied to this preview." : "Theme saved. Reload your open apps to see the change."
    );
  } catch {
    message("Couldn’t confirm the change. Reload this page to check the current theme.", true);
  } finally {
    palettes.disabled = false;
    updateControls();
  }
});

initialize();
