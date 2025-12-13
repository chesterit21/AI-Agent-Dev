+--------------------+         +--------------------+
|  Resource Monitor  |         |   Event Hub        |
| (ambil CPU/RAM/GPU)|         | (broadcast event)  |
+---------+----------+         +---------+----------+
          |                              |
          | resource_metrics             |
          +----------------------------->|
                                         |
                                         v
                               +----------------------+
                               |   DB / Analytics     |
                               | (simpan semua data)  |
                               +----------------------+
                                         |
                                         v
                               +----------------------+
                               | Threshold Policy     |
                               | (cek > THRESHOLDS ?)|
                               +---------+------------+
                                         |
                       ------------------+--------------------
                       |                                     |
                       v                                     v
            [tidak ada alert]                     +--------------------+
            (abaikan)                             |  Tray Notifier     |
                                                  | (pop up notifikasi)|
                                                  +--------------------+


Oke sip, biar lebih clear saya bikin dulu diagram alurnya.

---

### **Diagram Alur Threshold Notification**

#### ASCII Flow

```
+--------------------+         +--------------------+
|  Resource Monitor  |         |   Event Hub        |
| (ambil CPU/RAM/GPU)|         | (broadcast event)  |
+---------+----------+         +---------+----------+
          |                              |
          | resource_metrics             |
          +----------------------------->|
                                         |
                                         v
                               +----------------------+
                               |   DB / Analytics     |
                               | (simpan semua data)  |
                               +----------------------+
                                         |
                                         v
                               +----------------------+
                               | Threshold Policy     |
                               | (cek > THRESHOLDS ?)|
                               +---------+------------+
                                         |
                       ------------------+--------------------
                       |                                     |
                       v                                     v
            [tidak ada alert]                     +--------------------+
            (abaikan)                             |  Tray Notifier     |
                                                  | (pop up notifikasi)|
                                                  +--------------------+
```

---

#### PlantUML (Sequence Diagram)

```plantuml
@startuml
actor ResourceMonitor
participant EventHub
participant DB
participant ThresholdAgent
actor TrayNotifier

ResourceMonitor -> EventHub: publish(resource_metrics)
EventHub -> DB: store(metrics)
EventHub -> ThresholdAgent: forward(metrics)
ThresholdAgent -> ThresholdAgent: check thresholds
alt if breach
    ThresholdAgent -> EventHub: publish(resource_alert)
    EventHub -> TrayNotifier: forward(alert)
    TrayNotifier -> TrayNotifier: show notification
else below threshold
    ThresholdAgent -> ThresholdAgent: ignore
end
@enduml
```

---

### Penjelasan Singkat

* **Resource Monitor**: hanya tahu cara baca CPU, RAM, GPU → selalu publish raw metrics.
* **Threshold Agent**: subscribe ke raw metrics → kalau ada yg lewat ambang batas, baru bikin event `resource_alert`.
* **Event Hub**: tetap sebagai pusat broadcast.
* **DB**: simpan semua raw metrics (buat analitik/historis).
* **Tray Notifier**: hanya butuh alert → subscribe ke `resource_alert`.

---

👉 Dengan model ini, kita dapat modularisasi:

* Kalau suatu saat threshold logic berubah → cukup ubah di `Threshold Agent`.
* Resource Monitor tetap “butakan” (tidak peduli threshold).
* Tray tetap ringan, hanya tampilkan notifikasi kalau ada alert.

---

Mau saya langsung bikinkan **draft code `threshold_agent.py`** sesuai diagram ini?
