"""Run explicitly behind an HTTPS reverse proxy. Never exposes the local admin panel."""
import os
from configuracao_local import load_local_settings
load_local_settings()
import uvicorn
from backend.voice.public import database_path

if __name__ == "__main__":
    if not os.getenv("GF_SDR_DATA_DIR") or not database_path().is_file():
        raise SystemExit("Defina GF_SDR_DATA_DIR com a pasta de dados existente e inicie a plataforma primeiro.")
    uvicorn.run("backend.voice.public:app", host="127.0.0.1", port=8781,
                proxy_headers=False, access_log=False, ws_max_size=32768,
                ws_max_queue=16, limit_concurrency=30)
