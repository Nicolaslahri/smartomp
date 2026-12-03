#!/usr/bin/env bash
# smartomp installer for Linux (Hyprland PC). First time:  git clone https://github.com/Nicolaslahri/smartomp && smartomp/install.sh
# Later updates:  smartomp update
# Syncs the common + linux skills and the ground rules into ~/.omp/agent. Adds model entries that are missing; never changes existing ones.
set -e
cd "$(dirname "$0")"
A="$HOME/.omp/agent"; mkdir -p "$A/skills"
for d in common/skills/* linux/skills/*; do n=$(basename "$d"); rm -rf "$A/skills/$n"; cp -r "$d" "$A/skills/$n"; done
cp linux/AGENTS.md "$A/AGENTS.md"
# HyperFrames (HeyGen, Apache-2.0) motion-graphics skills, fetched fresh from upstream (skills folder only)
HF="$HOME/.cache/smartomp/hyperframes"
if [ -d "$HF/.git" ]; then git -C "$HF" pull -q --ff-only || true; else rm -rf "$HF"; git clone -q --depth 1 --filter=blob:none --sparse https://github.com/heygen-com/hyperframes "$HF" && git -C "$HF" sparse-checkout set skills; fi
for s in hyperframes hyperframes-cli hyperframes-registry media-use; do rm -rf "$A/skills/$s"; cp -r "$HF/skills/$s" "$A/skills/$s"; done
if ! grep -q "^  nickflix:" "$A/models.yml" 2>/dev/null; then
  KEY=local   # the server needs no key on the home network / Tailscale (since 2026-11-30)
  [ -f "$A/models.yml" ] || echo "providers:" > "$A/models.yml"
  cat >> "$A/models.yml" <<YML
  nickflix:
    baseUrl: http://192.168.0.62:8090/v1
    api: openai-completions
    apiKey: $KEY
    models:
      - id: qwen3.8-27b
        name: NickFlix AI
        contextWindow: 98304
        maxTokens: 16384
        reasoning: false
        input: [text, image]
      - id: qwen-uncensored
        name: Qwen 27B uncensored (server, both GPUs)
        contextWindow: 65536
        maxTokens: 16384
        reasoning: false
        input: [text]
YML
  chmod 600 "$A/models.yml"
fi
# The main PC's model (added 2026-12-03): added on its own so machines installed earlier get it too
if ! grep -q "^  nickflix-pc:" "$A/models.yml" 2>/dev/null; then
  cat >> "$A/models.yml" <<YML
  # Looped Qwen3.8-Flash-Next on the main PC's RTX 4090, through the same server address. Answers only while the main PC serves it.
  nickflix-pc:
    baseUrl: http://192.168.0.62:8090/v1
    api: openai-completions
    apiKey: local
    models:
      - id: qwen3.8-flash-next
        name: Flash Next (main PC)
        contextWindow: 262144
        maxTokens: 16384
        reasoning: false
        input: [text, image]
YML
  chmod 600 "$A/models.yml"
fi
omp config set browser.relay true >/dev/null; omp config set computer.enabled true >/dev/null
# plain `omp` uses the server model too
omp config set modelRoles '{"default":"nickflix/qwen3.8-27b","smol":"nickflix/qwen3.8-27b","slow":"nickflix/qwen3.8-27b","plan":"nickflix/qwen3.8-27b"}' >/dev/null; omp config set modelProviderOrder '["nickflix"]' >/dev/null
fish -c "set -Ux HYPERFRAMES_NO_TELEMETRY 1; set -Ux OMP_NO_WEBP 1" 2>/dev/null || true
mkdir -p "$HOME/.local/bin"; for b in bin/*; do ln -sf "$PWD/$b" "$HOME/.local/bin/$(basename "$b")"; done
echo "NickFlix AI skills installed: $(ls "$A/skills" | tr '\n' ' ')"
