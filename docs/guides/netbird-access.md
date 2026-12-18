---
status: current
last_verified: 2026-10-20
---

# How to get a shell on the rig or EC2

Operators reach both machines over NetBird SSH, either from the NetBird client installed on their machine (Linux, WSL, macOS, Windows) or from the Docker container in [`infra/netbird/`](../../infra/netbird/). Host IPs: [hosts](../reference/hosts.md#machines).

## Before you start

- A NetBird peer on the OCS network: the client installed natively, or the container below.
- Your peer added to the **`outbound-only`** group by a NetBird admin (dashboard → Peers → your peer → Groups). Without it you can only use NetBird SSH; with it you can reach every server port, and nothing on the network can connect to your machine. Why: [decision 0008](../decisions/0008-one-way-netbird-policies.md).
- A browser, for NetBird's SSO approval.

## Work on the cluster from home (teammates)

Teammates who work on the Mac minis, not on EC2 or the GPU rigs, join the **`ocs-team`** group. It reaches every Mac mini on any port, and through #0 the router page and the Mac minis' LAN addresses (`192.168.8.0`-`.95`), but not the GPU rigs or other groups' devices ([policies](../architecture/network.md#access-policies), [the LAN from anywhere](../architecture/network.md#the-ocs-lan-from-anywhere)). The cluster dashboard needs no NetBird at all: <https://ai.opencodingsociety.com/cluster/>, with your OCS sign-in.

1. **A NetBird admin invites you** by email (dashboard → Team → Users → Invite user, role *User*, auto-assigned group `ocs-team`), so every machine you sign in from lands in `ocs-team`. No setup key is shared.
2. **Install the client** ([netbird.io/download](https://netbird.io/download)) and run `netbird up`, then sign in with the invited account in the browser it opens.
3. **Check:** `netbird status` shows `Management: Connected`, and `netbird networks ls` lists `192.168.8.0/26` and `192.168.8.64/27` as *Selected*. Then `ssh ocs@192.168.8.10` (#0 on the LAN) or the Mac mini's NetBird IP works with your key on the Mac minis ([`ocs_authorized_keys`](../operations/set-up-mac-minis.md)).
4. **On `OCS_Intel` itself**, you're on that LAN already. If anything on it misbehaves there, `netbird networks deselect ocs-lan-macminis-a ocs-lan-macminis-b` (and `select` again when you leave).

## The container (optional)

Use this if you don't want the NetBird client installed on your machine. It uses the host's network, and keeps its identity in `infra/netbird/netbird_data/` (gitignored: it holds the peer's private key).

```bash
docker compose -f infra/netbird/docker-compose.yml up -d   # start it
docker exec -it netbird-client netbird up                   # first time only: join, approve SSO in the browser
docker exec -it netbird-client bash                         # open a shell inside it
docker compose -f infra/netbird/docker-compose.yml down     # when you're done
```

## SSH in

From your machine, or from inside the container:

```bash
ssh root@100.75.123.203   # GPU rig  (ocs-intelligence-rig)
ssh root@100.75.172.167   # EC2      (ip-172-31-42-43)
```

NetBird prints an SSO link:

```text
SSH authentication required.
Please do the SSO login in your browser.
URL: https://login.netbird.io/activate?user_code=XXXX-XXXX
```

Open it and approve. You're logged in for as long as **that** connection stays open.

## Use the Rig 2 InferSSD API

On Rig 2, the API base URL is `http://127.0.0.1:8080/v1`. From WSL with the Docker-based NetBird client, open an authenticated local forward and leave the SSH session running.

```bash
docker exec -it netbird-client netbird ssh --no-browser \
  -L 127.0.0.1:18080:127.0.0.1:8080 root@ocs-intelligence-rig2
```

From another WSL terminal, run `curl -fsS http://127.0.0.1:18080/v1/models`. Use `http://127.0.0.1:18080/v1` as the OpenAI-compatible provider URL in OpenCode. The `id` returned by `/v1/models` is the model ID to configure.

Chat requests default to direct replies for coding. Set `reasoning_effort` to `low`, `medium`, or `xhigh` for harder tasks. Use `none` to explicitly select a direct reply. Higher effort can delay the first visible answer, and reasoning uses part of the request's output token budget.

```bash
./scripts/request.sh --rig2 --stream "Fix this Python boundary check."
./scripts/request.sh --rig2 --stream --reasoning-effort low "Trace the edge cases in this loop."
```

The wrapper selects the model from the tunneled `/v1/models` endpoint and defaults to 512 output tokens. Set `--thinking-budget` to cap hidden reasoning separately and leave room for visible output. The equivalent API field is `thinking_budget_tokens`. Small caps can reduce correctness, so leave the cap unset for work that may need more reasoning. A client that maintains a conversation can send earlier messages in the same order on each turn so InferSSD can reuse the matching prompt prefix.

If NetBird reports that port forwarding is disabled, the Rig 2 SSH server needs local forwarding enabled. See [NetBird SSH access](https://docs.netbird.io/manage/peers/ssh).

## Avoid re-approving every command

NetBird asks for SSO on **every new SSH connection**, so one-off `ssh host cmd` calls each trigger a prompt. Keep one long-lived session per host instead:

```bash
mkfifo /tmp/rig.fifo
tail -f /tmp/rig.fifo | ssh -tt root@100.75.123.203     # approve SSO once
# from another shell in the container:
echo 'systemctl status ocs-llama-a --no-pager' > /tmp/rig.fifo
```

This also works for coding agents: an agent can write commands into the FIFO after a person approves the login once.

**Cache the login for 10 minutes.** Since NetBird 0.60 the client can reuse one SSO token for new connections, to any host:

```bash
sudo netbird up --ssh-jwt-cache-ttl 600
```

600 seconds is the most that helps. The receiving SSH server rejects tokens older than 10 minutes, so a longer TTL just makes cached logins fail ([NetBird CLI reference](https://docs.netbird.io/get-started/cli)). The cache is cleared when the NetBird daemon restarts. Verified 2026-10-20: after one approval, a second connection to Rig 1 opened with no prompt.

**Choosing the browser profile (WSL).** `netbird ssh --no-browser` prints the login URL instead of opening a browser. To open it in a specific Brave or Chrome profile, find the profile's folder name in `User Data/Local State` (`profile.info_cache`) and pass it on the command line:

```bash
powershell.exe -NoProfile -Command "Start-Process 'C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe' -ArgumentList '--profile-directory=\"Profile 1\"','<login URL>'"
```

## Check it worked

```bash
hostname      # ocs-intelligence-rig or ip-172-31-42-43
```

## If something goes wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| SSO prompt on every command | Opening new connections | Use the FIFO session above, and the 10-minute token cache |
| `ssh: handshake failed: ... i/o timeout` right after `Authentication successful!` | Seen on EC2 only, 2026-10-20 (its NetBird SSH server is 0.78.1; the rigs run 0.80.0 and work). Not root-caused | See [status](../status.md#other-things-worth-knowing). Try updating NetBird on EC2 through another way in (AWS console) |
| `ssh` hangs or times out | The peer is offline, or the rig's Wi-Fi dropped | `netbird status` inside the container. The rig peer usually connects through a relay. |
| Slow downloads or `apt`/`pip` failures on the rig | School Wi-Fi, PyPI DNS-blocked | Use Ubuntu packages. See [deploy the rig](../operations/deploy-rig.md). |
