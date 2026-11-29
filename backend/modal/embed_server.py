"""Modal serverless vLLM embedding server (OpenAI-compatible /v1/embeddings).

Deploy with:
    modal deploy backend/modal/embed_server.py
"""

import os
import subprocess

import modal

MODEL_NAME = os.environ.get("EMBEDDING_MODEL", "Alibaba-NLP/gte-Qwen2-1.5B-instruct")
VLLM_PORT = 8000

app = modal.App("craftlog-embed-server")

vllm_image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-devel-ubuntu22.04", add_python="3.11")
    .entrypoint([])
    .pip_install("vllm>=0.6.4")
    .env({"HF_XET_HIGH_PERFORMANCE": "1"})
)

hf_cache = modal.Volume.from_name("craftlog-hf-cache", create_if_missing=True)


@app.function(
    image=vllm_image,
    gpu="L4",
    volumes={"/root/.cache/huggingface": hf_cache},
    scaledown_window=900,
    timeout=1200,
)
@modal.concurrent(max_inputs=64)
@modal.web_server(port=VLLM_PORT, startup_timeout=180)
def serve() -> None:
    """Launch OpenAI-compatible vLLM embedding server on port 8000 (1536 dims)."""
    cmd = [
        "vllm",
        "serve",
        MODEL_NAME,
        "--runner",
        "pooling",
        "--convert",
        "embed",
        "--hf-overrides",
        '{"is_causal": true}',
        "--host",
        "0.0.0.0",
        "--port",
        str(VLLM_PORT),
        "--max-model-len",
        "4096",
        "--trust-remote-code",
    ]
    api_key = os.environ.get("MODAL_API_KEY")
    if api_key:
        cmd.extend(["--api-key", api_key])
    subprocess.Popen(cmd)
