# Server side (nickflix-srv, Debian, Docker)

How NickFlix AI runs on the home server. Deployed under `~/ai/` on the server.

| Folder | What | Port |
|---|---|---|
| `bonsai/` | Bonsai 2.5 27B (PrismML llama.cpp, PTQ1_0 + MTP + vision) on the RTX 3080 Ti | 127.0.0.1:8089 |
| `qwen/` | Uncensored Qwen 27B across both GPUs (one model runs at a time) | 127.0.0.1:8089 |
| `proxy/` | **ai-proxy**: public front door, passes through, adds the model `nickflix-web`: internet access as tools the model calls itself (`web_search`, `open_url`) | 192.168.0.62 / 100.90.21.7 :8090 |
| `searxng/` | SearXNG meta search used by the proxy (no API keys) | 127.0.0.1:8898 |
| `use-model.sh` | switches models via the central manager (datatrack `POST /api/model?to=bonsai\|qwen`) | |

SearXNG's `settings.yml` (with its secret key) is created on the server only:
`use_default_settings: true`, `server.limiter: false`, `search.formats: [html, json]`.

Models live in `/mnt/fast/ai/models/`. The central model manager lives in the datatrack service (`~/docker/datatrack`).
