"""Secret Management - Secure credential storage and retrieval."""

from __future__ import annotations

import abc
import base64
import json
import logging
import os
import secrets
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

logger = logging.getLogger(__name__)


@dataclass
class Secret:
    """A secret value with metadata."""
    name: str
    value: str
    description: str = ""
    tags: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=lambda: __import__('time').time())
    updated_at: float = field(default_factory=lambda: __import__('time').time())
    expires_at: Optional[float] = None
    rotation_period_days: Optional[int] = None


class SecretProvider(ABC):
    """Abstract base for secret storage providers."""

    @abstractmethod
    async def get(self, name: str) -> Optional[str]:
        """Retrieve a secret by name."""
        pass

    @abstractmethod
    async def set(self, name: str, value: str, metadata: Optional[Dict] = None) -> bool:
        """Store a secret."""
        pass

    @abstractmethod
    async def delete(self, name: str) -> bool:
        """Delete a secret."""
        pass

    @abstractmethod
    async def list(self, prefix: str = "") -> List[str]:
        """List secret names."""
        pass

    @abstractmethod
    async def exists(self, name: str) -> bool:
        """Check if secret exists."""
        pass


class EnvironmentProvider(SecretProvider):
    """Secret provider using environment variables."""

    def __init__(self, prefix: str = "VYOM_SECRET_"):
        self.prefix = prefix

    async def get(self, name: str) -> Optional[str]:
        return os.environ.get(f"{self.prefix}{name}")

    async def set(self, name: str, value: str, metadata: Optional[Dict] = None) -> bool:
        # Environment variables are typically read-only at runtime
        # This would require process restart to take effect
        logger.warning("EnvironmentProvider.set() not supported at runtime")
        return False

    async def delete(self, name: str) -> bool:
        logger.warning("EnvironmentProvider.delete() not supported at runtime")
        return False

    async def list(self, prefix: str = "") -> List[str]:
        full_prefix = self.prefix + prefix
        return [
            key[len(self.prefix):] for key in os.environ.keys()
            if key.startswith(full_prefix)
        ]

    async def exists(self, name: str) -> bool:
        return f"{self.prefix}{name}" in os.environ


class FileProvider(SecretProvider):
    """Secret provider using encrypted file storage."""

    def __init__(
        self,
        file_path: Union[str, Path],
        encryption_key: Optional[bytes] = None,
        auto_encrypt: bool = True,
    ):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.auto_encrypt = auto_encrypt
        self._fernet: Optional[Fernet] = None

        if encryption_key:
            self._fernet = Fernet(encryption_key)
        elif auto_encrypt:
            # Generate or load key
            key_file = self.file_path.with_suffix(".key")
            if key_file.exists():
                with open(key_file, "rb") as f:
                    self._fernet = Fernet(f.read())
            else:
                key = Fernet.generate_key()
                self._fernet = Fernet(key)
                with open(key_file, "wb") as f:
                    f.write(key)
                # Secure the key file
                os.chmod(key_file, 0o600)

    def _encrypt(self, value: str) -> str:
        if self._fernet:
            return self._fernet.encrypt(value.encode()).decode()
        return value

    def _decrypt(self, value: str) -> str:
        if self._fernet:
            try:
                return self._fernet.decrypt(value.encode()).decode()
            except Exception:
                return value  # Assume unencrypted
        return value

    async def get(self, name: str) -> Optional[str]:
        data = await self._load()
        encrypted = data.get(name)
        if encrypted is None:
            return None
        return self._decrypt(encrypted)

    async def set(self, name: str, value: str, metadata: Optional[Dict] = None) -> bool:
        data = await self._load()
        data[name] = self._encrypt(value)
        return await self._save(data)

    async def delete(self, name: str) -> bool:
        data = await self._load()
        if name in data:
            del data[name]
            return await self._save(data)
        return False

    async def list(self, prefix: str = "") -> List[str]:
        data = await self._load()
        return [k for k in data.keys() if k.startswith(prefix)]

    async def exists(self, name: str) -> bool:
        data = await self._load()
        return name in data

    async def _load(self) -> Dict[str, str]:
        if not self.file_path.exists():
            return {}
        try:
            with open(self.file_path, "r") as f:
                return json.load(f)
        except Exception:
            return {}

    async def _save(self, data: Dict[str, str]) -> bool:
        try:
            with open(self.file_path, "w") as f:
                json.dump(data, f, indent=2)
            # Secure the file
            os.chmod(self.file_path, 0o600)
            return True
        except Exception as e:
            logger.error(f"Failed to save secrets: {e}")
            return False


