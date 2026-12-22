#!/usr/bin/env bash

# Build the local Docker image and run the Jira worklog balance report.
#
# Usage:
#   ./run.sh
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

project_dir="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
image="jira-worklog-balance:local"

# Build before prompting for credentials and reserve stdout for the report.
docker build --load -t "$image" "$project_dir" >&2

if [[ -z ${JIRA_DOMAIN:-} && -t 0 ]]; then
    read -r -p 'Jira domain (e.g. example or https://example.atlassian.net): ' JIRA_DOMAIN || exit 1
fi
: "${JIRA_DOMAIN:?Set JIRA_DOMAIN or enter it in an interactive terminal.}"

if [[ $JIRA_DOMAIN =~ ^[a-zA-Z0-9-]+$ ]]; then
    JIRA_DOMAIN="https://${JIRA_DOMAIN}.atlassian.net"
elif [[ $JIRA_DOMAIN != *://* ]]; then
    JIRA_DOMAIN="https://${JIRA_DOMAIN}"
fi

if [[ -z ${JIRA_EMAIL:-} && -t 0 ]]; then
    read -r -p 'Jira email: ' JIRA_EMAIL || exit 1
fi
: "${JIRA_EMAIL:?Set JIRA_EMAIL or enter it in an interactive terminal.}"

if [[ -z ${JIRA_API_TOKEN:-} && -t 0 ]]; then
    read -r -s -p 'Jira API token (input hidden, press Enter to submit): ' JIRA_API_TOKEN || exit 1
    printf '\n' >&2
fi
: "${JIRA_API_TOKEN:?Set JIRA_API_TOKEN or enter it in an interactive terminal.}"
export JIRA_DOMAIN JIRA_EMAIL JIRA_API_TOKEN

if [[ -t 2 && ${OUTPUT_FORMAT:-text} == text ]]; then
    printf 'Loading Jira worklogs...\n' >&2
fi

# Only use the local image built from this project.
exec docker run --pull=never --rm --read-only \
    -e JIRA_DOMAIN -e JIRA_EMAIL -e JIRA_API_TOKEN \
    -e COUNTRY -e SUBDIVISION -e TIMEZONE -e DAILY_WORKING_HOURS -e OUTPUT_FORMAT \
    "$image"
