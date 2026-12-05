/*
 * Copyright 2025-2026 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * appearance.js: Preview the local palette and apply a shared preference to this stack.
 */

"use strict";

const form = document.querySelector("#picker");
const themes = document.querySelector("#themes");
const extras = document.querySelector("#extras");
const choices = document.querySelector("#choices");
const addons = document.querySelector("#addon-choices");
const apply = document.querySelector("#apply");
const revert = document.querySelector("#revert");
const status = document.querySelector("#status");
const offline = location.protocol === "file:";

let catalog;
let saved = null;
let draft = { theme: "default", addons: [] };
let busy = true;
let stylesheet = null;

// Keep changes in memory until the operator applies them, including in the offline demo.
function copyPreference(preference) {
  return { theme: preference.theme, addons: [...preference.addons] };
}

function themeById(id) {
  return catalog.themes.find((theme) => theme.id === id);
}

function message(text, error = false) {
  status.dataset.error = String(error);
  status.textContent = text;
}

function difference() {
  return !saved || saved.theme !== draft.theme || saved.addons.join() !== draft.addons.join();
}

// Each preview references a bundled stylesheet on the current origin. Ignore late load errors.
function previewTheme(theme) {
  theme.swatches.forEach((color, index) => {
    document.documentElement.style.setProperty(["--chip-a", "--chip-b", "--chip-c"][index], color);
  });
  document.querySelector("#selected-name").textContent = theme.name;

  if (stylesheet?.dataset.theme === theme.id) {
    return;
  }

  stylesheet?.remove();
  stylesheet = null;

  if (theme.id === "default") {
    return;
  }

  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.dataset.theme = theme.id;
  const base = offline ? "../assets/shared/" : "/assets/shared/";
  link.href = base + encodeURIComponent(theme.id) + ".css";

  link.addEventListener("error", () => {
    if (stylesheet === link) {
      message("The palette stylesheet could not load. Check the bundled appearance files.", true);
    }
  });

  stylesheet = link;
  document.head.append(link);
}

// Native radio and checkbox controls retain their labels and keyboard navigation as the page changes.
function renderCatalog() {
  for (const theme of catalog.themes) {
    const label = document.createElement("label");
    const radio = document.createElement("input");
    const swatch = document.createElement("span");
    const title = document.createElement("span");

    label.className = "choice";
    radio.type = "radio";
    radio.name = "theme";
    radio.value = theme.id;
    swatch.className = "swatch";
    swatch.setAttribute("aria-hidden", "true");
    title.className = "choice-name";
    title.textContent = theme.name;

    for (const color of theme.swatches) {
      const strip = document.createElement("i");
      strip.style.backgroundColor = color;
      swatch.append(strip);
    }

    label.append(radio, swatch, title);
    choices.append(label);
  }

  // The running picker receives only the integrations and add-ons present in this generated stack.
  for (const addon of catalog.addons) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    const details = document.createElement("span");
    const title = document.createElement("strong");
    const info = document.createElement("small");

    label.className = "extra";
    input.type = "checkbox";
    input.name = "addon";
    input.value = addon.id;
    title.textContent = addon.name;
    info.textContent = [addon.apps.join(", "), addon.description].filter(Boolean).join(" · ");
    details.append(title, info);
    label.append(input, details);
    addons.append(label);
  }

  extras.hidden = catalog.addons.length === 0;
  const appList = document.querySelector("#apps");

  for (const name of catalog.apps) {
    const item = document.createElement("li");
    item.textContent = name;
    appList.append(item);
  }

  document.querySelector("#coverage").hidden = catalog.apps.length === 0;
}

function refreshControls() {
  const theme = themeById(draft.theme);
  previewTheme(theme);

  for (const input of choices.querySelectorAll("input")) {
    input.checked = input.value === draft.theme;
  }

  for (const input of addons.querySelectorAll("input")) {
    input.checked = draft.addons.includes(input.value);
  }

  themes.disabled = busy;
  extras.disabled = busy || theme.id === "default";
  document.querySelector(".hint").textContent =
    theme.id === "default"
      ? "Choose a theme to enable optional app changes."
      : "Optional changes for individual apps.";
  document.querySelector("#current").textContent = saved ? themeById(saved.theme).name : "Unknown";
  form.dataset.dirty = String(difference());
  apply.disabled = busy || !difference();
  revert.hidden = !saved || !difference();
  revert.disabled = busy;
}

// Validate the server's selection against the same catalog used to build the controls.
async function requestPreference(options = {}) {
  const response = await fetch("/api/theme", { cache: "no-store", ...options });

  if (response.status === 409 && !options.method) {
    return null;
  }

  if (!response.ok) {
    throw new Error("Could not read or save this stack's appearance.");
  }

  const result = await response.json();
  const selectedAddons = result.addons ?? [];

  if (!themeById(result.theme) || !Array.isArray(selectedAddons)) {
    throw new Error("The saved preference is unrecognized.");
  }

  // A regenerated project may retain a preference for an app that has since been deselected.
  const available = new Set(catalog.addons.map((addon) => addon.id));
  const enabled = [...new Set(selectedAddons.filter((id) => available.has(id)))].sort();
  return { theme: result.theme, addons: enabled };
}

async function initialize() {
  try {
    if (offline) {
      const bundled = globalThis.appearanceCatalog;
      catalog = { ...bundled, apps: Object.values(bundled.apps) };
      document.querySelector("#local-tag").hidden = false;
      document.querySelector("#intro").textContent =
        "Try a palette on this page. Your stacks stay unchanged.";
      apply.textContent = "Apply to preview";
      document.querySelector("#coverage summary").textContent = "Apps supported by the picker";
      saved = copyPreference(draft);
    } else {
      const response = await fetch("/api/catalog", { cache: "no-store" });

      if (!response.ok) {
        throw new Error("The appearance catalog could not load.");
      }

      catalog = await response.json();
      saved = await requestPreference();
    }

    renderCatalog();

    if (saved) {
      draft = copyPreference(saved);
    } else {
      message("Choose a theme and apply it to replace the unrecognized saved preference.", true);
    }

    busy = false;
    refreshControls();
  } catch {
    document.querySelector("#current").textContent = "Unavailable";
    document.querySelector("#selected-name").textContent = "Unavailable";
    message("Couldn’t load Appearance. Check the picker files and reload this page.", true);
  }
}

form.addEventListener("change", (event) => {
  const input = event.target;

  if (input.name === "theme") {
    draft.theme = input.value;

    // App default fully restores the native appearance, including any optional add-ons.
    if (input.value === "default") {
      draft.addons = [];
    }
  } else if (input.name === "addon") {
    draft.addons = [...addons.querySelectorAll("input:checked")].map((addon) => addon.value).sort();
  }

  message(difference() ? "Previewing changes." : "");
  refreshControls();
});

revert.addEventListener("click", () => {
  draft = copyPreference(saved);
  message("Saved appearance restored.");
  refreshControls();
  choices.querySelector("input:checked").focus();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  if (apply.disabled) {
    return;
  }

  busy = true;
  refreshControls();
  message("Saving…");

  try {
    saved = offline
      ? copyPreference(draft)
      : await requestPreference({
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(draft)
        });
    draft = copyPreference(saved);
    message(offline ? "Applied to this preview." : "Saved. Reload your apps to see the change.");
  } catch {
    message("Couldn’t confirm the change. Reload this page to check the saved preference.", true);
  } finally {
    busy = false;
    refreshControls();
  }
});

initialize();
