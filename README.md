# VeSync with Levoit Superior Studio 450S support

> **Temporary fork.** Home Assistant core's `vesync` integration (2026.12.1),
> pinned to the unmerged pyvesync PR
> [webdjoe/pyvesync#554](https://github.com/webdjoe/pyvesync/pull/554), which
> adds the Superior Studio Smart 450S (LEH-S451S). Remove it once HA core ships
> a pyvesync with 450S support.

It installs as `custom_components/vesync` and replaces the core integration.
Unique IDs match core, so switching back keeps entity IDs and history.

## Pins

- **HA core source:** tag `2026.12.1`
- **pyvesync:** `jkriegshauser/pyvesync@f8f5ff3` (branch `feat/device-list-state`: PR #554 plus live state)
- **Version:** `2026.12.1-studio.3`

## Differences from core

- `manifest.json`: pinned requirement, `version`, links.
- The 450S's fan-only mode appears as HA humidifier mode `fan`, with a label and icon.
- A warning is logged if the loaded pyvesync lacks 450S support.
- In auto mode, setting the 450S's mist level gives a clear error instead of sending it: the device refuses it there.
- Tests: a 450S fixture from the PR's real-device capture, plus `test_studio450s.py`.

The Studio gets core's Superior-family entities:
- **Humidifier:** on/off, target humidity 30–80 %, modes auto/normal/sleep/fan.
- **Controls:** mist level 1–34; switches for display, child lock, auto off and Auto Dry.
- **Readings:** humidity, temperature and wick-life sensors; low-water and tank-lifted binary sensors.
- **Updates:** firmware.

## Install

1. Take a full backup.
2. Remove any old `custom_components/vesync/` folder.
3. In the Home Assistant **Marketplace**, choose **Add a Git Repository**
   and enter `https://github.com/rclapp/vesync-custom`. Or copy
   `custom_components/vesync/` into `/config/custom_components/` yourself.
4. Restart Home Assistant. On this first start, HA installs the pinned
   pyvesync from GitHub, so the host needs internet access.
5. Add **VeSync** in Settings → Devices & services. Use the account that
   **owns** the devices. Shared devices are often refused with error
   `-11002029`.

If the log says *"The installed pyvesync has no Superior Studio 450S
support"*, the pinned requirement wasn't installed. Check for an
`Unable to install package pyvesync` error.

## Remove

Once a pyvesync release with LEH-S451S support is pinned by HA core, remove
it from the Marketplace (or delete the folder) and restart. The core integration takes
over the same config entry.

## Known gaps

- **LEH-S461S isn't recognised.** Only LEH-S451S-* is mapped; -WCA works through pyvesync's fallback.
- **Fan mode still shows a target humidity**, but the device ignores it in that mode.
- **The "Fan" label is English only.**
- **Each update makes one extra API call.** The 450S's status call returns a lagging copy of its state, so the pinned branch also reads the account device list and uses its live values (mode, target humidity, mist level, power and others). The polling interval is core's, unchanged.

## Debugging

`scripts/dump_vesync.py` lists every device on the account, flags models
pyvesync doesn't know, and saves a redacted raw status response. Credentials
are read only from `VESYNC_EMAIL` / `VESYNC_PASSWORD`. Usage is at the top of
the file.

## Development

The tests run in HA core 2026.12.1's own harness. Symlink
`custom_components/vesync` → `homeassistant/components/vesync` and
`tests/vesync` → `tests/components/vesync` in a core checkout, install the
pinned pyvesync, then run `pytest tests/components/vesync`. The test files
are core's, apart from the 450S additions.
