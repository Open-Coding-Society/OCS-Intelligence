# Pinned GNOME Shell extensions for the mastermac (#0)

Exact zips from extensions.gnome.org (EGO), kept here because EGO removes old versions: Just Perfection v37 (`version_tag` 74466) returned 404 by 2026-12-14. `tasks/desktop_look.yml` installs these files; it doesn't download anything. Versions are listed in `ocs_desktop_extensions` in `host_vars/ocs-intelligence-macmini-0.yml`.

| Zip | Extension | Version | Licence |
|---|---|---|---|
| `blur-my-shell@aunetx-78246.zip` | Blur my Shell | 78 | GPL-3.0 (LICENSE inside the zip) |
| `just-perfection-desktop@just-perfection-74466.zip` | Just Perfection | 37 | GPL-3.0 (LICENSE inside the zip) |
| `Vitals@CoreCoding.com-76696.zip` | Vitals | 86 | GPL-2.0 (LICENSE inside the zip) |

The zips are the extensions' own JavaScript source, redistributed unchanged. Space Bar (workspace bar) was used until 2026-12-14 and then dropped: its repository declares no licence, so it can't be kept here, and GNOME 50's top bar already shows workspaces.

To update one: download the new version for the running GNOME Shell (`https://extensions.gnome.org/extension-info/?uuid=UUID&shell_version=50` gives the `download_url`). Save it here as `UUID-TAG.zip`, delete the old zip, change its tag in host_vars, and rerun with `--tags desktop`.
