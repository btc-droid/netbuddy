"""Diagnosis koneksi NetBuddy ke provider AI. Jalankan: python cek_koneksi.py
Tidak mencetak API key."""
import os
import socket
from urllib.parse import urlparse

import anthropic
import httpx
from dotenv import load_dotenv

load_dotenv()
base = (os.getenv("NETBUDDY_BASE_URL") or "").strip()
model = (os.getenv("NETBUDDY_MODEL") or "").strip()
key = (os.getenv("ANTHROPIC_API_KEY") or "").strip()

print("== 1. Isi .env ==")
print("NETBUDDY_BASE_URL :", base or "(KOSONG -> memakai api.anthropic.com)")
print("NETBUDDY_MODEL    :", model or "(KOSONG)")
print("ANTHROPIC_API_KEY :", f"terisi ({len(key)} karakter)" if key else "(KOSONG)")
for name, val in (("NETBUDDY_BASE_URL", base), ("NETBUDDY_MODEL", model), ("ANTHROPIC_API_KEY", key)):
    if val.startswith("isi_") or "isi_" in val:
        print(f"!! {name} masih berisi placeholder dari .env.example. Ganti dengan nilai asli.")

if base:
    u = urlparse(base)
    print("\n== 2. Format base URL ==")
    if u.scheme not in ("http", "https") or not u.hostname:
        print("!! Base URL tidak valid. Harus diawali https:// dan berisi nama host.")
    else:
        print("Host:", u.hostname, "| Path:", u.path or "/")
        if u.path.rstrip("/").endswith("/v1"):
            print("Catatan: SDK menambahkan /v1/messages sendiri. Kalau nanti 404, coba hapus '/v1' di akhir base URL.")
        print("\n== 3. DNS dan koneksi ==")
        try:
            print("DNS ->", socket.gethostbyname(u.hostname))
        except socket.gaierror as e:
            print("!! DNS GAGAL:", e, "(host salah ketik atau internet bermasalah)")
        try:
            r = httpx.get(base, timeout=10)
            print("GET base URL -> status", r.status_code, "(server terjangkau)")
        except Exception as e:
            print("!! Tidak bisa terhubung:", type(e).__name__, e)

print("\n== 4. Tes panggilan model ==")
try:
    client = anthropic.Anthropic(base_url=base or None)
    resp = client.messages.create(model=model, max_tokens=20, messages=[{"role": "user", "content": "Balas satu kata: halo"}])
    print("BERHASIL:", "".join(b.text for b in resp.content if b.type == "text"))
except Exception as e:
    print("GAGAL:", type(e).__name__, "-", e)
    c = e.__cause__
    while c:
        print("   penyebab:", type(c).__name__, "-", c)
        c = c.__cause__
