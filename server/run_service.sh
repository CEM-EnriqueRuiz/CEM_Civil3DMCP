#!/usr/bin/env bash
#
# run_service.sh -- start or stop the Civil3DMCP service on NES, beside CEM_API (CEMENGAL/CEM_Workspace#70).
#
# The service is `python -m cem_civil3d_mcp --transport service`: plain HTTP on 127.0.0.1:7447 only, reached through the
# VPN only: CEM_APIProxy's Caddy forwards exactly /civil3d/mcp and /civil3d/connect to it. This is only Civil 3D's names
# given to the script every software's service shares, CEM_PythonExtended/software_mcp/run_service.sh, which says the rest.
#
# Run from Git Bash on NES:
#     server/run_service.sh           start the service in the foreground; a service already on :7447 is replaced
#     server/run_service.sh --stop    stop the service
#
# Overrides (environment): CEM_CIVIL3DMCP_PYTHON (default: server/.venv's python.exe), CEM_CIVIL3DMCP_SERVICE_PORT (7447)
# and CEM_CIVIL3DMCP_CEM_API_CERT (the certificate CEM_API presents, default CEM_APIProxy's certs/localhost-cert.pem).

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARED="$HERE/../../../CEM_PythonExtended/software_mcp/run_service.sh"
[[ -f "$SHARED" ]] || { printf '\033[31mERROR:\033[0m %s\n' "the shared script is missing: $SHARED (pull CEM_PythonExtended beside CEM_IA)" >&2; exit 1; }
exec bash "$SHARED" \
  --module cem_civil3d_mcp --label Civil3DMCP --path /civil3d --port 7447 --env CEM_CIVIL3DMCP --server-dir "$HERE" "$@"
