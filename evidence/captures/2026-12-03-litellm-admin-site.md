---
status: current
date: 2026-12-03
last_verified: 2026-12-03
---

# LiteLLM admin site

On 2026-12-03, the retired `ai2.opencodingsociety.com` Nginx site was repurposed for the [LiteLLM sign-in page](../../docs/operations/api-keys.md#operator-access). The dashboard uses the existing public TLS certificate.

| Check | Result |
|---|---|
| Sign-in page and JavaScript | HTTP 200 over external HTTPS. The native Windows client also loaded the sign-in page. |
| Wrong password | HTTP 401 |
| Correct password | HTTP 303 to the dashboard with a secure admin session cookie |
| Key list, usage logs, and user list with an admin session | HTTP 200 |
| Management requests without credentials | HTTP 401 |
| Management requests with the test student key | Rejected |
| Issuing a test key from the admin session | HTTP 200. The key listed models on the student API and was deleted after the check. |
| TLS certificate renewal | Certbot dry run passed. |

The browser sends JSON to `POST /v2/login`. The initial configuration only forwarded the legacy form endpoint before authentication. After updating Nginx, the browser's endpoint returned JSON with HTTP 401 for an incorrect password and HTTP 200 with an admin session for the configured credentials. That session could read the key list and usage logs. An external Windows client confirmed the sign-in page loaded, the invalid-password response was JSON, and anonymous key-list requests returned HTTP 401.

The workstation's Linux curl timed out with its default TLS handshake. The same workstation reached the site using TLS 1.2, TLS 1.3 with X25519, and the native Windows HTTPS client.
