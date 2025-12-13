Mantap 👍 kita gas ke **desain sistem Tray Notification** untuk platform Agent AI ini.
Karena tray adalah titik antarmuka ringan yang selalu hidup (mirip daemon/agent watcher), fungsinya bukan sekadar icon, tapi juga **status monitor + event notifier**.

---

## 🎯 Tujuan Tray Notification

1. **Indikator status sistem Agent**:

   * Router aktif / mati
   * Worker agent aktif / idle / error
   * Koneksi ke RAG/DB OK atau fail
   * Sandbox eksekusi berjalan / stuck

2. **Notifikasi event penting**:

   * Task selesai (sukses atau error)
   * Request dari user menunggu izin (permission)
   * Worker agent spin-up / spin-down
   * Update log penting

3. **Kontrol dasar**:

   * Start/Stop Router
   * Start Worker Agent tertentu
   * Toggle Sandbox
   * Quick “Open Dashboard/VS Code Plugin”

---

## 🖼️ Desain UI/UX Tray

### **Icon States**

* 🟢 Hijau = semua OK (router + minimal 1 worker siap)
* 🟡 Kuning = ada worker idle/error, tapi router masih jalan
* 🔴 Merah = router down / fatal error
* ⚪ Abu-abu = sistem belum start

### **Right-click Menu**

* **Status** (readonly, misal: `Router: Running | Workers: 2 active | Sandbox: OK`)
* **Workers** (submenu: start/stop masing-masing agent, lihat status CPU/GPU usage ringan)
* **Sandbox** (enable/disable)
* **Logs** (open log viewer / open folder)
* **Open Dashboard** (desktop GUI atau browser-based UI)
* **Exit**

### **Popup Notifications**

* Windows/Linux/macOS native notification:

  * "Task X selesai ✅"
  * "Worker-3 gagal: OOM ❌"
  * "Permission request: Worker ingin akses file /home/…"

---

## ⚙️ Arsitektur Teknis

```
+------------------+
| Tray App (UI)    |
|------------------|
| - Icon states    |
| - Menu           |
| - Notif popup    |
+--------+---------+
         |
         v (IPC/WebSocket/Local RPC)
+--------+---------+
| Router Agent     |
|------------------|
| - Status manager |
| - Event emitter  |
+--------+---------+
         |
   +-----+------+
   | Worker(s)  |
   +------------+
```

* **Router Agent** jadi **sumber status & event utama**.
* **Tray App** hanya “client” tipis → subscribe via IPC/WebSocket/ZeroMQ ke Router.
* Event dicatat di log, lalu dikirim ke Tray → Tray tampilkan popup.
* Tray tidak boleh langsung query Worker → semua lewat Router (biar konsisten & aman).

---

## 🔒 Permission Flow (contoh event notifikasi)

1. Worker butuh akses file.
2. Worker → Router (request)
3. Router cek policy. Jika butuh user confirm → emit event → Tray.
4. Tray munculkan popup:
   `"Worker-2 requests access to /home/data/test.csv [Allow] [Deny]"`
5. User klik → dikirim balik ke Router → Router kirim ke Worker.

---

## 📌 Implementasi Minimal (fase awal)

* Gunakan **pystray** (cross-platform system tray Python).
* Gunakan **plyer** / OS-native untuk notifikasi popup.
* Komunikasi Router ↔ Tray pakai **local WebSocket** (misal `ws://127.0.0.1:8765/status`).
* Status update tiap ±2s (poll) atau event-driven push.

---

Mau saya bikinkan langsung **flow diagram event (PlantUML)** untuk Tray Notification ini, supaya kelihatan jelas alur status + popup + permission?
