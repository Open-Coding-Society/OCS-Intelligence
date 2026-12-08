---
date: 2026-12-08
---

# EC2 root disk: 50 GB gp2 → 75 GB gp3, online

Why: after Open WebUI moved to the full image ([capture](./2026-12-08-open-webui-full-image.md)), the EC2 root filesystem had 8 GB free (85%). LiteLLM's PostgreSQL, which holds keys and usage rows, is on the same disk, so a full disk would stop the public API, not only the chat site. 75 GB was chosen over 100 GB because EBS volumes can grow but never shrink. It costs about $6 a month, against about $5 for the old 50 GB gp2.

Done from the operator laptop with the AWS CLI (`aws login`, the console session of the user's IAM account, temporary credentials, us-west-2) and over NetBird SSH to EC2.

1. **Snapshot** `snap-01ccd8a5d313f43c0` of `vol-0f97ec1bf53065f7b` ("OCS EC2 root before grow to 100GB gp3", tag `Name=ocs-ec2-root-before-grow-20261208`). The description says 100 GB because it was written before the size was lowered to 75. It was 36% done when this was written, and it captures the disk as it was when it started.
2. **Before:** `gp2`, 50 GB, 150 IOPS, attached to `i-0d65a8dac0bf08ed8`.
3. **Resize:** `aws ec2 modify-volume --size 75 --volume-type gp3` → 3,000 IOPS, 125 MB/s throughput. State `modifying` → `optimizing`. The new size can be used in the `optimizing` state.
4. **On EC2:** `growpart /dev/nvme0n1 1` (`CHANGED: partition=1 … new: size=155187167`) and `resize2fs /dev/nvme0n1p1` (ext4, mounted, no restart).
5. **After:** `/` is 72 GB, 41 GB used, **32 GB free (57%)**. `https://ai.opencodingsociety.com/healthz` returned 200 throughout.

Along the way, NetBird SSH from the laptop stopped working twice. The first time the laptop's NetBird session had expired, and `netbird up` fixed it. The second time, `netbird ssh` failed with `request JWT token … DeadlineExceeded`, and `sudo systemctl restart netbird` on the laptop fixed it, the same fix as on 2026-12-07.
