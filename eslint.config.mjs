/*
 * Copyright 2025-2026 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * eslint.config.mjs: Check browser scripts and Node.js tooling for JavaScript errors.
 */

import js from "@eslint/js";
import globals from "globals";

export default [
  //
  // Generated deployments, documentation and local previews contain third-party scripts.
  //
  { ignores: ["dist/**", "site/**", ".venv*/**", "generated_images/**"] },
  js.configs.recommended,

  //
  // Service and documentation scripts run in the browser without Node.js globals.
  //
  {
    files: ["docker/services/**/*.js", "docs/assets/js/**/*.js"],
    languageOptions: { sourceType: "script", globals: globals.browser }
  },

  //
  // Node.js configuration and helper modules have their own runtime globals.
  //
  {
    files: ["**/*.{cjs,mjs}"],
    languageOptions: { globals: globals.nodeBuiltin }
  }
];
