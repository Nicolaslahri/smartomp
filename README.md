# smartomp: NickFlix AI for oh-my-pi

Agent setup for **oh-my-pi (omp)** running on the NickFlix home server model (Bonsai 2.5 27B on an RTX 3080 Ti). It includes skills split per OS, so each machine only loads what it needs.

```
common/skills/fast-chrome          browser tasks (Linux + Windows)
linux/AGENTS.md + linux/skills/    Hyprland desktop, system, apps
windows/AGENTS.md + windows/skills/ Windows desktop (UI Automation), system, apps
```

## Install on Windows (one line in PowerShell)
```powershell
irm https://raw.githubusercontent.com/Nicolaslahri/smartomp/main/install.ps1 | iex
```
Then open a new terminal and run `nickflix`. No API key needed: the server answers on the home network and Tailscale only. Guide: https://home.shizuka.in/ai/

Update later: `smartomp-update` (re-runs the installer; keeps your key).

## Install on Linux
```bash
git clone https://github.com/Nicolaslahri/smartomp ~/smartomp && ~/smartomp/install.sh
```
Update later: `smartomp update`. Other commands: `smartomp status`, `smartomp watch` (live log of every step), `smartomp model bonsai|qwen`, `nickflix`, `qwen-ai`, `flashnext` (Flash Next on the main PC's 4090; only while the main PC serves it).

## Models on the server (port 8090, one at a time)
Switching goes through ONE central manager on the server: `GET/POST https://data.shizuka.in/api/model?to=bonsai|qwen` (refuses while the model is answering someone; `&force=1` overrides). The guide page buttons, `smartomp model`, `nickflix` and `qwen-ai` all use it.

- `qwen3.8-27b`: NickFlix AI (Bonsai), the default, ~160 tok/s, sees images (vision module).
- `qwen-uncensored`: Huihui Qwen 27B abliterated, both GPUs, ~55 tok/s. Switch on the server with `~/ai/use-model.sh qwen|bonsai`.

No secrets are stored in this repo (and none are needed).

## Adobe Premiere Pro (Windows)
The installer adds a small local bridge inside Premiere (`%APPDATA%/Adobe/CEP/extensions/smartomp-bridge`, listens on 127.0.0.1:7171 only) and a `ppro` command. The agent edits by sending scripts, not by clicking and taking screenshots, which keeps the context small.

- Restart Premiere once after installing, then check with `ppro ping`. If it does not answer, open **Window > Extensions > smartomp bridge** once.
- `ppro info` shows the project and timeline as JSON; `ppro run edit.jsx` runs a script; `ppro frame 12` saves one frame as PNG.
- Text and title animations are rendered with HyperFrames (transparent MOV) and placed on upper tracks, or come from .mogrt templates.
- Skill: `windows/skills/premiere-pro` (with recipes for Shorts, silence removal, beat zooms, lower thirds, B-roll).

## Motion graphics
The [HyperFrames](https://github.com/heygen-com/hyperframes) skills (HeyGen, Apache-2.0) are fetched fresh from upstream by the installers, plus our own `motion-graphics` house rules (no telemetry, no cloud, local render, quality bar). Ask: "make a 30 second video about ...".
