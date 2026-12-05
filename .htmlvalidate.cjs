/*
 * Copyright 2025-2026 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * .htmlvalidate.cjs: Check HTML structure, accessible markup and document references.
 */

//
// Prettier owns formatting. Keep HTML validation and complete-document checks enabled.
//
module.exports = {
  root: true,
  extends: ["html-validate:recommended", "html-validate:document", "html-validate:prettier"],

  //
  // Bundled scripts and styles also load from disk. Require integrity hashes on external resources.
  //
  rules: { "require-sri": ["error", { target: "crossorigin" }] }
};
