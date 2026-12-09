# AAP Operational Health Collector

Reusable, read-only Python collection module for AAP operational statistics
and daily health reports.

## Initial POC target

- AAP 2.7 through Platform Gateway.
- Controller API prefix: `/api/controller/v2/`.
- HTTPS certificate verification is mandatory.
- API token is supplied through an environment variable.
- API operations are GET-only.

## Initial execution

```bash
export AAP_BASE_URL="https://192.168.1.202"
read -rsp "AAP API token: " AAP_API_TOKEN
export AAP_API_TOKEN
echo

export PYTHONPATH="$PWD/src"
python3 -m aap_health.cli daily-check

unset AAP_API_TOKEN
```

The collector stores raw API results, normalized data and a dated health
summary. Raw records are field-filtered before persistence.

## Important

The initial endpoint and field mappings are a POC baseline. Verify them
against the actual AAP 2.7 API responses before relying on the statistics.
Unavailable endpoints and incomplete pagination are reported explicitly.
