from huggingface_hub import snapshot_download

snapshot_download(
    repo_id="agentica-org/DeepCoder-1.5B-Preview",
    local_dir="Models/DeepCoder-1.5B-Preview",
    local_dir_use_symlinks=False  # ini valid di Python API
)
