---
status: accepted
date: 2026-12-08
deciders: Yash Parikh (accepted 2026-12-08 after review of the deployed system)
last_verified: 2026-12-08
---

# 0017. Open WebUI signs people in with their OCS account (Nginx check + trusted headers)

> **Update 2026-12-04:** [0018](./0018-ocs-linked-litellm-keys.md) moves Open WebUI to EC2 (bound to `127.0.0.1`, so the Rig 1 port 3000 firewall is no longer the safeguard) and turns its own API keys off. The `sk-` API-key bypass below then only matters until that happens. Done 2026-12-07/08: Open WebUI listens on EC2's loopback, so the Rig 1 port 3000 firewall was removed on 2026-12-08 together with the old container.

## Context

Open WebUI at `ai.opencodingsociety.com` has its own accounts, separate from the OCS accounts students already use on `pages.opencodingsociety.com`. The team asked whether it can use OCS sign-in instead.

What the OCS code does today, read on 2026-12-04 from `Open-Coding-Society/flask`, `spring` and `pages` (default branches):

- In production, Flask sets `jwt_python_flask` and Spring sets `jwt_java_spring` with `Domain=.opencodingsociety.com`, `Secure` and `SameSite=None`. Browsers already send both cookies to `ai.opencodingsociety.com`.
- Flask `GET /api/id` returns the signed-in user (`uid`, `name`, `email`, `role`, `limited`). It checks the token's signature, expiry and `token_version`, which changes when the password changes. Every account signs in to Flask, but Spring is optional, and guests have no Spring account.
- Flask `_email` is not unique and can be `"?"`. `uid` is unique.
- The `pages` login page honours `?returnTo=`, but only for its own origin.

What Open WebUI does (source at `open-webui/open-webui` `main`, 2026-11-25): when `WEBUI_AUTH_TRUSTED_EMAIL_HEADER` is set, sign-in reads the email from that header and creates the account on first visit. Optional headers set the name, the groups and the role (`admin | user | pending`). On every later request, if the header is present and names a different user than the session's, Open WebUI answers 401. Password sign-in is replaced, not offered alongside. API keys (`sk-…`) are checked separately and don't use the header.

## Options considered

1. **Nginx check + trusted headers.** EC2 Nginx `auth_request` asks a small local service, which asks Flask `/api/id`. Nginx passes the answer to Open WebUI as trusted headers. No change to Flask, Spring or Open WebUI. One small change in `pages`.
2. **Make Flask an OpenID Connect provider** and use Open WebUI's built-in OIDC. This is the standard approach, but it means writing and securing an OAuth server inside a fork of Flask.
3. **An identity broker** (Authentik or Keycloak) in front, with OCS as its user source. It's another stateful service to run, and neither broker can use OCS accounts without custom code.
4. **Fork Open WebUI** to call OCS directly. It would have to be rebased on every Open WebUI release.

## Decision

We chose **option 1**. It reuses the cookie OCS already shares across subdomains and leaves Flask in charge of whether a token is still valid. It needs no secret from Flask. The only code it adds is ~200 lines in this repo plus an exact-origin allowance in the `pages` fork (`pages_intelligence`, branch `ai-login-return`).

How it's set up:

- **`webui_auth/`** (EC2, `127.0.0.1:9101`, `ocs-webui-auth.service`) answers Nginx. Its answers are described in the module docstring. It forwards only the `jwt_python_flask` cookie to Flask, and caches each token's answer for 60 s.
- **Account key:** `<uid>@users.ai.opencodingsociety.com`, lowercased, because Flask emails aren't unique. It never receives mail.
- **Role:** uids in `OCS_ADMIN_UIDS` become Open WebUI `admin`, and everyone else is `user`, so nobody waits in `pending`. The OCS role becomes a group, `ocs-<role>`, and only groups created in Open WebUI are applied.
- **Guests** (Flask `limited`) are refused until the team decides otherwise (`OCS_ALLOW_LIMITED`).
- **API keys** (`Authorization: Bearer sk-…` or `x-api-key: sk-…`) skip the OCS check. Nginx sends no identity header with them, and Open WebUI checks the key.
- **Not signed in:** a page load goes to `pages.opencodingsociety.com/login?returnTo=https://ai.opencodingsociety.com/`. Script calls get a 401.
- **Open WebUI environment:** `WEBUI_AUTH_TRUSTED_EMAIL_HEADER=X-OCS-Email`, `WEBUI_AUTH_TRUSTED_NAME_HEADER=X-OCS-Name`, `WEBUI_AUTH_TRUSTED_ROLE_HEADER=X-OCS-Role`, `WEBUI_AUTH_TRUSTED_GROUPS_HEADER=X-OCS-Groups`, `WEBUI_AUTH_SIGNOUT_REDIRECT_URL=https://pages.opencodingsociety.com/logout`.

## Consequences

- Good: one account for students. OCS logout or a password change takes effect on Open WebUI within the cache time, because every request is checked and Open WebUI rejects a session whose header names someone else.
- **Precondition, security:** Open WebUI trusts the header from anyone who can reach it. Only EC2 Nginx may reach the rig's port 3000. Before 2026-12-04, Docker published it on every interface (including the rig's LAN address), and the `outbound-only-to-infra` and `rigs-to-rigs` NetBird policies allowed it. A host firewall on Rig 1 closes this ([`infra/rig/open-webui-firewall.sh`](../../infra/rig/open-webui-firewall.sh)). It must be in place before the Open WebUI variables are set.
- Bad / accepted trade-off: existing Open WebUI accounts and their chats don't carry over, because the new accounts have new addresses. The Open WebUI password form goes away. If Flask or `ocs-webui-auth` is down, nobody new can sign in. To recover, remove the `WEBUI_AUTH_TRUSTED_*` variables and recreate the container.
- Bad: Open WebUI depends on `flask.opencodingsociety.com` being up (cached answers last 60 s).
- Follow-up work: the `pages` PR has to be merged upstream for `returnTo` to work. Set `OCS_ADMIN_UIDS`. Decide on guests. Create the `ocs-*` groups in Open WebUI if model access should differ by OCS role.

## Differs from the blueprint?

No. The blueprint doesn't cover Open WebUI accounts.
