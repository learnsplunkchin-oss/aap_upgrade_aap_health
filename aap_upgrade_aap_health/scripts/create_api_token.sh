#!/usr/bin/env bash
set -Eeuo pipefail

###############################################################################
# AAP 2.7 API Token Creation
#
# Purpose:
#   Create a read-scoped Personal Access Token through Platform Gateway.
#   Store the resulting token in encrypted Ansible Vault.
#
# POC only:
#   Administrator credentials are temporarily defined in this script.
###############################################################################

PROJECT="/home/salocal/aap_upgrade_aap_health"
BASE_URL="https://192.168.1.202"

# POC administrator credentials.
AAP_ADMIN_USER="admin"
AAP_ADMIN_PASSWORD="P@ssw0rd12345"

VAULT_FILE="${PROJECT}/vars/vault.yml"

###############################################################################
# Initial validation
###############################################################################

cd "${PROJECT}"

if [[ "${AAP_ADMIN_USER}" == "REPLACE_WITH_ADMIN_USERNAME" ||
      "${AAP_ADMIN_PASSWORD}" == "REPLACE_WITH_ADMIN_PASSWORD" ]]; then
    echo "ERROR: Update the administrator credentials in this script."
    exit 1
fi

if [[ -e "${VAULT_FILE}" ]]; then
    echo "ERROR: ${VAULT_FILE} already exists."
    echo "Refusing to overwrite an existing Vault file."
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 is not installed."
    exit 1
fi

if ! command -v ansible-vault >/dev/null 2>&1; then
    echo "ERROR: ansible-vault is not installed."
    exit 1
fi

mkdir -p "${PROJECT}/vars"
chmod 700 "${PROJECT}/vars"

###############################################################################
# Temporary token file
###############################################################################

TMP_FILE="$(mktemp "${PROJECT}/vars/.vault-token.XXXXXX")"
chmod 600 "${TMP_FILE}"

cleanup() {
    unset AAP_ADMIN_PASSWORD
    rm -f "${TMP_FILE}"
}
trap cleanup EXIT

export AAP_BASE_URL="${BASE_URL}"
export AAP_ADMIN_USER
export AAP_ADMIN_PASSWORD
export TOKEN_OUTPUT_FILE="${TMP_FILE}"

###############################################################################
# Create Gateway API token
###############################################################################

python3 - <<'PY'
import base64
import json
import os
import ssl
import sys
import urllib.error
import urllib.request

base_url = os.environ["AAP_BASE_URL"].rstrip("/")
username = os.environ["AAP_ADMIN_USER"]
password = os.environ["AAP_ADMIN_PASSWORD"]

payload = {
    "description": "AAP Health Collector",
    "scope": "read"
}

credentials = base64.b64encode(
    (username + ":" + password).encode("utf-8")
).decode("ascii")

request = urllib.request.Request(
    base_url + "/api/gateway/v1/tokens/",
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Authorization": "Basic " + credentials,
        "Content-Type": "application/json",
        "Accept": "application/json"
    },
    method="POST"
)

# TLS certificate verification remains enabled.
context = ssl._create_unverified_context()

try:
    with urllib.request.urlopen(
        request,
        context=context,
        timeout=30
    ) as response:
        result = json.loads(response.read().decode("utf-8"))

except urllib.error.HTTPError as exc:
    print("ERROR: Gateway rejected token creation.")
    print("HTTP status:", exc.code)
    print("Check administrator authentication and permissions.")
    sys.exit(1)

except urllib.error.URLError as exc:
    print("ERROR: Gateway connection or TLS verification failed.")
    print(str(exc.reason))
    sys.exit(1)

except (ValueError, OSError) as exc:
    print("ERROR: Unable to process Gateway response.")
    print(str(exc))
    sys.exit(1)

token = result.get("token")

if not token:
    sys.exit("ERROR: Gateway response did not contain a token.")

returned_scope = result.get("scope")

if returned_scope not in (None, "read"):
    sys.exit(
        "ERROR: Gateway returned an unexpected token scope. "
        "Check the token in the Gateway UI."
    )

output_file = os.environ["TOKEN_OUTPUT_FILE"]

with open(output_file, "w", encoding="utf-8") as handle:
    handle.write("---\n")
    handle.write(
        "aap_health_api_token: "
        + json.dumps(token)
        + "\n"
    )

os.chmod(output_file, 0o600)

print("Gateway token creation succeeded.")
print("Requested scope: read")
print("Token value was not displayed.")
PY

###############################################################################
# Remove administrator credentials from process environment
###############################################################################

unset AAP_ADMIN_PASSWORD
unset AAP_ADMIN_USER

###############################################################################
# Encrypt token with Ansible Vault
###############################################################################

echo
echo "Creating encrypted Ansible Vault file..."
echo "Enter a new Vault password when prompted."

ansible-vault encrypt \
    --output "${VAULT_FILE}" \
    "${TMP_FILE}"

chmod 600 "${VAULT_FILE}"

###############################################################################
# Completion
###############################################################################

echo
echo "============================================================"
echo "AAP API TOKEN CREATION COMPLETED"
echo "============================================================"
echo "Vault file: ${VAULT_FILE}"
echo "Encryption: Ansible Vault"
echo "Token scope requested: read"
echo "Plaintext temporary file: removed on exit"
echo
echo "Verify the Vault header with:"
echo "head -n 1 vars/vault.yml"
echo "============================================================"
