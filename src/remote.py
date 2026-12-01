from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import time
import urllib.parse
import urllib.request
import urllib.error
from collections.abc import Callable


ALLOWED_COMMANDS = {
    "status",
    "pause",
    "resume",
    "stop",
    "start",
    "pair",
    "unpair",
}


class FirebaseRemoteControl:
    def __init__(
        self,
        command_callback: Callable[[str, dict], None],
    ) -> None:
        self.command_callback = command_callback
        self.enabled = os.getenv("REMOTE_CONTROL_ENABLED", "false").lower() == "true"
        self.database_url = os.getenv("FIREBASE_DB_URL", "").rstrip("/")
        self.auth_token = os.getenv("FIREBASE_AUTH_TOKEN", "")
        self.client_id = os.getenv("FIREBASE_CLIENT_ID", "local-client")
        self.pair_passphrase = os.getenv("REMOTE_PAIR_PASSPHRASE", "")
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._paired = False
        self.last_processed: str | None = None

    def is_configured(self) -> bool:
        return self.enabled and bool(self.database_url)

    def start(self) -> bool:
        if not self.is_configured():
            return False
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop_event.set()

    def pair(self) -> str:
        if not self.pair_passphrase:
            return ""
        return hashlib.sha256(self.pair_passphrase.encode("utf-8")).hexdigest()

    def validate(self, payload: dict) -> tuple[bool, str, dict]:
        command_id = str(payload.get("id", ""))
        command = str(payload.get("command", "")).lower()
        args = payload.get("args", {})
        if not isinstance(args, dict):
            args = {}
        if command not in ALLOWED_COMMANDS:
            return False, "unsupported_command", args
        try:
            timestamp = float(payload.get("timestamp", 0))
        except (TypeError, ValueError):
            timestamp = 0.0
        if abs(time.time() - timestamp) > 300:
            return False, "expired_command", args
        if command_id and command_id == self.last_processed:
            return False, "already_processed", args
        supplied_hash = str(payload.get("pair_hash", ""))
        if self.pair_passphrase and not hmac.compare_digest(supplied_hash, self.pair()):
            return False, "not_paired", args
        return True, command, args

    def _poll_loop(self) -> None:
        while not self._stop_event.wait(2):
            try:
                payload = self._get_payload()
                if not payload:
                    continue
                valid, command, args = self.validate(payload)
                if not valid:
                    continue
                self.last_processed = str(payload.get("id", ""))
                if command == "pair":
                    self._paired = True
                elif command == "unpair":
                    self._paired = False
                elif command in {"pause", "resume", "stop", "start", "status"}:
                    self.command_callback(command, args)
            except (OSError, TimeoutError, urllib.error.URLError, json.JSONDecodeError):
                continue

    def _get_payload(self) -> dict:
        path = f"/remote/{urllib.parse.quote(self.client_id)}/command.json"
        url = self.database_url + path
        if self.auth_token:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(
                {"auth": self.auth_token}
            )
        request = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(request, timeout=5) as response:
            value = json.loads(response.read().decode("utf-8"))
        return value if isinstance(value, dict) else {}
