/*
 * Copyright 2025-2026 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * swatcharr.js: Preview the local palette and apply a shared preference to this stack.
 */

"use strict";

const form = document.querySelector("#picker");
const themes = document.querySelector("#themes");
const extras = document.querySelector("#extras");
const choices = document.querySelector("#choices");
const addons = document.querySelector("#addon-choices");
const apply = document.querySelector("#apply");
const revert = document.querySelector("#revert");
const statusMessage = document.querySelector("#status");
const viewer = document.querySelector("#viewer");
const selectedPreview = document.querySelector("#selected-preview");
const offline = location.protocol === "file:";

let catalog;
let saved = null;
let draft = { theme: "default", addons: [] };
let busy = true;
let stylesheet = null;
let viewedTheme;
let screenshotIndex = 0;

//
// Show recovery advice when the server confirms why a request failed.
//
class PreferenceError extends Error {}

function copyPreference(preference) {
  return { theme: preference.theme, addons: [...preference.addons] };
}

function themeById(id) {
  return catalog.themes.find((theme) => theme.id === id);
}

function message(text, error = false) {
  statusMessage.dataset.error = String(error);
  statusMessage.textContent = text;
}

function difference() {
  return !saved || saved.theme !== draft.theme || saved.addons.join() !== draft.addons.join();
}

//
// Use the same relative image paths in hosted and offline previews.
//
function previewImage(theme, kind) {
  return `previews/${theme.id}-${kind}.webp`;
}

//
// Keep the saved theme in the header while previewing another palette.
//
function showActiveTheme() {
  const name = document.querySelector("#current");
  const theme = saved && themeById(saved.theme);
  const id = theme?.id || "";

  if (name.dataset.theme === id) {
    return;
  }

  name.dataset.theme = id;
  document.querySelector("#active-banner")?.remove();
  name.hidden = false;
  name.textContent = theme?.name || "Unknown";

  //
  // Keep the text label visible until the saved banner loads.
  //
  if (theme?.screenshots.length) {
    const banner = new Image(144, 32);
    banner.id = "active-banner";
    banner.alt = theme.name;
    banner.onload = () => {
      if (name.dataset.theme === id && !name.hidden) {
        name.after(banner);
        name.hidden = true;
      }
    };
    banner.src = previewImage(theme, "banner");
  }
}

//
// Keep gallery navigation independent of the draft theme.
//
function showScreenshot() {
  const apps = viewedTheme.screenshots;
  const app = apps[screenshotIndex];
  const name = app.charAt(0).toUpperCase() + app.slice(1);
  const image = document.querySelector("#viewer-image") ?? new Image();
  image.id = "viewer-image";
  image.alt = `${name} using the ${viewedTheme.name} theme`;
  image.src = previewImage(viewedTheme, app);
  const caption = document.querySelector("#viewer-caption");
  caption.before(image);
  caption.textContent = `${name} · ${screenshotIndex + 1} of ${apps.length}`;
  document.querySelector("#viewer-nav").hidden = apps.length < 2;
}

function openScreenshots(theme) {
  viewedTheme = theme;
  screenshotIndex = 0;
  document.querySelector("#viewer-title").textContent = `${theme.name} screenshots`;
  showScreenshot();
  viewer.showModal();
}

function moveScreenshot(offset) {
  const count = viewedTheme.screenshots.length;
  screenshotIndex = (screenshotIndex + offset + count) % count;
  showScreenshot();
}

//
// Report stylesheet failures only for the currently selected preview.
//
function previewTheme(theme) {
  theme.swatches.forEach((color, index) => {
    document.documentElement.style.setProperty(["--chip-a", "--chip-b", "--chip-c"][index], color);
  });
  document.querySelector("#selected-name").textContent = theme.name;

  //
  // Native app styling has no shared preview image.
  //
  const hasPreview = theme.screenshots.length > 0;
  document.querySelector(".poster").hidden = hasPreview;
  selectedPreview.hidden = !hasPreview;

  if (hasPreview && selectedPreview.dataset.theme !== theme.id) {
    selectedPreview.dataset.theme = theme.id;
    selectedPreview.setAttribute("aria-label", `View ${theme.name} screenshots`);
    const image = selectedPreview.querySelector("img") ?? new Image();
    image.alt = "";
    image.src = previewImage(theme, theme.screenshots[0]);
    selectedPreview.prepend(image);
  }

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
      message("The palette stylesheet could not load. Check the bundled Swatcharr files.", true);
    }
  });

  stylesheet = link;
  document.head.append(link);
}

