/*
 * Copyright 2025-2026 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * stylelint.config.cjs: Check project and bundled CSS for errors that affect browser rendering.
 */

module.exports = {
  rules: {
    //
    // Check imports and conditional rules, including the scopes that isolate application add-ons.
    //
    "at-charset-rule-no-invalid": true,
    "at-rule-descriptor-no-unknown": true,
    "at-rule-descriptor-value-no-unknown": true,
    "at-rule-no-unknown": true,
    "at-rule-prelude-no-invalid": true,
    "media-feature-name-no-unknown": true,
    "media-feature-name-value-no-unknown": true,
    "media-query-no-invalid": true,
    "no-duplicate-at-import-rules": true,
    "no-invalid-position-at-import-rule": true,

    //
    // Validate selectors and animation blocks while allowing application-specific class names.
    //
    "block-no-empty": true,
    "keyframe-block-no-duplicate-selectors": true,
    "keyframe-declaration-no-important": true,
    "selector-no-invalid": true,
    "selector-pseudo-class-no-unknown": true,
    "selector-pseudo-element-no-unknown": true,

    //
    // Check declarations within each rule. Consecutive alternatives let browsers choose a supported value.
    //
    "annotation-no-unknown": true,
    "custom-property-no-missing-var-function": true,
    "declaration-block-no-duplicate-custom-properties": true,
    "declaration-block-no-duplicate-properties": [
      true,
      { ignore: ["consecutive-duplicates-with-different-values"] }
    ],
    "declaration-block-no-shorthand-property-overrides": true,
    "declaration-property-value-no-unknown": true,
    "no-invalid-position-declaration": true,
    "property-no-unknown": true,

    //
    // Catch malformed colors, functions and values across the picker, app themes and documentation.
    //
    "color-no-invalid-hex": true,
    "font-family-no-duplicate-names": true,
    "function-calc-no-unspaced-operator": true,
    "function-linear-gradient-no-nonstandard-direction": true,
    "function-no-unknown": true,
    "named-grid-areas-no-invalid": true,
    "string-no-newline": true,
    "syntax-string-no-invalid": true,
    "unit-no-unknown": true,
    "value-no-invalid": true,

    //
    // Catch accidental JavaScript comments and invisible whitespace in hand-edited stylesheets.
    //
    "comment-no-empty": true,
    "no-invalid-double-slash-comments": true,
    "no-irregular-whitespace": true
  }
};
