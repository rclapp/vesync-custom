# vesync-custom: VeSync with Levoit Superior Studio 450S support

> **Temporary fork notice.** This is Home Assistant's official `vesync`
> integration, copied from core **2026.12.1** and pinned to an **unmerged**
> pyvesync branch that adds the Levoit Superior Studio Smart 450S
> (LEH-S451S). Delete it once a pyvesync release with the 450S ships in
> Home Assistant core (see [Removing it](#removing-it)).

It installs as `custom_components/vesync`, so it **replaces** the core
integration with the same domain. Entity unique IDs are generated exactly as
in core, so going back to core later keeps entity IDs and history.

## What is pinned

| Thing | Pin |
| --- | --- |
| HA core source | `home-assistant/core` tag `2026.12.1` (`homeassistant/components/vesync`) |
| pyvesync | `jkriegshauser/pyvesync` @ `962ee72cb2eab61092ff0db245591f0cd8a5d841` (branch `feat/superior-studio-450s`, [webdjoe/pyvesync#554](https://github.com/webdjoe/pyvesync/pull/554), fixes [#540](https://github.com/webdjoe/pyvesync/issues/540)) |
| Integration version | `2026.12.1-studio.1` |

The pyvesync branch is based on pyvesync `dev`: release **3.6.0** plus about 10
fixes. Core 2026.12.1 pins 3.5.1, and core `dev` already pins 3.6.0. Core's
whole vesync test suite passes against the pinned branch. The only difference
from 3.5.1 is an intentional upstream change ([pyvesync#621][621]): the LV600S
minimum target humidity is now 40 %, which core `dev`'s snapshots also show.

[621]: https://github.com/webdjoe/pyvesync/pull/621

What the PR adds to pyvesync:

- A device-map entry for `LEH-S451S-WUS/-WUSR/-WEU/-WEUR`, using the Superior
  6000S class (same bypassV2 protocol). `LEH-S451S-WCA` also maps to it
  through pyvesync's prefix fallback.
- Modes `autoPro` (auto), `sleep`, `manual` and `fan` (new
  `HumidifierModes.FAN`, fan only).
- Mist level as `virtualLevel` 1–34.
- Tolerates the 450S's `errorCodes` list and missing non-essential fields.

The PR's "live state from the device list" change (one extra API call per
update) has moved to a separate branch (`feat/device-list-state`) and is
**not** included here.

## Differences from core 2026.12.1

Kept as small as possible so it can be reapplied to newer core versions
(`git diff <first commit>` shows all of it):

- `manifest.json`: pinned requirement, `version`, `documentation` and
  `issue_tracker`.
- `humidifier.py` and `const.py`: pyvesync's `fan` mode is mapped to an HA
  humidifier mode `fan`. Core would log "Unknown mode 'fan'" and drop it.
- `strings.json`, `translations/en.json`, `icons.json`: label "Fan" and
  `mdi:fan` for that mode. Custom integrations must ship
  `translations/en.json`, because HA only compiles `strings.json` for core.
- `__init__.py`: logs a warning if the loaded pyvesync has no 450S support,
  meaning the pinned requirement wasn't installed.
- Tests: a 450S fixture built from the PR's real-device capture,
  `tests/vesync/test_studio450s.py`, and new snapshots.

Everything else comes from core unchanged. The Studio gets the core entities
for the Superior family: humidifier (on/off, target humidity 30–80 %, modes
auto/normal/sleep/fan), mist level 1–34, humidity, temperature and wick-life
sensors, low-water and tank-lifted binary sensors, and display, child lock,
auto off and "drying mode while power is off" (Auto Dry) switches, plus
firmware update.

## How the pyvesync pin works on HAOS

`requirements` is a PEP 508 URL requirement:

```
pyvesync @ https://github.com/jkriegshauser/pyvesync/archive/<sha>.zip
```

HA can't version-check URL requirements, so it passes the requirement to
`uv pip install --upgrade` every time the integration loads. On the first
start this replaces the 3.5.1 that ships in the HA image (verified by
installing over 3.5.1 with HA's own arguments). After that, uv sees the
installed package matches and does nothing. An archive URL is used instead of
`git+https` because it doesn't need git in the container. HA's old
`url#pyvesync==x` form is rejected by uv.

Caveats:

- The HA host has to reach github.com when the integration loads. If the
  install fails, HA reports that the requirements couldn't be installed and
  the integration doesn't load until GitHub is reachable again.
- A core update brings a new container with stock pyvesync, and the pin is
  installed again on the next start. If that ever doesn't happen, the
  integration still works but logs *"The installed pyvesync has no Superior
  Studio 450S support…"* and the Studio won't appear.

Vendoring the library under the component was considered and rejected.
pyvesync uses absolute `pyvesync.*` imports throughout, so vendoring means
rewriting imports in about 40 files, which is more fragile than the pin.

## Installing with HACS

1. In HACS: ⋮ → **Custom repositories** → URL
   `https://github.com/rclapp/vesync-custom`, type **Integration** → Add.
2. Open "VeSync (Superior Studio 450S)" in HACS → **Download**.
3. Do steps 1–3 and 5–7 below. HACS replaces step 4 (copying files), but
   remove the old fork's folder **before** downloading, because HACS writes
   to the same `custom_components/vesync/` path.

HACS tracks this repo's default branch, or the latest GitHub release once
one exists. To remove it later, use HACS → ⋮ → Remove and restart.

## Installing on Home Assistant OS (manual copy)

1. **Take a full backup** (Settings → System → Backups).
2. Remove the old `vlebourl/haext custom_vesync` fork: move
   `/config/custom_components/vesync/` to somewhere outside
   `custom_components`, e.g. `/config/backup_custom_vesync/`.
3. Delete the VeSync config entry it created (Settings → Devices & services →
   VeSync → ⋮ → Delete). Leave the *ignored* VeSync discovery alone.
4. Copy this repo's `custom_components/vesync/` to
   `/config/custom_components/vesync/` (Samba share or the SSH add-on).
5. Restart Home Assistant. The log should show `We found a custom integration
   vesync which has not been tested by Home Assistant`, and no `Unable to
   install package pyvesync` error.
6. Add VeSync under Settings → Devices & services. Log in with the VeSync
   account that **owns** the humidifiers. Devices shared from another account
   are often refused by the API with `-11002029 the user does not have
   permission`.
7. Check the Studio's entities against the VeSync app: on/off, target
   humidity, each mode including Fan, and mist level.

## Checking what the cloud reports

`scripts/dump_vesync.py` logs in with the pinned pyvesync, lists every device
(with `isOwner`), flags models pyvesync doesn't know, and saves a redacted
raw `getHumidifierStatus` response. The usage is at the top of the file.
Credentials come only from the `VESYNC_EMAIL` and `VESYNC_PASSWORD`
environment variables. Read the output before sharing it.

## Removing it

When a pyvesync release with LEH-S451S support is out **and** HA core pins
it (check `homeassistant/components/vesync/manifest.json` in the core release
notes):

1. Delete `/config/custom_components/vesync/`.
2. Restart HA. The core integration takes over the same config entry. Entity
   IDs stay the same because unique IDs are generated identically.
3. Check that the log no longer mentions a custom `vesync` integration.

## Known gaps

- **LEH-S461S** (listed at Lowe's): not in the PR's device map, and the prefix
  fallback doesn't match it. If your unit's label says S461S, it needs a
  device-map entry upstream.
- No "live state from device list" (see above). State refreshes on core's
  normal polling interval, which is unchanged on purpose: the VeSync cloud
  rate-limits.
- The "Fan" mode label is English only.
- Fan mode is fan-only. The target humidity is still shown, but the device
  doesn't act on it in that mode.

## Development

Tests run in HA core's own harness (core 2026.12.1 tests need its
`packages/pytest-homeassistant`, and no released
pytest-homeassistant-custom-component targets 2026.12.1):

```bash
git clone --depth 1 -b 2026.12.1 https://github.com/home-assistant/core
cd core && uv venv -p 3.14 && . .venv/bin/activate
uv pip install homeassistant==2026.12.1 -e "packages/pytest-homeassistant[bluetooth]" \
  -c homeassistant/package_constraints.txt
uv pip install "pyvesync @ https://github.com/jkriegshauser/pyvesync/archive/962ee72cb2eab61092ff0db245591f0cd8a5d841.zip"
python -m script.translations develop --all   # or copy translations from the wheel
rm -r homeassistant/components/vesync tests/components/vesync
ln -s /path/to/vesync-custom/custom_components/vesync homeassistant/components/vesync
ln -s /path/to/vesync-custom/tests/vesync tests/components/vesync
pytest tests/components/vesync
```

The test files still import `homeassistant.components.vesync`, which is why
the symlinks are needed. That keeps them byte-identical to core apart from
the 450S additions.