//
// Build labeled native controls for keyboard navigation.
//
function renderCatalog() {
  for (const theme of catalog.themes) {
    const card = document.createElement("div");
    const label = document.createElement("label");
    const radio = document.createElement("input");
    const swatch = document.createElement("span");
    const title = document.createElement("span");

    card.className = "choice";
    label.className = "select-theme";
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

    //
    // Keep screenshot browsing separate from palette selection.
    //
    if (theme.screenshots.length) {
      const button = document.createElement("button");
      const banner = document.createElement("img");
      button.type = "button";
      button.className = "theme-banner";
      button.setAttribute("aria-label", `View ${theme.name} screenshots`);
      button.setAttribute("aria-haspopup", "dialog");
      banner.src = previewImage(theme, "banner");
      banner.alt = "";
      button.append(banner);
      button.addEventListener("click", () => openScreenshots(theme));
      card.append(button);
    } else {
      const native = document.createElement("span");
      native.className = "native-banner";
      native.textContent = "Native theme";
      card.append(native);
    }

    label.append(radio, swatch, title);
    card.append(label);
    choices.append(card);
  }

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
  extras.querySelector(".hint").textContent =
    theme.id === "default"
      ? "Choose a theme to enable optional app changes."
      : "Optional changes for individual apps.";
  showActiveTheme();
  form.dataset.dirty = String(difference());
  apply.disabled = busy || !difference();
  revert.hidden = !saved || !difference();
  revert.disabled = busy;
}

async function requestPreference(options = {}) {
  const response = await fetch("/api/theme", { cache: "no-store", ...options });

  if (response.status === 409 && !options.method) {
    return null;
  }

  if (!response.ok) {
    const details = await response.json().catch(() => null);

    if (typeof details?.error === "string") {
      throw new PreferenceError(details.error);
    }

    throw new Error("Could not read or save this stack's theme.");
  }

  const result = await response.json();
  const selectedAddons = result.addons ?? [];

  if (!themeById(result.theme) || !Array.isArray(selectedAddons)) {
    throw new Error("The saved preference is unrecognized.");
  }

  //
  // Ignore saved add-ons for apps removed during regeneration.
  //
  const available = new Set(catalog.addons.map((addon) => addon.id));
  const enabled = [...new Set(selectedAddons.filter((id) => available.has(id)))].sort();
  return { theme: result.theme, addons: enabled };
}

async function initialize() {
  try {
    if (offline) {
      const bundled = globalThis.swatcharrCatalog;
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
        throw new Error("The Swatcharr catalog could not load.");
      }

      catalog = await response.json();

      //
      // Identify this stack when the picker is opened directly.
      //
      if (catalog.preset) {
        document.querySelector("#preset-name").textContent = catalog.preset;
        document.title = `Swatcharr · ${catalog.preset}`;
      }

      //
      // Keep the generic mark visible until the preset badge loads.
      //
      if (catalog.badge) {
        const badge = new Image(48, 48);
        badge.id = "preset-badge";
        badge.alt = "";
        badge.addEventListener("load", () => {
          document.querySelector(".brand-mark").replaceWith(badge);
        });
        badge.src = catalog.badge;
      }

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
  } catch (error) {
    document.querySelector("#current").textContent = "Unavailable";
    document.querySelector("#selected-name").textContent = "Unavailable";
    message(
      error instanceof PreferenceError
        ? error.message
        : "Couldn’t load Swatcharr. Check the picker files and reload this page.",
      true
    );
  }
}

form.addEventListener("change", (event) => {
  const input = event.target;

  if (input.name === "theme") {
    draft.theme = input.value;

    //
    // Clear add-ons when restoring native app styling.
    //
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
  message("Saved theme restored.");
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
  } catch (error) {
    message(
      error instanceof PreferenceError
        ? error.message
        : "Couldn’t confirm the change. Reload this page to check the saved preference.",
      true
    );
  } finally {
    busy = false;
    refreshControls();
  }
});

selectedPreview.addEventListener("click", () => openScreenshots(themeById(draft.theme)));
document.querySelector("#viewer-close").addEventListener("click", () => viewer.close());
document.querySelector("#viewer-prev").addEventListener("click", () => moveScreenshot(-1));
document.querySelector("#viewer-next").addEventListener("click", () => moveScreenshot(1));
viewer.addEventListener("keydown", (event) => {
  if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
    event.preventDefault();
    moveScreenshot(event.key === "ArrowLeft" ? -1 : 1);
  }
});

initialize();
