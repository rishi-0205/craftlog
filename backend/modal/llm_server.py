"""Modal serverless vLLM chat inference server (OpenAI-compatible /v1).

Deploy with:
    modal deploy backend/modal/llm_server.py
"""

import os
import subprocess

import modal

MODEL_NAME = os.environ.get("LLM_MODEL", "Qwen/Qwen2.5-7B-Instruct")
VLLM_PORT = 8000

app = modal.App("craftlog-llm-server")

vllm_image = (
    modal.Image.from_registry("nvidia/cuda:12.8.0-devel-ubuntu22.04", add_python="3.11")
    .entrypoint([])
    .pip_install("vllm>=0.6.4")
    .env(
        {
            "HF_XET_HIGH_PERFORMANCE": "1",
            "VLLM_USE_FLASHINFER_SAMPLER": "0",
        }
    )
)

hf_cache = modal.Volume.from_name("craftlog-hf-cache", create_if_missing=True)


@app.function(
    image=vllm_image,
    gpu="L4",
    volumes={"/root/.cache/huggingface": hf_cache},
    scaledown_window=900,
    timeout=1200,
)
@modal.concurrent(max_inputs=32)
@modal.web_server(port=VLLM_PORT, startup_timeout=180)
def serve() -> None:
    """Launch OpenAI-compatible vLLM chat server on port 8000."""
    cmd = [
        "vllm",
        "serve",
        MODEL_NAME,
        "--host",
        "0.0.0.0",
        "--port",
        str(VLLM_PORT),
        "--max-model-len",
        "8192",
    ]
    api_key = os.environ.get("MODAL_API_KEY")
    if api_key:
        cmd.extend(["--api-key", api_key])
    subprocess.Popen(cmd)
