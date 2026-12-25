"""XGIMI cloud API client for 神灯 CP01 (reverse-engineered from the Android app)."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import socket
import struct
import time
import uuid

import aiohttp

_LOGGER = logging.getLogger(__name__)

BASE = "https://mobile-api.xgimi.com"
SUPERAPP = "https://superapp.xgimi.com"
SIGN_SALT = "9y$B&E)H@McQeThW"


class XgimiAuthError(Exception):
    """Token invalid / expired."""


class XgimiApiError(Exception):
    pass


def _sign(params: dict, ts: str) -> str:
    sign_params = dict(params)
    sign_params["timestamp"] = int(ts)
    parts = []
    for k in sorted(sign_params):
        v = sign_params[k]
        if isinstance(v, dict):
            v = json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        parts.append(f"{k}={v}&")
    return hashlib.md5(("".join(parts) + SIGN_SALT).encode()).hexdigest()


class XgimiClient:
    def __init__(self, session: aiohttp.ClientSession, open_id="", token="",
                 access_token="", refresh_token=""):
        self._session = session
        self.open_id = open_id
        self.token = token
        self.access_token = access_token
        self.refresh_token = refresh_token

    async def _post(self, path, params=None, base=BASE, auth=True, with_token=True):
        params = params or {}
        ts = str(int(time.time() * 1000))
        headers = {
            "User-Agent": "okhttp/4.9.0",
            "Content-Type": "application/json; charset=utf-8",
            "channel": "superApp",
            "platform": "Android",
            "timestamp": ts,
            "sign": _sign(params, ts),
        }
        if auth:
            headers["openId"] = self.open_id
            headers["accessToken"] = self.access_token
            if with_token:
                headers["token"] = self.token
        body = json.dumps(params, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False).encode()
        async with self._session.post(base + "/" + path, data=body,
                                      headers=headers) as resp:
            text = await resp.text()
            try:
                data = json.loads(text)
            except ValueError:
                raise XgimiApiError(f"HTTP {resp.status}: {text[:200]}")
        code = data.get("code")
        if code == "TokenInvalid" or resp.status == 401:
            raise XgimiAuthError(data.get("message", "token invalid"))
        if code != "ok":
            raise XgimiApiError(f"{code}: {data.get('message')}")
        return data.get("data") or {}

    async def _get(self, path, base=SUPERAPP):
        ts = str(int(time.time() * 1000))
        headers = {
            "User-Agent": "okhttp/4.9.0",
            "channel": "superApp",
            "platform": "Android",
            "timestamp": ts,
            "sign": _sign({}, ts),
            "openId": self.open_id,
            "token": self.token,
            "accessToken": self.access_token,
        }
        async with self._session.get(base + "/" + path, headers=headers) as resp:
            data = json.loads(await resp.text())
        if data.get("code") == "TokenInvalid":
            raise XgimiAuthError("token invalid")
        return data.get("data") or {}

    # ---- auth ----
    async def send_sms(self, mobile: str):
        await self._post("app/v4/account/sendSmsCode",
                         {"mobile": mobile, "type": "2"}, auth=False)

    async def login_sms(self, mobile: str, code: str):
        data = await self._post("api/v1/user/access",
                                {"mobile": mobile, "code": code},
                                base=SUPERAPP, auth=False)
        user = data.get("user") or {}
        access = user.get("access") or {}
        self.token = data.get("token", "")
        self.open_id = user.get("openId", "")
        self.access_token = data.get("accessToken") or access.get("accessToken", "")
        self.refresh_token = access.get("refreshToken", "")
        if not (self.open_id and self.access_token):
            raise XgimiApiError("login response missing tokens")
        return data

    async def keepalive(self):
        """Periodic getUserInfo like the app does on startup (sliding renewal)."""
        await self._get(f"api/v2/userInfo/{self.open_id}")

    # ---- lamp / projector status & control ----
    async def get_light_info(self, sn: str) -> dict:
        return await self._post("app/v4/light/getLightInfo", {"sn": sn},
                                with_token=False)

    async def send_command(self, sn: str, code: int, params: dict):
        body = {
            "commandCode": code,
            "content": {"data": params, "traceId": str(uuid.uuid4())},
            "targetDevice": sn,
            "targetType": 0,
        }
        return await self._post("app/v4/command/send", body)

    async def set_lamp_onoff(self, sn, on: bool):
        await self.send_command(sn, 61002, {"openStatus": 1 if on else 0})

    async def set_lamp_mode(self, sn, mode: int):
        await self.send_command(sn, 61003, {"mode": mode})

    async def set_lamp_brightness(self, sn, value: int):
        await self.send_command(sn, 61004, {"brightness": value, "save": 0})

    async def set_lamp_color_temp(self, sn, value: int):
        await self.send_command(sn, 61005, {"colorTemperature": value, "save": 0})


def send_lan_key(ip: str, key_code: int):
    """Projector LAN key via UDP (works when projector is awake)."""
    payload = f"KEYPRESSES:{key_code}".encode()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        for port in (16750, 16735):
            sock.sendto(payload, (ip, port))


def send_wol(ip: str, mac: str):
    mac_bytes = bytes.fromhex(mac.replace(":", "").replace("-", ""))
    packet = b"\xff" * 6 + mac_bytes * 16
    bcast = ip.rsplit(".", 1)[0] + ".255"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(5):
            sock.sendto(packet, (bcast, 9))
            sock.sendto(packet, ("255.255.255.255", 9))
            sock.sendto(packet, (ip, 9))


def send_voice_command(ip: str, text: str):
    """UDP voice-command channel (device speaks a reply; last resort only)."""
    payload = json.dumps(
        {"action": 20000,
         "controlCmd": {"data": text, "delayTime": 0, "mode": 5,
                        "time": 0, "type": 0},
         "msgid": "2"}, ensure_ascii=False).encode()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.sendto(payload, (ip, 16750))


# TCP 13145 key codes: (action, code) in TcpKeyCommand commonCmd
TCP_KEYS = {
    "volume_up": ("3", "9"),
    "volume_down": ("3", "10"),
    "power_off": ("3", "11"),
    "power_on": ("3", "11"),
    "power_off_now": ("3", "13"),
    "back": ("3", "6"),
    "menu": ("3", "7"),
    "home": ("1", "8"),
}

def send_tcp_key(ip: str, name: str):
    """Projector key via TCP 13145 (silent, works while projector is on)."""
    action, code = TCP_KEYS[name]
    payload = json.dumps(
        {"action": 50036,
         "commonCmd": {"action": action, "code": code, "type": "inst"}}
    ).encode()
    frame = struct.pack(">I", 0xFFFFE04A) + struct.pack(">i", len(payload)) + payload
    # header: int32 BE magic 0xFFFFE04A + int32 BE length
    with socket.create_connection((ip, 13145), timeout=5) as sock:
        sock.sendall(frame)
        sock.settimeout(2)
        try:
            sock.recv(4096)
        except OSError:
            pass
