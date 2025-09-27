import os
from pathlib import Path
import json
import datasets
import pandas as pd
import pyarrow
import pyarrow.parquet as pq

def convert_individual_file_to_json(input_path: Path, output_path: Path):
    """
    Membaca satu file Parquet atau Arrow dan menyimpannya sebagai file JSON array.
    """
    try:
        table = None
        if input_path.suffix == ".parquet":
            table = pq.read_table(input_path)
            print(f"✅  Membaca file Parquet: {input_path}")
        elif input_path.suffix == ".arrow":
            table = pyarrow.feather.read_table(input_path)
            print(f"✅  Membaca file Arrow/Feather: {input_path}")
        else:
            return # Abaikan file yang tidak relevan

        # Konversi ke list of dictionaries
        records = table.to_pylist()

        # Pastikan direktori output ada
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Tulis ke file JSON
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=4, ensure_ascii=False)
        
        print(f"🎉 Berhasil dikonversi -> {output_path}")

    except Exception as e:
        print(f"❌ ERROR saat mengonversi file individual {input_path}: {e}")

def main():
    """
    Fungsi utama untuk menjalankan proses konversi.
    Mendukung dua mode: mode Dataset Hugging Face dan mode File Individual.
    """
    # --- PENGATURAN ---
    # Ganti value di bawah ini dengan path ke folder input Anda.
    # Bisa berupa folder dataset Hugging Face atau folder berisi file .parquet/.arrow
    INPUT_DIR_PATH = "source-data/csharp-collection-dataset"
    # ------------------

    input_root = Path(__file__).parent.parent.resolve() / INPUT_DIR_PATH
    output_root = Path(__file__).parent.parent.resolve() / "source-data" / "data-ekstrak-arrow" / input_root.name

    if not INPUT_DIR_PATH or INPUT_DIR_PATH == "ganti_dengan_path_folder_input_anda":
        print("🟡 Peringatan: Harap atur variabel 'INPUT_DIR_PATH' di dalam skrip.")
        return

    if not input_root.is_dir():
        print(f"❌ ERROR: Direktori input tidak ditemukan di: {input_root}")
        return

    # --- Mode 1: Deteksi dan proses sebagai Dataset Hugging Face ---
    if (input_root / "dataset_dict.json").exists():
        print("🔎 Terdeteksi dataset Hugging Face. Memulai mode konversi dataset...")
        try:
            output_root.mkdir(parents=True, exist_ok=True)
            dataset_dict = datasets.load_from_disk(str(input_root))
            print(f"  - Dataset berhasil dimuat. Ditemukan bagian: {list(dataset_dict.keys())}")

            for split_name, dataset_split in dataset_dict.items():
                output_file = output_root / f"{split_name}.json"
                print(f"  - Mengonversi bagian '{split_name}' ke {output_file}...")
                records = list(dataset_split)
                with open(output_file, "w", encoding="utf-8") as f:
                    json.dump(records, f, indent=4, ensure_ascii=False)
                print(f"  - Berhasil menyimpan: {output_file}")
            print("\n✨ Semua proses dataset selesai.")

        except Exception as e:
            print(f"❌ ERROR saat memproses dataset Hugging Face: {e}")
    
    # --- Mode 2: Fallback ke pemrosesan file individual ---
    else:
        print("🔎 Tidak terdeteksi dataset Hugging Face. Memulai mode konversi file individual...")
        
        files_to_process = list(input_root.rglob("*.parquet")) + list(input_root.rglob("*.arrow"))

        if not files_to_process:
            print("🟡 Tidak ada file .parquet atau .arrow yang ditemukan.")
            return

        print(f"  - Ditemukan {len(files_to_process)} file untuk diproses.")

        for file_path in files_to_process:
            relative_path = file_path.relative_to(input_root)
            output_path = output_root / relative_path.with_suffix(".json")
            convert_individual_file_to_json(file_path, output_path)
        
        print("\n✨ Semua proses file individual selesai.")

if __name__ == "__main__":
    main()
