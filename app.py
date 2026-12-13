"""NetBuddy Fase 2-3 - web chat (Flask) + riwayat & laporan (Supabase). Jalankan: python app.py"""
import os
import sys
import threading
from datetime import datetime

import anthropic
from flask import Flask, jsonify, render_template, request

import netbuddy  # memuat .env lewat import-nya
import db

app = Flask(__name__)

MAX_TURNS = 30     # batas pertanyaan per sesi (tekan "Percakapan baru" untuk reset)
MAX_MESSAGE_LEN = 1000
MAX_SESSIONS = 200  # sesi disimpan di memori server; yang terlama dibuang

PUBLIC_MODE = os.getenv("NETBUDDY_PUBLIC") == "1"  # 1 = pengunjung wajib pakai API key sendiri
_sessions: dict[str, dict] = {}
_sessions_lock = threading.Lock()
_client = None
_client_lock = threading.Lock()


def get_client():
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                _client = netbuddy.make_client()
    return _client


def get_session(sid: str) -> dict:
    with _sessions_lock:
        s = _sessions.get(sid)
        if s is None:
            if len(_sessions) >= MAX_SESSIONS:
                _sessions.pop(next(iter(_sessions)))
            s = {"messages": [], "turns": 0}
            _sessions[sid] = s
        return s


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    sid = str(data.get("session_id") or "web")
    text = str(data.get("message") or "").strip()
    if not text:
        return jsonify(error="Pesan kosong."), 400
    if len(text) > MAX_MESSAGE_LEN:
        return jsonify(error=f"Pesan terlalu panjang (maks {MAX_MESSAGE_LEN} karakter)."), 400
    visitor_key = str(data.get("api_key") or "").strip()
    if PUBLIC_MODE and not visitor_key:
        return jsonify(error="Masukkan API key kamu sendiri dulu di kolom di atas. Token pemilik situs tidak dipakai untuk pengunjung."), 401
    s = get_session(sid)
    with _sessions_lock:
        if s["turns"] >= MAX_TURNS:
            return jsonify(error="Batas pertanyaan sesi ini tercapai. Tekan \"Percakapan baru\" untuk mulai lagi."), 429
        s["messages"].append({"role": "user", "content": text})
        start = len(s["messages"]) - 1
    tools = []

    def on_tool(name, args, output):
        tools.append({"name": name, "input": args, "output": output[:1500]})

    try:
        reply = netbuddy.run_agent(netbuddy.make_client(visitor_key) if PUBLIC_MODE else get_client(), s["messages"], on_tool=on_tool)
    except Exception as e:
        del s["messages"][start:]  # buang giliran yang gagal agar riwayat tetap valid
        kind = "API" if isinstance(e, anthropic.APIError) else "Server"
        return jsonify(error=f"Error {kind}: {e}"), 502
    s["turns"] += 1

    # Simpan ke Supabase. Kegagalan simpan tidak boleh menggagalkan jawaban.
    saved_id, save_error = None, None
    if db.enabled():
        try:
            saved_id = db.save_diagnosis(sid, text, reply, tools)
        except db.DBError as e:
            save_error = str(e)
            print(f"[db] gagal menyimpan: {e}")
    return jsonify(reply=reply, tools=tools, saved_id=saved_id, save_error=save_error)


@app.post("/api/reset")
def reset():
    data = request.get_json(silent=True) or {}
    with _sessions_lock:
        _sessions.pop(str(data.get("session_id") or ""), None)
    return jsonify(ok=True)


@app.get("/api/history")
def history():
    if not db.enabled():
        return jsonify(enabled=False, items=[])
    try:
        return jsonify(enabled=True, items=db.list_diagnoses())
    except db.DBError as e:
        return jsonify(enabled=True, items=[], error=str(e)), 502


@app.delete("/api/history/<diag_id>")
def history_delete(diag_id):
    try:
        db.delete_diagnosis(diag_id)
    except db.DBError as e:
        return jsonify(error=str(e)), 400
    return jsonify(ok=True)


@app.get("/report/<diag_id>")
def report(diag_id):
    try:
        d = db.get_diagnosis(diag_id) if db.enabled() else None
    except db.DBError as e:
        return f"Gagal memuat laporan: {e}", 502
    if not d:
        return "Laporan tidak ditemukan (atau Supabase belum dikonfigurasi).", 404
    try:
        when = datetime.fromisoformat(d["created_at"].replace("Z", "+00:00")).astimezone().strftime("%d %B %Y, %H:%M")
    except (ValueError, KeyError):
        when = d.get("created_at", "")
    return render_template("report.html", d=d, when=when)


if __name__ == "__main__":
    if not netbuddy.MODEL or (not PUBLIC_MODE and not os.getenv("ANTHROPIC_API_KEY")):
        sys.exit("Isi ANTHROPIC_API_KEY dan NETBUDDY_MODEL di file .env (lihat .env.example).")
    print("Riwayat Supabase:", "AKTIF" if db.enabled() else "nonaktif (isi SUPABASE_URL dan SUPABASE_SECRET_KEY di .env)")
    # 127.0.0.1 = hanya bisa diakses dari komputermu sendiri (disengaja, lihat README)
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
