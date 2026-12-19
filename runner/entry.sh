#!/bin/sh
# The start of every job's container (Dockerfile.base): the folder for temporary files, if the launcher named one
# (/tmp is small and in memory, a compiler needs more). Made here, as the job's own user, never by the runner as root.
if [ -n "${TMPDIR:-}" ] && ! mkdir -p "$TMPDIR" 2>/dev/null; then unset TMPDIR; fi
exec "$@"
