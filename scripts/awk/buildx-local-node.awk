#
# Copyright 2026-2027 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# buildx-local-node.awk: Identify the single local node that Make can safely recreate.
#
# Usage: docker buildx inspect NAME | awk -v name=NAME -v ctx=CONTEXT -v host=ENDPOINT -f scripts/awk/buildx-local-node.awk
#

#
# The inspection lists the builder name first, then a name for each node.
# Make creates one node whose name is the builder name followed by zero.
#
$1 == "Name:" {
  names++
  if (names == 1) builder = $2
  if (names == 2) node = $2
}

#
# Buildx may identify the endpoint by the active context or its Docker host.
# Check both forms before allowing the caller to replace the builder.
#
$1 == "Driver:" { driver = $2 }
$1 == "Endpoint:" { local_node = ($2 == ctx || $2 == host) }

END {
  exit !(driver == "docker-container" && names == 2 && builder == name && node == name "0" && local_node)
}
