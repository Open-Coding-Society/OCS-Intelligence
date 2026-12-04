---
status: draft
last_verified: 2026-12-03
---

# Deploy the EC2 API stack

This procedure installs the key service and admission gateway together. See [status](../status.md) for the last verified live configuration.

## Prepare the key service

Use an operator shell on EC2 through [NetBird](../guides/netbird-access.md). Confirm Docker Compose is installed, ports `4000` and `5433` are free on loopback, and the PostgreSQL volume and backup directory will live on encrypted EBS. Keep the existing [WebSocket upgrade map](../../infra/ec2/nginx-websocket-upgrade.conf) loaded. Keep access to the existing gateway and Rig 1 available during the maintenance window.

From the release checkout on EC2, install the key service and verify the exact LiteLLM image with [Cosign](https://docs.sigstore.dev/cosign/system_config/installation/).

```bash
install -d -m 0700 /etc/ocs-key-service
install -m 0600 infra/ec2/key-service/{compose.yaml,configure.py,backup.sh} /etc/ocs-key-service/
install -m 0644 infra/ec2/key-service/litellm.yaml /etc/ocs-key-service/
install -m 0755 infra/ec2/key-service/postgres-init.sh /etc/ocs-key-service/
install -m 0644 infra/ec2/key-service/*.service infra/ec2/key-service/*.timer /etc/systemd/system/
python3 /etc/ocs-key-service/configure.py init
cd /etc/ocs-key-service
cosign verify \
    --certificate-identity https://github.com/BerriAI/project-releaser/.github/workflows/release.yml@refs/heads/main \
    --certificate-oidc-issuer https://token.actions.githubusercontent.com \
    "$(docker compose config --images litellm)"
```

Verify that `litellm.yaml` lists the model aliases in the gateway's release configuration. Then start the service.

```bash
docker compose pull
systemctl daemon-reload
systemctl enable --now ocs-key-service.service
curl -fsS http://127.0.0.1:4000/health/readiness
```

Use the [operator guide](./api-keys.md#issue-and-replace-keys) to issue two test keys and an Open WebUI service key. Enable backups once you have verified encrypted storage.

```bash
systemctl enable --now ocs-key-service-backup.timer
systemctl start ocs-key-service-backup.service
```

## Prepare admission and rig authentication

Install the new `gateway/` in a separate release directory before replacing the running gateway. The service unit expects the selected release at `/opt/ocs-gateway` with its own `.venv`. Keep the prior release and env files in root-only storage for recovery.

1. Copy `GATEWAY_INBOUND_API_KEY` from `/etc/ocs-key-service/.env` to the new gateway env file. Generate a different `RIG1_UPSTREAM_API_KEY` with `openssl rand -hex 32` and put it in both the new gateway env file and Rig 1's `PUBLIC_API_KEYS`. Keep the previous entries on Rig 1 during private staging. Keep the configured Rig 2 service credential and direct integration keys.
2. Install the [gateway unit](../../infra/ec2/ocs-gateway.service) and use the [gateway env template](../../infra/ec2/gateway.env.template) for names and defaults. Copy the host's current model IDs, inflight settings, and Rig 2 configuration to the new env. Keep it mode `0600`. Run the release's virtual environment from that directory.

   ```bash
   python3 -m venv /opt/ocs-gateway/.venv
   /opt/ocs-gateway/.venv/bin/pip install -r /opt/ocs-gateway/gateway/requirements.txt
   ```

3. Deploy the release's `orchestrator/` to Rig 1 using the [rig procedure](./deploy-rig.md). Confirm the new Rig 1 credential lists models from EC2. Coordinate the orchestrator reload for a quiet period. Keep `--workers 1` for the EC2 admission gateway.

## Stage, then switch Nginx

Use an isolated staging host for the full stack. On the production EC2 host, an alternative is to temporarily run the new admission release on `127.0.0.1:9101`, with its new env and one worker. During that check, set the LiteLLM backend to port `9101`. Copy the HTTPS server from [the Nginx site](../../infra/ec2/llm-relay-nginx.conf) into a private stage vhost, listen only on `127.0.0.1:9443`, and point the stage health endpoint at `9101`. The model catalog and chat completions both go to LiteLLM. Load each of the site's `map` directives once at HTTP scope. The public vhost can continue serving its existing gateway until cutover.

From this private entry point, verify that the two test keys accrue separate request and token totals and that blocking one test key rejects it. Test blocking and streaming against every enabled rig model. Compare the input and output counts with workers using the same synthetic requests, check queue-full responses and keepalives, and confirm a cancelled client frees its queue or inference slot. Verify that no master key, student key, prompt, or reply is stored in request logs. Check that only the two intended public API routes reach LiteLLM and that stopping it returns a service error. Rehearse the [backup and restore](./api-keys.md#back-up-and-restore) with the stage data before enabling the public vhost.

At cutover, put the new release and env at their production paths. Restart the one-worker admission gateway on port `9100`, set the LiteLLM backend to port `9100`, and restart the key service if its configuration changed. Install the [Nginx site](../../infra/ec2/llm-relay-nginx.conf). Remove the temporary stage vhost and validate the public configuration before the reload.

```bash
systemctl daemon-reload
systemctl restart ocs-gateway
curl -fsS http://127.0.0.1:9100/healthz
nginx -t && systemctl reload nginx
```

Configure Open WebUI to use its dedicated key with the public API for all OCS models. Remove the shared student credential from Rig 1's orchestrator allowlist and restart the service. Preserve unrelated authenticated service integrations. Run the [API smoke check](./runbook.md#3-confirm-health) and verify the revoked shared key fails on both public API routes. Record redacted results in [evidence](../../evidence/evidence.md).

## Install the admin site

Install [the admin Nginx site](../../infra/ec2/ai2-nginx.conf) as `/etc/nginx/sites-available/ai2` and enable it in `sites-enabled`. The hostname needs a valid Certbot TLS certificate. Run `nginx -t && systemctl reload nginx`.

Check that the [sign-in page and static assets](./api-keys.md#operator-access) load over HTTPS. Submit the form with an incorrect password and check that its `POST /v2/login` request returns a JSON error. Then sign in and confirm the keys and usage views load. Call the key list and usage endpoints without a key and with a student key to verify both are rejected. The admin site makes a read-only authorization check against LiteLLM's key list before forwarding management requests. Recheck the sign-in and authorization behavior after LiteLLM upgrades.

## Roll back

Keep the PostgreSQL data and protected secret files. Restore a verified key-service and admission release with the same internal credential separation. Validate Nginx before reloading. If no verified managed configuration is available, keep the WebUI and health locations and serve `503` on `/v1/` until the key service is restored. Once public traffic has switched, never restore the old direct-to-rig Nginx route or re-add student keys to the rig.