class VaultProvider(SecretProvider):
    """HashiCorp Vault secret provider."""

    def __init__(
        self,
        url: str,
        token: Optional[str] = None,
        namespace: Optional[str] = None,
        mount_point: str = "secret",
    ):
        self.url = url.rstrip("/")
        self.token = token or os.environ.get("VAULT_TOKEN")
        self.namespace = namespace
        self.mount_point = mount_point
        self._session = None

        if not self.token:
            raise ValueError("Vault token required (via token parameter or VAULT_TOKEN env)")

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            headers = {"X-Vault-Token": self.token}
            if self.namespace:
                headers["X-Vault-Namespace"] = self.namespace
            self._session = aiohttp.ClientSession(
                base_url=self.url,
                headers=headers,
            )
        return self._session

    async def close(self):
        if self._session:
            await self._session.close()
            self._session = None

    async def get(self, name: str) -> Optional[str]:
        session = await self._get_session()
        path = f"/v1/{self.mount_point}/data/{name}"

        async with session.get(path) as resp:
            if resp.status == 404:
                return None
            if resp.status != 200:
                raise RuntimeError(f"Vault error: {resp.status}")

            data = await resp.json()
            return data.get("data", {}).get("data", {}).get("value")

    async def set(self, name: str, value: str, metadata: Optional[Dict] = None) -> bool:
        session = await self._get_session()
        path = f"/v1/{self.mount_point}/data/{name}"

        payload = {
            "data": {"value": value},
        }
        if metadata:
            payload["data"].update(metadata)

        async with session.post(path, json=payload) as resp:
            if resp.status not in (200, 204):
                raise RuntimeError(f"Vault error: {resp.status}")
            return True

    async def delete(self, name: str) -> bool:
        session = await self._get_session()
        path = f"/v1/{self.mount_point}/data/{name}"

        async with session.delete(path) as resp:
            if resp.status == 404:
                return False
            if resp.status not in (200, 204):
                raise RuntimeError(f"Vault error: {resp.status}")
            return True

    async def list(self, prefix: str = "") -> List[str]:
        session = await self._get_session()
        path = f"/v1/{self.mount_point}/metadata/{prefix}?list=true"

        async with session.get(path) as resp:
            if resp.status == 404:
                return []
            if resp.status != 200:
                raise RuntimeError(f"Vault error: {resp.status}")

            data = await resp.json()
            keys = data.get("data", {}).get("keys", [])
            return keys

    async def exists(self, name: str) -> bool:
        return await self.get(name) is not None


class SecretManager:
    """High-level secret management with multiple providers."""

    def __init__(
        self,
        providers: Optional[Dict[str, SecretProvider]] = None,
        default_provider: str = "file",
    ):
        self.providers = providers or {}
        self.default_provider = default_provider

        # Ensure default provider exists
        if default_provider not in self.providers:
            self.providers[default_provider] = FileProvider(
                file_path=Path.home() / ".vyom" / "secrets.json",
            )

    def add_provider(self, name: str, provider: SecretProvider):
        """Add a secret provider."""
        self.providers[name] = provider

    def get_provider(self, name: Optional[str] = None) -> SecretProvider:
        """Get a provider by name."""
        provider_name = name or self.default_provider
        if provider_name not in self.providers:
            raise ValueError(f"Provider '{provider_name}' not found")
        return self.providers[provider_name]

    async def get(self, name: str, provider: Optional[str] = None) -> Optional[str]:
        """Get a secret."""
        provider = self.get_provider(provider)
        return await provider.get(name)

    async def set(
        self,
        name: str,
        value: str,
        provider: Optional[str] = None,
        metadata: Optional[Dict] = None,
    ) -> bool:
        """Set a secret."""
        provider = self.get_provider(provider)
        return await provider.set(name, value, metadata)

    async def delete(self, name: str, provider: Optional[str] = None) -> bool:
        """Delete a secret."""
        provider = self.get_provider(provider)
        return await provider.delete(name)

    async def list(self, prefix: str = "", provider: Optional[str] = None) -> List[str]:
        """List secret names."""
        provider = self.get_provider(provider)
        return await provider.list(prefix)

    async def exists(self, name: str, provider: Optional[str] = None) -> bool:
        """Check if secret exists."""
        provider = self.get_provider(provider)
        return await provider.exists(name)

    async def rotate_key(self, name: str, provider: Optional[str] = None) -> bool:
        """Rotate a secret (generate new value)."""
        provider = self.get_provider(provider)
        # Generate new secret
        new_value = secrets.token_urlsafe(32)
        return await provider.set(name, new_value)

    async def get_all(self, provider: Optional[str] = None) -> Dict[str, str]:
        """Get all secrets from a provider."""
        provider = self.get_provider(provider)
        names = await provider.list()
        result = {}
        for name in names:
            value = await provider.get(name)
            if value is not None:
                result[name] = value
        return result


def create_secret_manager(
    config: Optional[Dict[str, Any]] = None,
) -> SecretManager:
    """Factory function to create secret manager."""
    config = config or {}
    providers = {}

    # File provider (default)
    file_path = config.get("file_path", Path.home() / ".vyom" / "secrets.json")
    providers["file"] = FileProvider(
        file_path=file_path,
        encryption_key=config.get("encryption_key"),
    )

    # Environment provider
    providers["env"] = EnvironmentProvider(
        prefix=config.get("env_prefix", "VYOM_SECRET_"),
    )

    # Vault provider (if configured)
    if config.get("vault_url"):
        providers["vault"] = VaultProvider(
            url=config["vault_url"],
            token=config.get("vault_token"),
            namespace=config.get("vault_namespace"),
            mount_point=config.get("vault_mount", "secret"),
        )

    return SecretManager(
        providers=providers,
        default_provider=config.get("default_provider", "file"),
    )