# Technical Troubleshooting Guide — Harbor Finch Commerce synthetic demo

## Dashboard or inbox not loading
If one browser shows a blank dashboard, try a private window and a current browser version. Capture the affected page and approximate time in UTC without exposing customer data. If every agent cannot load the inbox or the service is down, escalate as a critical service incident.

## Webhook retries and responses
A webhook should acknowledge a received event with HTTP 2xx. Use the supplied event identifier to avoid duplicate work if a retry arrives. For repeated 503 responses, capture timestamp, status code, and request identifier in a support case without including authorization headers.

## Exports and missing records
For an incomplete CSV export, retry a smaller date range and compare its rows to the dashboard record count. Note the time zone and selected fields. Do not attach an export containing personal data to a routine case. Escalate a repeatable discrepancy with a synthetic example.
