#!/usr/bin/env bash

# Run the Jira worklog balance report, building the local image if needed.
#
# Usage:
#   ./run.sh
#   ./run.sh --rebuild
#   ./run.sh --help
#   JIRA_DOMAIN=example ./run.sh
#   OUTPUT_FORMAT=json ./run.sh
#
# In a terminal, the script prompts for missing Jira settings and hides
# the API token as you type. For non-interactive use, set JIRA_DOMAIN,
# JIRA_EMAIL and JIRA_API_TOKEN in the environment before running the script.
#
# Supported JIRA_DOMAIN formats:
#   example
#   example.atlassian.net
#   https://example.atlassian.net
#
# See README.md for optional configuration.

set -euo pipefail

usage() {
    cat <<'EOF'
Usage: ./run.sh [--rebuild | --help]

Run the report using the local Docker image. Build it first if missing.
  --rebuild  Rebuild with Docker's cache before running the report.
  --help     Show this help and exit.

Report exit codes:
  0  Success
  1  Unexpected error
  2  Invalid arguments or configuration
  3  Jira authentication failed (HTTP 401)
  4  Jira permission denied (HTTP 403)
  5  Connection failure or timeout
  6  Other Jira API or response error
  7  Jira rate limit exceeded (HTTP 429)

Docker failures retain Docker's own exit status.
EOF
}

if (( $# > 1 )); then
    usage >&2
    exit 2
fi

rebuild=false
if (( $# == 1 )); then
    case "$1" in
        --rebuild) rebuild=true ;;
        --help) usage; exit 0 ;;
        *) printf 'Unknown argument: %s\n' "$1" >&2; usage >&2; exit 2 ;;
    esac
fi

missing_setting() {
    printf 'Set %s or enter it in an interactive terminal.\n' "$1" >&2
    exit 2
}

if [[ -z ${JIRA_DOMAIN:-} && -t 0 ]]; then
    read -r -p 'Jira domain (e.g. example or https://example.atlassian.net): ' JIRA_DOMAIN || missing_setting JIRA_DOMAIN
fi
[[ ${JIRA_DOMAIN:-} =~ [^[:space:]] ]] || missing_setting JIRA_DOMAIN

if [[ $JIRA_DOMAIN =~ ^[a-zA-Z0-9-]+$ ]]; then
    JIRA_DOMAIN="https://${JIRA_DOMAIN}.atlassian.net"
elif [[ $JIRA_DOMAIN != *://* ]]; then
    JIRA_DOMAIN="https://${JIRA_DOMAIN}"
fi

if [[ -z ${JIRA_EMAIL:-} && -t 0 ]]; then
    read -r -p 'Jira email: ' JIRA_EMAIL || missing_setting JIRA_EMAIL
fi
[[ ${JIRA_EMAIL:-} =~ [^[:space:]] ]] || missing_setting JIRA_EMAIL

if [[ -z ${JIRA_API_TOKEN:-} && -t 0 ]]; then
    read -r -s -p 'Jira API token (input hidden, press Enter to submit): ' JIRA_API_TOKEN || missing_setting JIRA_API_TOKEN
    printf '\n' >&2
fi
[[ ${JIRA_API_TOKEN:-} =~ [^[:space:]] ]] || missing_setting JIRA_API_TOKEN

image="jira-worklog-balance:local"
image_id=""

# An empty listing means the image is missing. A Docker error stops the script via set -e.
if [[ $rebuild == false ]]; then
    image_id="$(docker image ls --quiet "$image")"
fi

if [[ -z $image_id ]]; then
    project_dir="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
    docker build --load -t "$image" "$project_dir" >&2
fi

export JIRA_DOMAIN JIRA_EMAIL JIRA_API_TOKEN

if [[ -t 2 && ${OUTPUT_FORMAT:-text} == text ]]; then
    printf 'Loading Jira worklogs...\n' >&2
fi

# Signal terminal output without allocating a Docker TTY, which would merge stderr into stdout.
report_tty=0
if [[ -t 1 ]]; then
    report_tty=1
fi

# Only use the local image built from this project.
docker_args=(
    run --pull=never --rm --read-only
    -e JIRA_REPORT_TTY="$report_tty" -e NO_COLOR
    -e JIRA_DOMAIN -e JIRA_EMAIL -e JIRA_API_TOKEN
    -e COUNTRY -e SUBDIVISION -e TIMEZONE -e DAILY_WORKING_HOURS -e OUTPUT_FORMAT
    "$image"
)

# Keep redirected output unchanged and make terminal formatting optional.
if [[ -t 1 && ${OUTPUT_FORMAT:-} =~ ^[[:space:]]*[Jj][Ss][Oo][Nn][[:space:]]*$ ]] && command -v jq >/dev/null; then
    # Format only successful reports so jq cannot mask a Docker or application failure.
    report="$(docker "${docker_args[@]}")"
    jq . <<< "$report" || exit 1
else
    exec docker "${docker_args[@]}"
fi
