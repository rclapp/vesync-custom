"""Dump what the VeSync cloud reports for this account, redacted.

Run it on any machine with Python 3.13+ (it does not need Home Assistant):

    python -m venv .venv && . .venv/bin/activate
    pip install "pyvesync @ https://github.com/jkriegshauser/pyvesync/archive/962ee72cb2eab61092ff0db245591f0cd8a5d841.zip"
    export VESYNC_EMAIL='you@example.com'
    read -rs VESYNC_PASSWORD && export VESYNC_PASSWORD   # not echoed, not in history
    python scripts/dump_vesync.py --name Studio --output studio-dump.json

It lists every device on the account, with `isOwner` (shared devices are often
refused by the API), and for humidifiers whose name matches --name it saves the
raw getHumidifierStatus response and the state pyvesync parsed from it.

Credentials come only from the environment and are never written out. IDs,
MAC addresses, tokens and the account e-mail are replaced with "<redacted>"
in the output file. Read the file before you share it.
"""


import argparse
import asyncio
import json
import logging
import os
import re
import sys
from typing import Any

from pyvesync import VeSync
from pyvesync.models.vesync_models import RequestDeviceListModel
from pyvesync.utils.helpers import Helpers

REDACT_KEYS = {
    "accountID",
    "authKey",
    "BTMac",
    "cid",
    "deviceId",
    "email",
    "macID",
    "ownerShip",
    "token",
    "traceId",
    "uuid",
    "wifiMac",
}


def redact(obj: Any) -> Any:
    """Replace identifying values, recursively."""
    if isinstance(obj, dict):
        return {
            k: "<redacted>" if k in REDACT_KEYS else redact(v) for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    return obj


async def fetch_device_list(manager: VeSync) -> list[dict[str, Any]]:
    """Return the raw device list, including models pyvesync does not know."""
    req = RequestDeviceListModel(
        token=manager.auth.token,
        accountID=manager.auth.account_id,
        timeZone=manager.time_zone,
    )
    resp, _ = await manager.async_call_api(
        "/cloud/v1/deviceManaged/devices",
        "post",
        headers=Helpers.req_header_bypass(),
        json_object=req.to_dict(),
    )
    return ((resp or {}).get("result") or {}).get("list") or []


async def run(name: str, output: str) -> int:
    """Log in, dump, and write the redacted result."""
    email = os.environ.get("VESYNC_EMAIL")
    password = os.environ.get("VESYNC_PASSWORD")
    if not email or not password:
        print("Set VESYNC_EMAIL and VESYNC_PASSWORD first.", file=sys.stderr)
        return 2

    dump: dict[str, Any] = {"device_list": [], "humidifiers": {}}
    try:
        await _collect(email, password, name, dump)
    finally:
        # Save whatever was collected, even if a later call failed
        with open(output, "w", encoding="utf-8") as f:
            json.dump(dump, f, indent=2, default=str)
        print(f"Wrote {output}")
    return 0


async def _collect(email: str, password: str, name: str, dump: dict[str, Any]) -> None:
    """Fill `dump` from the VeSync cloud."""
    async with VeSync(email, password, redact=True) as manager:
        await manager.login()
        raw_list = await fetch_device_list(manager)
        dump["device_list"] = redact(raw_list)
        print(f"{len(raw_list)} devices on this account:")
        for dev in raw_list:
            print(
                f"  {dev.get('deviceName')!r:32} type={dev.get('deviceType')!s:18} "
                f"isOwner={dev.get('isOwner')} configModule={dev.get('configModule')}"
            )

        await manager.get_devices()
        name_re = re.compile(name, re.IGNORECASE)
        known = {d.cid for d in manager.devices}
        for dev in raw_list:
            if name_re.search(dev.get("deviceName") or "") and (
                dev.get("cid") not in known
            ):
                print(
                    f"!! {dev.get('deviceName')!r} ({dev.get('deviceType')}) is not "
                    "in this pyvesync's device map, so Home Assistant won't add it"
                )

        for hum in manager.devices.humidifiers:
            if not name_re.search(hum.device_name):
                continue
            try:
                raw = await hum.call_bypassv2_api("getHumidifierStatus")
                await hum.update()
            except Exception as err:  # noqa: BLE001 - keep going, record it
                print(f"{hum.device_name!r}: request failed: {err!r}")
                dump["humidifiers"][hum.device_name] = {
                    "device_type": hum.device_type,
                    "error": repr(err),
                }
                continue
            dump["humidifiers"][hum.device_name] = {
                "device_type": hum.device_type,
                "pyvesync_class": type(hum).__name__,
                "raw_status": redact(raw),
                "parsed_state": redact(json.loads(hum.state.to_json())),
            }
            code = (raw or {}).get("code")
            inner = ((raw or {}).get("result") or {}).get("code")
            print(
                f"{hum.device_name!r}: {type(hum).__name__}, "
                f"api code={code} inner code={inner}, mode={hum.state.mode}, "
                f"humidity={hum.state.humidity}, target={hum.state.auto_humidity}"
            )


def main() -> None:
    """Parse arguments and run."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--name", default=".", help="regex on device name (default: all humidifiers)"
    )
    parser.add_argument("--output", default="vesync-dump.json")
    parser.add_argument("--debug", action="store_true", help="pyvesync debug logs")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.WARNING)
    sys.exit(asyncio.run(run(args.name, args.output)))


if __name__ == "__main__":
    main()
