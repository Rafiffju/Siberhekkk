# 🍎 Panduan Integrasi Dataset YOLOv8 (Roboflow) ke FruitGuard AI

Dokumen ini menjelaskan langkah-langkah menghubungkan dataset **YOLOv8 dari Roboflow** yang sudah Anda download ke dalam sistem **FruitGuard AI** sehingga dapat berjalan dengan AI yang sesungguhnya, bukan simulator.

---

## 📁 Struktur Dataset YOLOv8 dari Roboflow

Setelah Anda mengekspor dataset dalam format YOLOv8, Anda akan mendapatkan folder dengan struktur seperti ini:

```
nama-dataset-roboflow/
├── data.yaml           ← File konfigurasi (nama kelas, path dataset)
├── train/
│   ├── images/         ← Foto-foto untuk training
│   └── labels/         ← File label koordinat kotak pembatas (.txt)
├── valid/
│   ├── images/         ← Foto-foto untuk validasi
│   └── labels/
└── test/               ← (opsional)
    ├── images/
    └── labels/
```

---

## 🚀 Langkah 1: Latih Model di Google Colab (Gratis & Pakai GPU)

1. **Buka [Google Colab](https://colab.research.google.com/)** dan buat notebook baru.

2. **Aktifkan GPU Gratis:**
   - Menu **Runtime** → **Change runtime type**
   - Pilih **T4 GPU** → Klik **Save**

3. **Salin dan jalankan kode berikut di Colab** (satu sel per langkah):

### Sel 1 — Install Ultralytics YOLOv8 & Roboflow
```python
!pip install ultralytics roboflow -q
```

### Sel 2 — Download Dataset dari Roboflow
> ⚠ **Ganti kode ini** dengan kode export dari halaman Roboflow Anda.
> Di Roboflow, klik **Export Dataset** → Format: **YOLOv8** → **Show download code**
```python
from roboflow import Roboflow

# TEMPEL KODE EXPORT DARI ROBOFLOW DI SINI:
rf = Roboflow(api_key="API_KEY_ANDA_DI_SINI")
project = rf.workspace("nama-workspace-anda").project("nama-proyek-anda")
version = project.version(1)
dataset = version.download("yolov8")
```

### Sel 3 — Latih Model YOLOv8
```python
from ultralytics import YOLO

# Muat model dasar YOLOv8 nano (ringan & cepat)
model = YOLO('yolov8n.pt')

# Mulai training
# - data    : path ke data.yaml dari dataset Roboflow
# - epochs  : Jumlah putaran training (25-50 untuk awal)
# - imgsz   : Ukuran gambar (640 adalah standar)
# - patience: Berhenti otomatis jika tidak ada peningkatan akurasi
results = model.train(
    data=f"{dataset.location}/data.yaml",
    epochs=50,
    imgsz=640,
    patience=10,
    plots=True
)

print("✓ Training selesai!")
print(f"Model terbaik tersimpan di: runs/detect/train/weights/best.pt")
```

### Sel 4 — (Opsional) Lihat Hasil Performa
```python
import os
from IPython.display import Image

# Tampilkan grafik hasil training
Image('runs/detect/train/results.png', width=800)
```

4. **Download `best.pt`:**
   - Di panel kiri Google Colab, navigasi ke: `runs/detect/train/weights/`
   - Klik kanan file **`best.pt`** → **Download**

---

## 💻 Langkah 2: Hubungkan Model ke FruitGuard AI

1. **Salin file `best.pt`** yang sudah didownload ke dalam folder proyek:
   ```
   Siberhek Tekkom 2026/
   └── Siberhek Tekkom 2026/
       ├── models/
       │   └── best.pt     ← LETAKKAN DI SINI ✓
       ├── run.bat
       └── ...
   ```

2. **Jalankan sistem:**
   ```
   Klik dua kali pada run.bat
   ```
   atau dari terminal:
   ```powershell
   .\run.bat
   ```

3. **Buka browser:** [http://127.0.0.1:5000](http://127.0.0.1:5000)

4. **Verifikasi AI Engine aktif:**
   - Lihat badge di pojok kanan atas header: harus menampilkan **"YOLOv8 Deep Learning"**
   - Bukan "MobileNetV2 (Keras)" atau "OpenCV Heuristic"

---

## 🎯 Cara Kerja Triple AI Pipeline

Sistem FruitGuard AI menggunakan tiga lapis AI secara hierarkis:

```
Priority 1 ──► best.pt tersedia?
               YA → Gunakan YOLOv8 (Object Detection + Kualitas)
               TIDAK ▼

Priority 2 ──► fruit_classifier.h5 tersedia?
               YA → Gunakan MobileNetV2 (Klasifikasi gambar)
               TIDAK ▼

Priority 3 ──► OpenCV Heuristic (Fallback HSV, selalu aktif)
```

---

## ❓ FAQ

### Apakah dataset saya perlu memiliki kelas "fresh" dan "rotten"?
Ya, untuk mendapatkan hasil Grade QC yang akurat (A/B/C/REJECT), idealnya dataset Anda memiliki kelas seperti:
- `fresh_apple`, `rotten_apple`
- `fresh_banana`, `rotten_banana`
- Dan seterusnya.

Sistem FruitGuard AI akan otomatis mendeteksi kata kunci `fresh`, `rotten`, `busuk`, `segar` pada nama kelas dan menyesuaikan penilaian grade-nya.

### Berapa lama proses training?
- Dataset < 500 foto   : ~5 menit dengan GPU T4 Colab
- Dataset 500-2000 foto: ~15-30 menit
- Dataset > 2000 foto  : ~1-2 jam

### Apakah bisa dijalankan tanpa internet?
Ya! Setelah `best.pt` tersimpan di komputer, sistem berjalan sepenuhnya offline.

### Model dari Roboflow Universe bisa langsung dipakai?
Jika Anda menemukan model yang sudah dilatih (bukan hanya dataset) di Roboflow Universe, Anda bisa langsung mendownload `best.pt`-nya tanpa perlu training ulang. Cari di Roboflow Universe dengan filter **"Model"** yang sudah tersedia.
