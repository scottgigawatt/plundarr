#
# Copyright 2026-2027 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# buildx-api-range.awk: Report the local daemon's API range and check an optional pin.
#
# Usage: awk -v require_pin=1 -v pin=1.43 -f scripts/awk/buildx-api-range.awk <daemon-version-fields>
#

#
# Docker reports the engine version followed by its minimum and maximum API
# versions. Save one complete record before reporting success to the caller.
#
NF == 3 && $2 ~ /^[0-9]+\.[0-9]+$/ && $3 ~ /^[0-9]+\.[0-9]+$/ {
  engine = $1
  minimum = $2
  maximum = $3
}

END {

  # Reject empty or multiline responses separately from an incompatible pin.
  if (NR != 1 || engine == "") exit 1
  printf "Docker Engine %s | server API %s | minimum API %s\n", engine, maximum, minimum

  #
  # A read-only check only reports the range. During installation all three
  # versions must use API major 1. Compare their minor components as integers
  # so that 1.9 sorts before 1.43.
  #
  if (require_pin) {
    if (pin !~ /^1\.[0-9]+$/ || minimum !~ /^1\.[0-9]+$/ || maximum !~ /^1\.[0-9]+$/) exit 2
    minor = substr(pin, 3) + 0
    if (minor < substr(minimum, 3) + 0 || minor > substr(maximum, 3) + 0) exit 2
  }
}
