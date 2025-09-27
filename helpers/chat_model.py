import os
import gradio as gr
from llama_cpp import Llama

# ====== Config ======
# Build a robust path to the model file
# This makes the script runnable from any directory
SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, '..'))
MODEL_PATH = os.path.join(PROJECT_ROOT, "models/MiaLatte-Indo-GGUF/models--tensorblock--MiaLatte-Indo-Mistral-7b-GGUF/snapshots/db2f02f94c441967289d66b8fb7d145fb1ff67bf/MiaLatte-Indo-Mistral-7b-Q4_0.gguf")
# Set n_gpu_layers to -1 to offload all layers to the GPU if available.
# Use 0 if you want to run on CPU only.
N_GPU_LAYERS = -1 
N_CTX = 128000 # Context window size

print("Loading model (ini bisa beberapa menit)...")
# Initialize Llama model
llm = Llama(
    model_path=MODEL_PATH,
    n_gpu_layers=N_GPU_LAYERS,
    n_ctx=N_CTX,
    verbose=True # Enable verbose logging for debugging
)
print("Model berhasil dimuat!")

# ====== Chat Function ======
def chat_with_model(user_input, file_path=None):
    system_message = "Anda adalah asisten yang membantu dan selalu menjawab dalam bahasa Indonesia."
    
    if file_path and os.path.isfile(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                code_content = f.read()
            user_prompt = f"""Tugas: Terjemahkan dan jelaskan struktur kode berikut dalam bahasa Indonesia, step-by-step.
Kode:
{code_content}
Jika ada hal ambigu, jelaskan secara rinci."""
        except Exception as e:
            return f"Error reading file: {e}"
    else:
        user_prompt = user_input

    if not user_prompt:
        return "Mohon berikan pertanyaan atau path file."

    # Create a chat completion
    try:
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=128000, # Increased max_tokens for more detailed explanations
        )
        
        # Extract the response content
        output = response['choices'][0]['message']['content']
        return output
    except Exception as e:
        return f"Error during model inference: {e}"

# ====== Gradio UI ======
with gr.Blocks(theme=gr.themes.Soft()) as demo:
    gr.Markdown("## Chat AI + Terjemahan Struktur Kode (C# / ASP.NET)")
    gr.Markdown("Tanyakan sesuatu atau berikan path ke file kode untuk dijelaskan.")

    with gr.Row():
        with gr.Column(scale=2):
            user_input = gr.Textbox(label="Pertanyaan/Instruksi", lines=4, placeholder="Contoh: Jelaskan apa itu Dependency Injection di ASP.NET Core...")
            file_input = gr.Textbox(label="Path file kode (opsional)", lines=1, placeholder="/path/ke/file.cs")
        with gr.Column(scale=3):
            output_box = gr.Textbox(label="Jawaban Model", lines=10, interactive=False)

    submit_btn = gr.Button("Kirim")
    submit_btn.click(chat_with_model, inputs=[user_input, file_input], outputs=output_box)

print("Gradio UI is starting...")
demo.launch()