"""Read-only HMIP integration adapter for Jarvis / MAESTRO."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


ALLOWED_MODELS = frozenset({
    "HMIP-FREE-FAST",
    "HMIP-FREE-QUALITY",
    "auto/smart",
})


class HMIPError(RuntimeError):
    """A safe integration error that does not contain credentials."""


@dataclass(frozen=True)
class HMIPConfig:
    base_url: str = "http://127.0.0.1:20128"
    api_key_env: str = "HERMES_PROVIDER_OMNI_CFB12585_API_KEY"
    kg_script: str = r"C:\Users\ramma\hermes-integrations\hmip-kg\kg.py"
    python: str = r"C:\Python315\python.exe"

    @classmethod
    def from_env(cls) -> "HMIPConfig":
        return cls(
            base_url=os.getenv("HMIP_OMNIROUTE_BASE_URL", "http://127.0.0.1:20128"),
            api_key_env=os.getenv("HMIP_API_KEY_ENV", "HERMES_PROVIDER_OMNI_CFB12585_API_KEY"),
            kg_script=os.getenv(
                "HMIP_KG_SCRIPT",
                r"C:\Users\ramma\hermes-integrations\hmip-kg\kg.py",
            ),
            python=os.getenv("HMIP_PYTHON", r"C:\Python315\python.exe"),
        )

    def api_key(self) -> str:
        value = os.getenv(self.api_key_env, "")
        if not value:
            raise HMIPError(f"Missing environment variable: {self.api_key_env}")
        return value


class HMIPAdapter:
    def __init__(
        self,
        config: HMIPConfig | None = None,
        opener: Any = urllib.request.urlopen,
    ) -> None:
        self.config = config or HMIPConfig.from_env()
        self.opener = opener

    def health(self, timeout: float = 5.0) -> dict[str, Any]:
        url = f"{self.config.base_url.rstrip('/')}/api/health"
        try:
            with self.opener(url, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise HMIPError(f"OmniRoute health check failed: {exc}") from exc
        if not isinstance(payload, dict) or payload.get("status") != "ok":
            raise HMIPError("OmniRoute health status is not ok")
        return payload

    def chat(
        self,
        messages: Iterable[dict[str, str]],
        model: str = "HMIP-FREE-FAST",
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        if model not in ALLOWED_MODELS:
            raise HMIPError("Model is outside the HMIP allowlist")
        message_list = list(messages)
        if not message_list:
            raise HMIPError("messages must not be empty")

        payload = json.dumps({
            "model": model,
            "messages": message_list,
        }).encode("utf-8")
        request = urllib.request.Request(
            f"{self.config.base_url.rstrip('/')}/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.config.api_key()}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with self.opener(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 400):
                raise HMIPError(f"OmniRoute rejected the request with HTTP {exc.code}") from exc
            if exc.code == 403:
                raise HMIPError("OmniRoute rejected the model as not allowed") from exc
            if exc.code == 429:
                raise HMIPError("OmniRoute rate limit or cooldown reached") from exc
            raise HMIPError(f"OmniRoute returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise HMIPError(f"OmniRoute request failed: {exc}") from exc

    def kg_search(self, query: str, limit: int = 6, timeout: float = 30.0) -> list[dict[str, Any]]:
        if not query.strip():
            raise HMIPError("KG query must not be empty")
        if limit < 1 or limit > 50:
            raise HMIPError("KG limit must be between 1 and 50")
        if not Path(self.config.python).is_file() or not Path(self.config.kg_script).is_file():
            raise HMIPError("Configured KG Python or script is unavailable")
        try:
            result = subprocess.run(
                [
                    self.config.python,
                    self.config.kg_script,
                    "search",
                    query,
                    "--limit",
                    str(limit),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
            raise HMIPError(f"KG search failed: {exc}") from exc
        if result.returncode != 0:
            raise HMIPError(f"KG search returned exit code {result.returncode}")
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise HMIPError("KG search returned invalid JSON") from exc
        return payload if isinstance(payload, list) else []

    def dispatch(
        self,
        profile: str,
        task: str,
        timeout: float = 600.0,
    ) -> str:
        allowed = {"health", "mechanics", "work", "learning"}
        if profile not in allowed:
            raise HMIPError("Profile is outside the dispatch allowlist")
        if not task.strip():
            raise HMIPError("Dispatch task must not be empty")
        if len(task) > 50_000:
            raise HMIPError("Dispatch task exceeds 50,000 characters")

        hermes = shutil.which("hermes")
        if not hermes:
            raise HMIPError("Hermes executable was not found on PATH")
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".txt",
            delete=False,
        ) as request:
            request.write(task)
            request_path = request.name

        try:
            result = subprocess.run(
                [
                    hermes,
                    "-p",
                    profile,
                    "chat",
                    "--query-file",
                    request_path,
                    "--oneshot",
                    "-Q",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
            raise HMIPError(f"Hermes dispatch failed: {exc}") from exc
        finally:
            os.unlink(request_path)
        if result.returncode != 0:
            raise HMIPError(f"Hermes dispatch returned exit code {result.returncode}")
        return result.stdout
