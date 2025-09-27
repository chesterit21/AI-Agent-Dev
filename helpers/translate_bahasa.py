
import argparse
import json
from deep_translator import GoogleTranslator
import ijson
from tqdm import tqdm

def translate_text(text, translator):
    """Menerjemahkan satu blok teks dan menangani error."""
    try:
        # Jika teks terlalu panjang, potong atau lewati
        if len(text) > 5000: # Batas karakter Google Translate API (unofficial)
            print(f"Warning: Text too long, skipping translation for: {text[:50]}...")
            return text
        translated_text = translator.translate(text)
        return translated_text if translated_text else text
    except Exception as e:
        print(f"Error during translation: {e}")
        return text # Kembalikan teks asli jika terjadi error

def process_json_object(obj, translator):
    """Secara rekursif menerjemahkan semua nilai string dalam objek JSON."""
    if isinstance(obj, dict):
        return {k: process_json_object(v, translator) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [process_json_object(elem, translator) for elem in obj]
    elif isinstance(obj, str):
        return translate_text(obj, translator)
    else:
        return obj

def main():
    """Fungsi utama untuk menjalankan proses terjemahan."""
    parser = argparse.ArgumentParser(description="Translate large JSON files from English to Indonesian.")
    parser.add_argument("--input-file", required=True, help="Path to the input JSON file.")
    parser.add_argument("--output-file", required=True, help="Path to the output JSON file.")
    args = parser.parse_args()

    print(f"Input file: {args.input_file}")
    print(f"Output file: {args.output_file}")

    translator = GoogleTranslator(source='en', target='id')
    translated_data = []

    try:
        with open(args.input_file, 'rb') as f_in:
            # Menggunakan ijson untuk streaming array JSON
            parser = ijson.parse(f_in)
            
            # Dapatkan total item jika memungkinkan untuk progress bar (mungkin tidak akurat untuk file sangat besar)
            # Untuk file besar, kita proses saja tanpa tahu totalnya
            print("Starting translation process... This may take a long time.")
            
            # Menggunakan ijson.items untuk mengambil setiap item dalam array root
            all_items = ijson.items(f_in, 'item')
            
            for item in tqdm(all_items, desc="Translating items"):
                translated_item = process_json_object(item, translator)
                translated_data.append(translated_item)

        # Menulis data yang sudah diterjemahkan ke file output
        with open(args.output_file, 'w', encoding='utf-8') as f_out:
            json.dump(translated_data, f_out, ensure_ascii=False, indent=4)
            
        print(f"Translation complete. Translated data saved to {args.output_file}")

    except FileNotFoundError:
        print(f"Error: Input file not found at {args.input_file}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        # Simpan progres yang sudah ada jika terjadi error
        if translated_data:
            error_output_path = args.output_file.replace('.json', '_partial.json')
            with open(error_output_path, 'w', encoding='utf-8') as f_out:
                json.dump(translated_data, f_out, ensure_ascii=False, indent=4)
            print(f"Partially translated data saved to {error_output_path}")


if __name__ == "__main__":
    main()
