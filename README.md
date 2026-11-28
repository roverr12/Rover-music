# Rover

Aplikasi pemutar musik lokal bertema **Liquid Glassmorphism** yang ditenagai oleh backend Python dan **yt-dlp** untuk pencarian lagu langsung serta streaming audio berkualitas tinggi tanpa batasan.

---

## ⚙️ Auto-Detect OS (Windows vs Linux VPS)

Server Rover secara otomatis mendeteksi sistem operasi tempat server dijalankan dan menggunakan binary `yt-dlp` yang sesuai dari folder `dist/`:

- **Windows**: Menggunakan binary `dist/yt-dlp.exe`
- **Linux / VPS**: Menggunakan binary `dist/yt-dlp_linux` (otomatis memeriksa dan memberikan izin eksekusi `chmod +x` jika diperlukan)

---

## 🌐 Arsitektur Terpisah (Frontend di Vercel & Backend di VPS / Server Bot)

Rover dirancang modular sehingga Frontend dan Backend dapat berjalan bersamaan secara lokal atau terpisah lintas domain (Vercel + VPS):

1. **Frontend (Vercel)**:
   - File static di folder `frontend/` siap di-deploy langsung ke Vercel dengan konfigurasi `vercel.json`.
   - Menggunakan konfigurasi dinamis `API_BASE` (`window.ROVER_BACKEND_URL` atau `localStorage.getItem('rover_backend_url')`).
   - Cukup klik badge status backend di pojok kiri atas untuk mengatur alamat server VPS Anda (misal `http://ip-vps:2223`).

2. **Backend (VPS / Server Bot Port 2223)**:
   - Port default dikonfigurasi melalui `.env` (`PORT=2223`).
   - Dilengkapi full CORS headers (`Access-Control-Allow-Origin: *`, `OPTIONS 204`) dan HTTP 206 Partial Content untuk audio streaming bebas hambatan dari domain frontend mana pun.
   - Terintegrasi secara modular dengan bot ShiroBot (`ShiroBotDcv4/lib/roverRunner.js`) sehingga server musik otomatis berjalan saat bot dinyalakan tanpa saling mengunci kode.

---

## 📁 Struktur Direktori

```text
rover-music/
├── backend/
│   ├── musicku/
│   │   ├── __init__.py        # Inisialisasi package Rover
│   │   ├── __main__.py        # Runner: python -m musicku
│   │   ├── config.py          # Konfigurasi PORT, path DB, frontend dir, auto-detect OS binary
│   │   ├── app.py             # Server ThreadingTCPServer & deteksi IP LAN
│   │   ├── handler.py         # HTTP Request Handler (Routing API & Static)
│   │   ├── db.py              # SQLite (tabel browser_states & tracks)
│   │   ├── state.py           # Validasi & sanitasi state browser (liked, saved, playlists)
│   │   ├── ytdlp_service.py   # Search yt-dlp & resolve stream via binary dist/
│   │   └── stream_proxy.py    # Audio proxy dengan dukungan HTTP 206 Range (Seeking)
│   ├── tests/
│   │   ├── test_state_api.py  # Unit test state browser & health check
│   │   ├── test_search_api.py # Unit test pencarian lagu
│   │   ├── test_stream_api.py # Unit test audio streaming proxy
│   │   └── verify_e2e.py      # Tes verifikasi live end-to-end
│   └── requirements.txt       # Dependensi Python
├── dist/
│   ├── yt-dlp.exe             # Binary yt-dlp untuk Windows
│   └── yt-dlp_linux           # Binary yt-dlp untuk Linux / VPS
├── frontend/
│   ├── index.html             # Markup HTML semantik murni (tanpa inline CSS/JS)
│   ├── css/
│   │   └── style.css          # Desain Liquid Glassmorphism lengkap
│   ├── js/
│   │   └── app.js             # Engine audio HTML5, live search debounced, animasi
│   └── assets/
│       └── liquid-glass-background.jpeg
├── run.py                     # Runner utama: python run.py
├── server.py                  # Backward-compatible entry point: python server.py
├── .gitignore
└── README.md
```

---

## 🚀 Fitur Utama

1. **Auto-Detect Binary**: Menjalankan `dist/yt-dlp.exe` di Windows atau `dist/yt-dlp_linux` saat di-deploy ke VPS Linux tanpa perlu konfigurasi manual.
2. **Pencarian Musik Langsung (`GET /api/search?q=...`)**:
   - Terintegrasi dengan binary yt-dlp.
   - Hasil pencarian otomatis di-cache dan disimpan ke tabel `tracks` di SQLite.
   - Dilengkapi debounce (350 ms) dan `AbortController` di frontend.
3. **Audio Streaming Proxy (`GET /api/stream/<video_id>`)**:
   - Format audio `bestaudio[ext=m4a]/bestaudio/best`.
   - Di-proxy langsung melalui server lokal sehingga perangkat lain di jaringan Wi-Fi/Hotspot yang sama (misal smartphone) dapat memutar lagu secara lancar tanpa hambatan CORS atau blokir IP YouTube.
   - Mendukung **HTTP 206 Partial Content** dan header `Range` untuk seeking (geser progress bar) yang instan.
4. **Tampilan & UI 100% Terjaga**:
   - Desain Liquid Glassmorphism, efek glow, animasi Lenis smooth scroll, GSAP text reveals, dan Motion One card transitions tetap bekerja identik 100%.
   - Pemutar audio native elegan di player bar bawah dengan cover art dinamis.

---

## 💻 Cara Menjalankan

### 1. Menjalankan Server
Cukup jalankan salah satu perintah berikut:

```bash
python run.py
```
*atau:*
```bash
python server.py
```

Server akan terbuka otomatis di browser Anda di:
- **Laptop / PC**: `http://localhost:8080/`
- **HP / Tablet**: `http://<IP-LAN-ANDA>:8080/` *(pastikan terhubung ke Wi-Fi / Hotspot yang sama)*

### 2. Menjalankan Pengujian (Testing)
Untuk menjalankan seluruh unit test backend:
```bash
python -m unittest discover -s backend/tests
```

Untuk menjalankan verifikasi live end-to-end:
```bash
python backend/tests/verify_e2e.py
```
