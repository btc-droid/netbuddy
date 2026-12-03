"""Penyimpanan riwayat diagnosis ke Supabase (PostgREST lewat httpx). Opsional: tanpa konfigurasi, app tetap jalan."""
import os
import uuid

import httpx

TABLE = "diagnoses"
_transport = None  # diisi saat pengujian (httpx.MockTransport)


class DBError(Exception):
    pass


def _cfg() -> tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    return url, key


def enabled() -> bool:
    url, key = _cfg()
    return url.startswith("https://") and bool(key)


def _headers(extra: dict | None = None) -> dict:
    _, key = _cfg()
    h = {"apikey": key, "Content-Type": "application/json"}
    # Key baru (sb_secret_...) bukan JWT: hanya boleh di header apikey.
    # Key lama (service_role, berawalan eyJ) juga dikirim sebagai Bearer.
    if key.startswith("eyJ"):
        h["Authorization"] = f"Bearer {key}"
    h.update(extra or {})
    return h


def _request(method: str, params: dict | None = None, json=None, prefer: str | None = None):
    if not enabled():
        raise DBError("Supabase belum dikonfigurasi.")
    url, _ = _cfg()
    extra = {"Prefer": prefer} if prefer else None
    try:
        with httpx.Client(transport=_transport, timeout=8.0) as c:
            r = c.request(method, f"{url}/rest/v1/{TABLE}", params=params, json=json, headers=_headers(extra))
    except httpx.HTTPError as e:
        raise DBError(f"Tidak bisa menghubungi Supabase: {e}") from e
    if r.status_code >= 400:
        raise DBError(f"Supabase menolak ({r.status_code}): {r.text[:300]}")
    return r.json() if r.content else None


def _uid(value: str) -> str:
    try:
        return str(uuid.UUID(str(value)))  # validasi, mencegah injeksi filter PostgREST
    except ValueError as e:
        raise DBError("ID tidak valid.") from e


def save_diagnosis(session_id: str, question: str, answer: str, tools: list) -> str:
    rows = _request("POST", json={"session_id": session_id, "question": question, "answer": answer, "tools": tools},
                    prefer="return=representation")
    return rows[0]["id"]


def list_diagnoses(limit: int = 50) -> list[dict]:
    return _request("GET", params={"select": "id,created_at,question", "order": "created_at.desc",
                                   "limit": max(1, min(int(limit), 200))}) or []


def get_diagnosis(diag_id: str) -> dict | None:
    rows = _request("GET", params={"select": "*", "id": f"eq.{_uid(diag_id)}", "limit": 1})
    return rows[0] if rows else None


def delete_diagnosis(diag_id: str) -> None:
    _request("DELETE", params={"id": f"eq.{_uid(diag_id)}"})
