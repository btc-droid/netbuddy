# NetBuddy — AI Network Troubleshooting Agent

![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![Flask](https://img.shields.io/badge/Flask-web%20chat-black) ![LLM](https://img.shields.io/badge/LLM-tool%20use-purple) ![License](https://img.shields.io/badge/license-MIT-green)

> **Showcase:** NetBuddy dipresentasikan pada *Networking Fundamentals & NetBuddy Project Showcase* (IT Circle Makassar × AI Connect, 12 Desember 2026).

NetBuddy adalah asisten berbasis AI yang membantu mendiagnosis masalah jaringan. Pengguna cukup menceritakan keluhan dalam bahasa Indonesia, misalnya *"google.com tidak bisa dibuka di laptopku"*. NetBuddy lalu **menjalankan sendiri** tool jaringan (ping, traceroute, DNS, cek port) secara bertahap, membaca hasilnya, dan menyimpulkan kemungkinan penyebab beserta langkah perbaikan.

Semua diagnosis disimpan ke database, sehingga bisa dibuka kembali dan dicetak sebagai laporan.

## Contoh diagnosis

Pengguna: *"cek port 443 di github.com"*. NetBuddy memanggil tool `port_check`, membaca hasilnya, lalu menyimpulkan, misalnya: *"Port 443 di github.com terbuka dan bisa dijangkau dari jaringan ini, jadi koneksi HTTPS ke GitHub tidak terhalang firewall."* Setiap langkah tool ditampilkan transparan di antarmuka web.

## Fitur

- **Agent dengan tool use.** LLM memilih sendiri tool yang dipanggil, membaca outputnya, lalu memutuskan langkah berikutnya (maksimal 8 langkah per pertanyaan).
- **5 tool jaringan read-only:** `ping`, `traceroute`, `dns_lookup`, `port_check`, `get_network_info`.
- **Dua antarmuka:** CLI (`netbuddy.py`) dan web chat (`app.py`).
- **Transparan.** Di web, setiap tool yang dipanggil tampil sebagai kotak lipat berisi argumen dan output mentah, jadi kesimpulan AI bisa diperiksa.
- **Riwayat dan laporan (Supabase).** Tiap diagnosis tersimpan; laporan bisa dibuka ulang dan dicetak atau disimpan sebagai PDF dari browser.
- **Cocok dengan provider API kustom** lewat `NETBUDDY_BASE_URL`, selama provider mendukung format Anthropic Messages (`/v1/messages`).

## Arsitektur

```mermaid
flowchart LR
    U[Browser / CLI] -->|keluhan| F[Flask app.py]
    F --> A[Agent loop netbuddy.py]
    A <-->|tool use| L[LLM lewat API provider]
    A -->|panggil| T[tools.py<br/>ping, traceroute, dns, port, info]
    F -->|simpan hasil| S[(Supabase Postgres)]
    F -->|/report/id| R[Laporan cetak]
```

Alur agent untuk satu pertanyaan:

1. Pesan pengguna dikirim ke LLM bersama definisi tool.
2. Jika LLM meminta tool, `tools.py` menjalankannya dan hasilnya dikirim kembali ke LLM.
3. Langkah 2 diulang sampai LLM memberi jawaban akhir atau batas 8 langkah tercapai.
4. Jawaban, daftar tool, dan keluhan disimpan ke Supabase (jika dikonfigurasi).

## Teknologi

| Bagian | Teknologi |
|---|---|
| Bahasa | Python 3 |
| LLM | Claude lewat SDK `anthropic` (provider dan model dapat diganti lewat `.env`) |
| Web | Flask, HTML/CSS/JavaScript tanpa framework |
| Database | Supabase (Postgres, diakses lewat REST dengan `httpx`) |

## Struktur proyek

```
netbuddy/
├── netbuddy.py          # agent loop + mode CLI
├── tools.py             # 5 tool jaringan + skema tool use
├── app.py               # server Flask (chat, riwayat, laporan)
├── db.py                # akses Supabase (simpan, daftar, ambil, hapus)
├── cek_koneksi.py       # skrip diagnosis koneksi ke provider AI
├── supabase_schema.sql  # skema tabel diagnoses
├── templates/
│   ├── index.html       # halaman chat + panel riwayat
│   └── report.html      # halaman laporan
├── static/md.js         # renderer markdown sederhana (aman dari injeksi HTML)
├── requirements.txt
├── .env.example
└── .gitignore
```

## Instalasi

Prasyarat: Python 3.10 atau lebih baru, serta API key dan base URL dari provider AI yang kompatibel dengan format Anthropic.

```bash
python -m venv venv
venv\Scripts\activate          # Windows PowerShell
# source venv/bin/activate     # Linux / macOS
python -m pip install -r requirements.txt
copy .env.example .env         # Linux / macOS: cp .env.example .env
```

Lalu isi `.env`:

| Variabel | Keterangan | Wajib |
|---|---|---|
| `ANTHROPIC_API_KEY` | API key dari provider | Ya |
| `NETBUDDY_MODEL` | Nama model persis seperti di daftar model provider | Ya |
| `NETBUDDY_BASE_URL` | Base URL provider (kosongkan untuk API Anthropic langsung) | Tergantung provider |
| `SUPABASE_URL` | Project URL, contoh `https://xxxx.supabase.co` | Untuk riwayat |
| `SUPABASE_SECRET_KEY` | Secret key (`sb_secret_...`), **bukan** publishable key | Untuk riwayat |

### Setup Supabase (opsional, untuk riwayat dan laporan)

1. Buat project di [supabase.com](https://supabase.com).
2. Buka **SQL Editor**, tempel isi `supabase_schema.sql`, lalu **Run**.
3. Buka **Settings → API Keys**, salin Project URL dan Secret key ke `.env`.

Tanpa konfigurasi Supabase, NetBuddy tetap berjalan, hanya tanpa riwayat.

## Cara menjalankan

**Web chat**

```bash
python app.py
```

Buka http://127.0.0.1:5000. Di terminal harus tampil `Riwayat Supabase: AKTIF` jika Supabase terkonfigurasi.

**CLI**

```bash
python netbuddy.py
```

**Memeriksa koneksi ke provider AI** (jika muncul `Connection error`)

```bash
python cek_koneksi.py
```

### Contoh pertanyaan

- "google.com tidak bisa dibuka di laptopku"
- "Internet lemot, cek koneksi ke 8.8.8.8"
- "Cek port 443 di github.com terbuka atau tidak"
- "Tampilkan konfigurasi jaringan komputer ini"

## Endpoint

| Method | Path | Fungsi |
|---|---|---|
| GET | `/` | Halaman chat |
| POST | `/api/chat` | Kirim keluhan, terima jawaban + log tool |
| POST | `/api/reset` | Mulai percakapan baru |
| GET | `/api/history` | Daftar riwayat diagnosis |
| DELETE | `/api/history/<id>` | Hapus satu diagnosis |
| GET | `/report/<id>` | Halaman laporan |

## Keamanan

- **Tool read-only dan dibatasi.** Host divalidasi dengan regex, perintah dijalankan tanpa shell (mencegah command injection), `port_check` hanya satu port per panggilan, dan `ping`/`traceroute` punya batas jumlah paket dan hop.
- **Output tool diperlakukan sebagai data.** System prompt menginstruksikan agent untuk tidak mengikuti instruksi yang muncul di output tool.
- **Batas penggunaan:** 8 langkah tool per pertanyaan, 1000 karakter per pesan, 30 pertanyaan per sesi, maksimal 200 sesi di memori.
- **Server hanya listen di `127.0.0.1`.** Jangan diubah ke `0.0.0.0` atau di-hosting publik tanpa autentikasi dan rate limit: siapa pun yang bisa membuka halaman ini dapat menyuruh server menjalankan ping, traceroute, dan cek port.
- **Rahasia.** `.env` ada di `.gitignore`; jangan di-commit. Secret key Supabase hanya dipakai di server, tidak pernah dikirim ke browser. Tabel memakai Row Level Security tanpa policy, sehingga publishable/anon key tidak dapat membaca atau menulisnya.
- **Privasi riwayat.** Riwayat menyimpan output tool, yang bisa berisi alamat IP, hostname, dan konfigurasi jaringan. Hapus lewat tombol ✕ di panel Riwayat.
- Gunakan NetBuddy hanya pada jaringan dan host yang kamu miliki atau punya izin untuk diperiksa.

## Batasan

- Diagnosis dilakukan dari **komputer yang menjalankan server NetBuddy**, bukan dari perangkat lain milik pengguna.
- Beberapa jaringan memblokir ICMP atau traceroute, sehingga hasil `ping` dan `traceroute` bisa terlihat gagal padahal koneksi normal.
- Kesimpulan dihasilkan oleh LLM dan **dapat keliru**. Gunakan output tool sebagai bukti dan verifikasi sebelum mengambil tindakan.
- Riwayat percakapan aktif disimpan di memori server dan hilang saat server dimatikan (diagnosis yang sudah tersimpan di Supabase tidak ikut hilang).
- Belum ada autentikasi pengguna, rate limit per pengguna, maupun pengujian otomatis di repositori ini.

## Pengembangan lanjutan

- Tool tambahan: cek sertifikat SSL, HTTP status, scan beberapa port umum.
- Login sederhana dan rate limit agar aman dipublikasikan.
- Respons streaming di antarmuka web.
- Pengujian otomatis (unit test untuk tool dan endpoint).
- Ekspor laporan ke PDF dari sisi server.

## Lisensi

MIT. Dibuat oleh [Muhammad Aufa Rauf](https://portfolio-xo93.vercel.app/), AI engineer dari Makassar.

