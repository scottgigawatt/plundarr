#
# Copyright 2026-2027 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# buildkit-parallelism.awk: Read or update one integer in a BuildKit worker table.
#
# Usage: awk -v limit=MODE -f scripts/awk/buildkit-parallelism.awk FILE
#
# Modes: read    - Print the configured integer, or "default" when the key is absent.
#        default - Print the configuration with the worker limit removed.
#        NUMBER  - Print the configuration with the requested worker limit.
#

#
# Process one TOML record at a time. Edit modes write the configuration to
# standard output. Read mode reports the worker limit after scanning the file.
#
{

  #
  # Match TOML syntax on a trimmed copy. Keep the original record for output
  # so indentation and comments survive edits to neighboring settings.
  #
  line = $0
  sub(/[ \t]*#.*/, "", line)
  gsub(/^[ \t]+|[ \t]+$/, "", line)

  #
  # Multiline strings can contain text that looks like a table header. Quoted
  # names, dotted keys, and inline tables can express the same worker setting
  # in several ways. Signal failure so the caller discards its staged output.
  #
  if (index(line, "\"\"\"") || index(line, "'''") ||
      (line ~ /^\[/ && line ~ /worker/ && line ~ /["']/) ||
      (line ~ /max-parallelism/ && line ~ /=/ && line !~ /^max-parallelism[ \t]*=/) ||
      line ~ /^worker[. \t]*(oci|=)/ || (in_worker && line ~ /^oci[. \t]*=/)) {
    unsupported = 1
    exit 1
  }

  #
  # A new header closes the previous table. Insert a missing numeric limit
  # before printing that header so the key belongs to the OCI worker.
  #
  if (line ~ /^\[/) {
    if (in_oci && !seen_key && limit != "read" && limit != "default") print "max-parallelism = " limit

    # Track the parent worker table too, since it can define oci as an inline table.
    in_oci = (line ~ /^\[[ \t]*worker[ \t]*\.[ \t]*oci[ \t]*\]$/)
    in_worker = (line ~ /^\[[ \t]*worker[ \t]*\]$/)

    # A second OCI table makes the configuration ambiguous.
    if (in_oci && seen_table++) { unsupported = 1; exit 1 }
  }

  #
  # Only the OCI worker's own max-parallelism key controls this limit.
  # Require a single decimal integer before using it or changing the record.
  #
  if (in_oci && line ~ /^max-parallelism[ \t]*=/) {
    if (seen_key++ || line !~ /^max-parallelism[ \t]*=[ \t]*[0-9]+$/) { unsupported = 1; exit 1 }
    value = line
    sub(/^.*=[ \t]*/, "", value)

    # Restoring the default drops the assignment and keeps any trailing operator comment.
    if (limit == "default") {
      if (index($0, "#")) print substr($0, index($0, "#"))
      next
    }

    # Replace the assignment value in the original record to retain its trailing comment.
    if (limit != "read") sub(/=[ \t]*[0-9]+/, "= " limit)
  }
  if (limit != "read") print
}

#
# Reaching the end of the file also closes the last table. A numeric limit
# may still need a key in that table, or a new OCI table if none was present.
#
END {

  # AWK runs END even after exit, so carry a parsing failure through to the caller.
  if (unsupported) exit 1
  if (limit == "read") {
    print (seen_key ? value : "default")
  } else if (!seen_key && limit != "default" && (!seen_table || in_oci)) {
    if (!seen_table) print "[worker.oci]"
    print "max-parallelism = " limit
  }
}
