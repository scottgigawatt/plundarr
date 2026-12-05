#
# Copyright 2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# buildkit-parallelism.awk: Read or update one integer in a BuildKit worker table.
#
# Usage: awk -v limit=read|default|NUMBER -f scripts/awk/buildkit-parallelism.awk FILE
#

#
# Edit conventional BuildKit table syntax and preserve other settings.
# Refuse ambiguous TOML forms rather than changing text inside a multiline string
# or adding a second spelling of an existing worker or key.
#
{
  line = $0
  sub(/[ \t]*#.*/, "", line)
  gsub(/^[ \t]+|[ \t]+$/, "", line)

  if (index(line, "\"\"\"") || index(line, "'''") ||
      (line ~ /^\[/ && line ~ /worker/ && line ~ /["']/) ||
      (line ~ /max-parallelism/ && line ~ /=/ && line !~ /^max-parallelism[ \t]*=/) ||
      line ~ /^worker[. \t]*(oci|=)/ || (in_worker && line ~ /^oci[. \t]*=/)) {
    unsupported = 1
    exit 1
  }

  if (line ~ /^\[/) {
    if (in_oci && !seen_key && limit != "read" && limit != "default") print "max-parallelism = " limit
    in_oci = (line ~ /^\[[ \t]*worker[ \t]*\.[ \t]*oci[ \t]*\]$/)
    in_worker = (line ~ /^\[[ \t]*worker[ \t]*\]$/)
    if (in_oci && seen_table++) { unsupported = 1; exit 1 }
  }

  if (in_oci && line ~ /^max-parallelism[ \t]*=/) {
    if (seen_key++ || line !~ /^max-parallelism[ \t]*=[ \t]*[0-9]+$/) { unsupported = 1; exit 1 }
    value = line
    sub(/^.*=[ \t]*/, "", value)
    if (limit == "default") {
      if (index($0, "#")) print substr($0, index($0, "#"))
      next
    }
    if (limit != "read") sub(/=[ \t]*[0-9]+/, "= " limit)
  }
  if (limit != "read") print
}

END {
  if (unsupported) exit 1
  if (limit == "read") {
    print (seen_key ? value : "default")
  } else if (!seen_key && limit != "default" && (!seen_table || in_oci)) {
    if (!seen_table) print "[worker.oci]"
    print "max-parallelism = " limit
  }
}
