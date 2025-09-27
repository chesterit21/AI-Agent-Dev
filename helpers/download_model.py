from huggingface_hub import hf_hub_download

repo_id = "tensorblock/MiaLatte-Indo-Mistral-7b-GGUF"
filename = "MiaLatte-Indo-Mistral-7b-Q4_K_M.gguf"
custom_path = "models/MiaLatte-Indo-GGUF"

file_path = hf_hub_download(
    repo_id=repo_id,
    filename=filename,
    cache_dir=custom_path
)

print(f"Model berhasil didownload di: {file_path}")
