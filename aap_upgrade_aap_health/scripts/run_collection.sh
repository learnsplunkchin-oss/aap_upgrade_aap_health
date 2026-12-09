#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT="/home/salocal/aap_upgrade_aap_health"
cd "${PROJECT}"

if [[ -z "${AAP_API_TOKEN:-}" ]]; then
    echo "AAP_API_TOKEN is not set." >&2
    exit 2
fi

export PYTHONPATH="${PROJECT}/src${PYTHONPATH:+:${PYTHONPATH}}"

exec python3 -m aap_health.cli daily-check \
    --base-url "${AAP_BASE_URL:?Set AAP_BASE_URL}" \
    --activity-days "${AAP_ACTIVITY_DAYS:-30}" \
    --page-size "${AAP_PAGE_SIZE:-200}" \
    --output-dir "${PROJECT}/reports" \
    --data-dir "${PROJECT}/data"
