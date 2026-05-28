from __future__ import annotations

from typing import Any

import requests


class SupabaseClient:
    def __init__(self, supabase_url: str, supabase_key: str, timeout_seconds: float = 10.0) -> None:
        self._base_url = f"{supabase_url.rstrip('/')}/rest/v1"
        self._timeout_seconds = timeout_seconds
        self._session = requests.Session()
        self._session.headers.update(
            {
                "apikey": supabase_key,
                "Authorization": f"Bearer {supabase_key}",
                "Content-Type": "application/json",
            }
        )

    def _request(
        self,
        method: str,
        table: str,
        *,
        params: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        headers = extra_headers or {}
        response = self._session.request(
            method=method,
            url=f"{self._base_url}/{table}",
            params=params,
            json=json_body,
            headers=headers,
            timeout=self._timeout_seconds,
        )

        if response.status_code >= 400:
            details = response.text.strip() or f"HTTP {response.status_code}"
            raise RuntimeError(f"Supabase request failed for '{table}': {details}")

        if not response.text.strip():
            return None

        return response.json()

    def get_or_create_device_id(self, device_name: str, user_id: str | None = None) -> str:
        rows = self._request(
            "GET",
            "devices",
            params={
                "select": "id,name,created_at",
                "name": f"eq.{device_name}",
                "order": "created_at.desc",
                "limit": "1",
            },
        )

        if rows:
            device_id = str(rows[0].get("id", "")).strip()
            if device_id:
                return device_id

        payload: dict[str, Any] = {"name": device_name}
        if user_id:
            payload["user_id"] = user_id

        created_rows = self._request(
            "POST",
            "devices",
            json_body=payload,
            extra_headers={"Prefer": "return=representation"},
        )

        if not created_rows:
            raise RuntimeError("Supabase returned an empty response while creating a device.")

        device_id = str(created_rows[0].get("id", "")).strip()
        if not device_id:
            raise RuntimeError("Supabase did not return a valid device id.")
        return device_id

    def insert_event(
        self,
        *,
        device_id: str,
        event_type: str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        payload = {
            "device_id": device_id,
            "event_type": event_type,
            "message": message,
            "metadata": metadata or {},
        }
        self._request("POST", "events", json_body=payload, extra_headers={"Prefer": "return=minimal"})
