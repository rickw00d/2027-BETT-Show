# Install the BETT classroom on EdgeXpert

Use the Ollama setup below for the exhibition. The classroom launcher listens on port **8001** and connects to Ollama on **11434**. The Windows and simulated setups at the end use different ports.

## 1. Prepare the host

On Ubuntu, have Git, curl, Python 3.11 with venv and pip, and [Ollama for Linux](https://ollama.com/download/linux) available. Connect a USB camera and speakers for the full rehearsal. No microphone is needed. Keep internet access until the downloads and voice checks finish.

```bash
git clone https://github.com/rickw00d/2027-BETT-Show.git
cd 2027-BETT-Show/classroom
python3.11 -m venv .venv
.venv/bin/python -V
.venv/bin/python -m pip install -r requirements.txt
```

If Python 3.11 is unavailable and you already have uv, replace the venv creation command with `uv venv --python 3.11 --seed .venv`. The seed option installs pip for the voice installer. On an existing checkout, reuse the working Python 3.11 environment and keep your existing `.env`.

## 2. Configure Ollama

Run these commands from `classroom/`. If the first command cannot connect, start Ollama with `ollama serve` in a separate terminal and leave it running. Only start it if the service is down.

```bash
curl -fsS http://127.0.0.1:11434/api/tags
ollama pull qwen2.5vl:7b
if [ ! -e .env ]; then
  sed 's|^PUBLIC_URL=.*|PUBLIC_URL=http://127.0.0.1:8001|' .env.ollama.example > .env
fi
grep -E '^(PUBLIC_URL|TUTOR_BASE_URL|GRADER_BASE_URL|TUTOR_MODEL|GRADER_MODEL|MULTILINGUAL_TUTOR_MODEL)=' .env
```

For a local rehearsal, confirm that both model endpoints are `http://127.0.0.1:11434/v1`, both models are `qwen2.5vl:7b` and `PUBLIC_URL` is `http://127.0.0.1:8001`. The shared sample file defaults to 8000 for Windows. The command above adjusts it only when creating a new file. Environment variables take precedence over the file.

For the exhibition host's optional multilingual model, run `ollama pull qwen3.6:35b-a3b-mtp-q4_K_M` and, after the download succeeds, uncomment `MULTILINGUAL_TUTOR_MODEL=qwen3.6:35b-a3b-mtp-q4_K_M` in `.env`. Otherwise leave it commented to use the main tutor model. Speech synthesis requires the separate installation below.

## 3. Install offline speech

From `classroom/`, install the Hindi speech library and the camera diagnostic utility if missing. The setup script installs the Python voice packages, checks the downloaded files against `voice-models.sha256` and tests audio generation.

```bash
sudo apt-get install libespeak-ng1 psmisc
./setup-voice.sh
.venv/bin/python -m pip check
```

Expect audio for ten language settings, including Traditional and Simplified Chinese. Both Chinese options use a Mandarin voice. Check the [voice credits and rehearsal steps](DEMO.md#voice-credits) before the event.

## 4. Launch and rehearse

Move from `classroom/` to the repository root.

```bash
cd ..
./launch-bett.sh --preflight
./launch-bett.sh
```

Preflight reports missing devices and checks the maths engine, base model and speech generation. It does not start the server or open the camera. A stopped classroom is expected on first use. After launch, use another terminal to check `curl -fsS http://127.0.0.1:8001/api/info`.

1. Open [Student](http://127.0.0.1:8001/m). Switch between Primary, Secondary and Sixth form. Try **Show more questions**, select **Reply and playback language**, ask a question and press **Listen**. Check sound on the device displaying the page.
2. Open [Camera](http://127.0.0.1:8001/station) on the host, allow access and verify the live image. For a busy camera, run `fuser -v /dev/video*`, close the application using the camera and retry. If no device is listed, check the USB connection and device permissions.
3. Open two independent student sessions using separate browser profiles. In one, choose **Check my work** and submit anonymous work for teacher review. In [Teacher](http://127.0.0.1:8001/teacher), select that submission, draft feedback, review the text and recipient, then choose **Approve and share**. Check that only the selected student receives it. Test **Listen to feedback** with the student's chosen language.
4. Check [Class display](http://127.0.0.1:8001/wall). Repeat the rehearsal without internet access before relying on offline operation.

If launch fails, inspect `classroom/.bett/server.log` and check port 8001. The launcher reuses a running server. Changes to Python or `.env` require restarting the server, which clears in-memory work and feedback. Keep one Uvicorn worker. Clear class work and close student tabs between visitor groups.

## Local network

The launcher binds to loopback. For an isolated demonstration network, restrict inbound TCP 8001 to the approved visitor subnet at the host firewall first. Keep Ollama private. Set `PUBLIC_URL` in `classroom/.env` to the host's reachable LAN address including port 8001, without a page path. This controls the QR link. It does not change the bind address.

When port 8001 is free, use this command from `classroom/` instead of the local launcher.

```bash
.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 1 --no-proxy-headers
```

On another device, append `/m` or `/wall` to the LAN URL. Keep teacher controls on the host via loopback. Use localhost on the camera host or HTTPS for remote live camera access. On plain LAN HTTP use the photo file picker. Do not expose the classroom on the public internet.

## Other setups

- **Windows rehearsal** — from `classroom`, install `requirements.txt` with Python 3.11, copy `.env.ollama.example` to `.env` on a fresh checkout, keep port 8000 and pull `qwen2.5vl:7b`. Run `start_demo.cmd` with the same Python environment active. See [operator notes](DEMO.md).
- **Simulated inference** — use a separate checkout with the core requirements installed and no Ollama `.env` or model environment overrides. From `classroom/`, run `python mock_llm.py` in one activated terminal and `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers` in another. Open [Student on port 8000](http://127.0.0.1:8000/m). The mock occupies 8001 and returns simulated responses. Keep it separate from the exhibition server.
- **Optional OpenClaw teacher suggestions** — with Node.js (tested with v24.24.0), run `npm ci --prefix deploy/assistant-runtime --ignore-scripts --no-audit --no-fund` from `classroom/`. Use local Ollama with the base model. No external messaging channel is required.
- **Experimental vLLM** — `.env.example` and the scripts in `deploy/` describe a separate two-model configuration. ARM64 image compatibility and memory allocation still need verification.
