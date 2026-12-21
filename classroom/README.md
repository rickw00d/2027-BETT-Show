# Install the BETT classroom on EdgeXpert

For the automated Ubuntu installation, see [INSTALL.md](../INSTALL.md). The steps below describe the manual alternative.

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

### Intranet at boot

The normal launcher stays on loopback. For a trusted exhibition LAN, install the optional gateway after completing the local setup. Use anonymous demonstration data only. HTTP traffic is unencrypted and anyone in the allowed subnet can use the student APIs. First restrict inbound TCP 8001 to the approved subnet at the host firewall. Keep Ollama on loopback and confirm its service starts at boot.

Run from `classroom/` as the demo user on Ubuntu with systemd. Replace the example interface and private IPv4 network with the approved values from the host. The installer checks for a matching address and enables user lingering, so this account’s enabled user services can run before login and after logout.

```bash
ip -4 route
systemctl is-enabled ollama
./deploy/install-intranet.sh eth0 192.168.50.0/24
systemctl --user is-enabled bett-classroom bett-intranet
```

Installation leaves running sessions alone. Both units start on the next boot. To start immediately **when port 8001 is free on both addresses**, run `systemctl --user start bett-intranet`. This also starts the single classroom worker. Stopping a previous classroom clears in-memory work and feedback.

```bash
systemctl --user status bett-classroom bett-intranet
journalctl --user -u bett-intranet -b -n 30
```

The gateway selects an address on the configured interface at startup. If no address matches, systemd retries every ten seconds. The journal shows the student URL. Open `http://HOST_IP:8001/m` and `http://HOST_IP:8001/wall` from a second device. The LAN display provides the student QR code. Keep using [Teacher](http://127.0.0.1:8001/teacher) locally. For remote cameras use photo upload or provide HTTPS for live preview.

If the DHCP address changes during use, run `systemctl --user restart bett-intranet`. This preserves classroom state. Rerun the installer after moving the checkout or changing interface or subnet. To remove LAN access while retaining the local classroom, run `systemctl --user disable --now bett-intranet`. To also disable local startup, run `systemctl --user disable bett-classroom`. Lingering is account-wide. Only disable it with `loginctl disable-linger "$USER"` if no other user services need it.

## Internet access

Follow [Internet mode](../INSTALL.md#internet-mode) for an optional authenticated Cloudflare Tunnel. The LAN gateway still rejects teacher requests. Remote teachers sign in through the separate HTTPS gateway. The three modes share one classroom.

Use [Teacher settings](../INSTALL.md#teacher-settings) to change the teacher password, manage classroom codes, sign out online students and display the student QR code. For [one teacher monitor and student phones](../INSTALL.md#phone-sign-in-with-one-monitor), choose **Show full screen** below the Settings QR code. Scanning fills in the saved classroom code. Visitors tap **Join class**. The public display QR stays URL-only. The settings page requires the Internet gateway. If the local classroom works but the public URL fails, see [Cloudflare troubleshooting](../INSTALL.md#cloudflare-troubleshooting).

## Other setups

- **Windows rehearsal** — from `classroom`, install `requirements.txt` with Python 3.11, copy `.env.ollama.example` to `.env` on a fresh checkout, keep port 8000 and pull `qwen2.5vl:7b`. Run `start_demo.cmd` with the same Python environment active. See [operator notes](DEMO.md).
- **Simulated inference** — use a separate checkout with the core requirements installed and no Ollama `.env` or model environment overrides. From `classroom/`, run `python mock_llm.py` in one activated terminal and `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers` in another. Open [Student on port 8000](http://127.0.0.1:8000/m). The mock occupies 8001 and returns simulated responses. Keep it separate from the exhibition server.
- **Optional OpenClaw teacher suggestions** — with Node.js (tested with v24.24.0), run `npm ci --prefix deploy/assistant-runtime --ignore-scripts --no-audit --no-fund` from `classroom/`. Use local Ollama with the base model. No external messaging channel is required.
- **Experimental vLLM** — `.env.example` and the scripts in `deploy/` describe a separate two-model configuration. ARM64 image compatibility and memory allocation still need verification.
