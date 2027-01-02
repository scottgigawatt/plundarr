#
# Copyright 2026-2027 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# buildkit-capacity.awk: Estimate concurrent build steps from Docker's CPU and memory capacity.
#
# Usage: docker info --format '{{.NCPU}} {{.MemTotal}}' | awk -f scripts/awk/buildkit-capacity.awk
#

#
# Leave one logical CPU and 4 GiB for other services. Budget 3 GiB for each
# concurrent build step. These are sizing estimates based on total capacity.
#
NF == 2 && $1 ~ /^[1-9][0-9]*$/ && $2 ~ /^[1-9][0-9]*$/ {
  cpu_steps = $1 - 1
  memory_steps = int(($2 / 1073741824 - 4) / 3)
  valid = 1
}

END {

  # Docker must supply both measurements for a single daemon.
  if (NR != 1 || !valid) exit 1

  # Use the tighter of the two constraints. Even a small builder needs one step.
  steps = cpu_steps < memory_steps ? cpu_steps : memory_steps
  print (steps < 1 ? 1 : steps)
}
