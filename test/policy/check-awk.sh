#!/bin/sh

#
# Copyright 2026-2027 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# check-awk.sh: Check standalone AWK source for syntax and portability warnings.
#
# Purpose: Compile each filter separately so its BEGIN and END rules never run.
#
# Usage: test/policy/check-awk.sh FILE.awk [FILE.awk ...]
#

set -eu

#
# Older releases execute actions during pretty-printing. Probe with a harmless
# exit statement before passing any repository program to the installed binary.
#
if ! gawk --sandbox --pretty-print=/dev/null 'BEGIN { exit 1 }' </dev/null 2>/dev/null; then
    printf '%s\n' 'Install GNU awk 5 or later (gawk) and rerun the AWK lint check.' >&2
    exit 1
fi

#
# GNU awk's pretty-print mode parses the program without executing its actions.
# Discard the generated listing and fail on the first syntax error or lint warning.
#
for file do
    gawk --sandbox --lint=fatal --pretty-print=/dev/null -f "$file" </dev/null
done
