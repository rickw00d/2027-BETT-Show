# Install BETT 2027 on MSI EdgeXpert

Use a normal desktop account on Ubuntu with permission to run individual commands through `sudo`. Start online. Choose **local** for a single computer or **intranet** for student devices and a separate display. Run commands from the repository root unless indicated.

## 1. Check the machine

The reference machine runs Ubuntu 24.04 on NVIDIA GB10 (ARM64). Use the vendor's GPU driver. Run `nvidia-smi -L` and confirm the GPU is listed. Check `free -h` and `df -h .`. Budget at least 15 GB of free space for the base setup including downloads and caches, plus space for Ollama itself if missing. This is a planning allowance. A minimum RAM requirement for other machines has not been measured. Omit the optional larger language model on first installation.

Use a USB camera for live worksheets and speakers for playback. No microphone is required. Keep the checkout on a drive available before login for automatic startup. If Git is absent, run `sudo apt-get update && sudo apt-get install -y git`.

## 2. Install locally

```bash
git clone https://github.com/rickw00d/2027-BETT-Show.git
cd 2027-BETT-Show
./install-bett.sh
```

For a new **intranet** installation, use the command in section 3 in place of the last line. With an existing checkout, skip cloning. Do not run the whole installer under sudo.

The script installs missing Ubuntu dependencies and creates a Python 3.11 virtual environment. If necessary it installs [uv](https://docs.astral.sh/uv/getting-started/installation/) in a private bootstrap environment to obtain Python. It asks before running the [official Ollama Linux installer](https://docs.ollama.com/linux). Review that installer or install Ollama separately if required by your organisation. The script reuses a running local Ollama, obtains `qwen2.5vl:7b` if missing, verifies the voice files against their SHA-256 checksums and tests ten language settings. Allow access to Ubuntu package mirrors, PyPI, GitHub, Ollama and Hugging Face during setup.

A new `classroom/.env` uses the loopback Ollama endpoint on 11434 and classroom URL on 8001. Existing settings are preserved. If validation stops, check exported variables and the [manual configuration](classroom/README.md#2-configure-ollama). Keep credentials and models outside Git. Use `./install-bett.sh --prepare-only` to install dependencies, models and configuration without starting a classroom. It may still start Ollama.

The default command starts or reuses the local classroom. Open [Teacher](http://127.0.0.1:8001/teacher), [Student](http://127.0.0.1:8001/m), [Camera](http://127.0.0.1:8001/station) or [Display](http://127.0.0.1:8001/wall). On subsequent local starts use `./launch-bett.sh`. Running the default installer does not disable a previously enabled gateway.

## 3. Optional intranet and automatic startup

Use a trusted, isolated demonstration network and anonymous work. The gateway uses plain HTTP. Anyone in the permitted subnet can submit work and use the tutor. Do not forward these ports to the internet. Leave the teacher console and Ollama on loopback.

1. Run `ip -4 route`. Find the directly connected route for the exhibition network. For example, `192.168.50.0/24 dev eth0 proto kernel scope link src 192.168.50.10` gives subnet `192.168.50.0/24`, interface `eth0` and host IP `192.168.50.10`. Ignore Docker bridges and the default gateway. Substitute your approved values throughout.
2. Check `sudo ufw status verbose`. For an **active** UFW firewall with default incoming deny and no broader rule allowing port 8001, the example below allows the demonstration subnet. If UFW is inactive, another firewall manages the host, or the current rules allow wider access, arrange the equivalent restriction with the network administrator before proceeding. Do not enable a firewall blindly over a remote connection. See [Ubuntu firewall guidance](https://documentation.ubuntu.com/server/how-to/security/firewalls/).

```bash
sudo ufw allow in on eth0 from 192.168.50.0/24 to any port 8001 proto tcp
sudo ufw status numbered
```

3. Run the following as the signed-in demo user. This enables Ollama at boot, user lingering and two systemd user services. Lingering allows all enabled services of this account to run before login and after logout.

```bash
./install-bett.sh --intranet eth0 192.168.50.0/24
systemctl is-enabled ollama
loginctl show-user "$USER" -p Linger
systemctl --user is-enabled bett-classroom bett-intranet
```

Expect `enabled` for each service and `Linger=yes`. An existing manually launched classroom stays running. In that case the new units take over at the next boot. **A restart or reboot clears in-memory classroom work and feedback.** Finish the session first. For a fresh setup with port 8001 free, the installer starts both services immediately.

## 4. Verify before the event

1. Run `./launch-bett.sh --preflight` on the host. Confirm the model, maths check and all voices. Check the camera preview and actual speaker output in the browser. Submit a real anonymous maths question and wait for a reply. The info endpoint alone cannot verify inference.
2. For intranet mode, open `http://192.168.50.10:8001/wall` on another device using the actual host IP. Scan its QR code to open `/m`. The loopback display is for local rehearsal. Use photo upload remotely unless HTTPS is available for live camera access.
3. Try `/teacher` through the LAN address and expect HTTP 403. Open the teacher console locally. With two independent student sessions verify neither receives a private draft and only the selected student receives the approved text. Follow the [rehearsal checklist](classroom/README.md#4-launch-and-rehearse).
4. When ready to clear the session, reboot the host and leave it at the login screen. Repeat the student question and display test from another device **before signing in**. A DHCP reservation makes this easier. Then sign in and check the services below. Repeat offline with the local network connected and internet access disconnected.

```bash
systemctl is-active ollama
systemctl --user is-active bett-classroom bett-intranet
journalctl --user -b -u bett-classroom -u bett-intranet -n 50 --no-pager
curl -fsS http://127.0.0.1:8001/api/info
```

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Python or pip error | Run `classroom/.venv/bin/python -V` and `classroom/.venv/bin/python -m pip check`. If the environment is incompatible, stop the classroom after the session, rename the old environment as a backup and rerun setup. |
| No AI reply | Check `ollama list`, `systemctl status ollama` and `journalctl -u ollama -b -n 50`. Run `ollama pull qwen2.5vl:7b` if missing. Check `ollama ps` during inference. |
| Port in use | Run `ss -ltnp 'sport = :8001'`. Expect one loopback listener plus one LAN listener in managed intranet mode. Identify any other owner before stopping it. Do not run two classroom workers. |
| Only localhost works | Check the interface and subnet, firewall and client isolation. Inspect the journal for the student URL. After a DHCP change, run `systemctl --user restart bett-intranet`. This leaves the classroom running. |
| Startup fails | For manual starts inspect `classroom/.bett/server.log`. For managed starts use the journal above. Check that the checkout is available at boot and the systemd user session supports lingering. |
| No voice or preview | Run `(cd classroom && ./setup-voice.sh)` online. Check browser sound and camera permissions. Use `fuser -v /dev/video*` to identify another camera user. |

## Update and roll back LAN access

Schedule downtime. Check `git status -sb` and preserve local edits before updating. Stop managed services with `systemctl --user stop bett-intranet bett-classroom` or end the manual launcher from its terminal. Run `git pull --ff-only origin main`, then repeat your original installer command with the correct network parameters. Run the checks in section 4. To test the backend, run `(cd classroom && .venv/bin/python -m unittest discover -s tests)`.

To turn off managed LAN access, run `systemctl --user disable --now bett-intranet`. Confirm the LAN listener has gone with `ss`. Remove only the firewall rule added for this deployment, for example `sudo ufw delete allow in on eth0 from 192.168.50.0/24 to any port 8001 proto tcp`. For local startup and lingering options see [service management](classroom/README.md#intranet-at-boot).

## Internet mode

Use a **dedicated named Cloudflare Tunnel** with a hostname in your Cloudflare account. The local classroom and LAN gateway keep their existing addresses. The new HTTPS gateway runs on loopback port 8010 and forwards approved requests to the same classroom on 8001. Ollama remains local. GitHub holds the code only.

**Privacy and scope.** This is a demonstration with a shared classroom, including teacher review of work from all three modes. Use anonymous examples. Cloudflare terminates HTTPS and processes traffic, including prompts, photos and feedback. A teacher password grants full teacher controls, including approval and reset. Keep it separate from the student code. For a restricted audience, configure [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/) for the entire hostname before publication. Keep the built-in sign-in as well. Do not expose a real student deployment with shared credentials.

### Connect the hostname

1. Finish section 3. Confirm the local classroom responds on port 8001 and `systemctl --user is-enabled bett-classroom` returns `enabled`. Run the commands below from the repository root as the same desktop user. Replace `classroom.example.org` with a dedicated, lowercase hostname. The preflight downloads the [official cloudflared release](https://github.com/cloudflare/cloudflared/releases) if absent and checks its published SHA-256 digest. It does not create credentials or start a tunnel.

   ```bash
   ./classroom/deploy/install-internet.sh --check classroom.example.org
   ```

2. In the [Cloudflare dashboard](https://dash.cloudflare.com/) open **Networking → Tunnels** and create a dedicated remotely managed **Cloudflared** tunnel. Follow the [named tunnel guide](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/). Use only the token from the connector command. Skip the system-wide service installation because the script manages its own connector. Keep the token out of chat, screenshots, Git and shell history. [Quick Tunnels](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/) lack the server-sent events used by the tutor.

3. Run the installer in a private terminal. Paste only the token at the hidden prompt. It creates owner-only credentials under `~/.config/bett-classroom/` and enables `bett-internet` and `bett-tunnel` at boot. The connector uses [the token file option](https://developers.cloudflare.com/tunnel/reference/run-parameters/) and the token stays out of the unit files. Existing passwords are reused. Rerunning this command signs out online users.

   ```bash
   ./classroom/deploy/install-internet.sh classroom.example.org
   systemctl --user is-active bett-internet bett-tunnel
   journalctl --user -u bett-internet -u bett-tunnel -b -n 30 --no-pager
   ```

4. In the dedicated tunnel select **Routes → Add route → Published application**. Set the exact hostname and service **HTTP** `127.0.0.1:8010` with no path or Host header override. Require HTTPS at the edge. Bypass caching for this hostname and do not rewrite HTML or scripts. Do not publish ports 8001 or 11434, add a router port forward or open inbound port 8010. A successful local check does not prove public DNS and TLS work.

### Sign in and test

Read each secret separately on the host, away from the public screen. Use `cat ~/.config/bett-classroom/student` for the classroom code and `cat ~/.config/bett-classroom/teacher` privately for the teacher password. Never share the tunnel token. Use separate browser profiles for teachers and visitors because cookies are shared across tabs.

| Address on the HTTPS hostname | Test from a different network |
| --- | --- |
| `/m` | Enter the student code, ask a question and check the streamed answer and speech. |
| `/station` | Enter the student code and allow camera permission for a sample worksheet. |
| `/wall` | Enter the student code. The QR code should open this hostname's `/m` without including a secret. |
| `/teacher` | Verify the student code cannot log in. In a separate teacher profile sign in with the teacher password. Repeat the two-student approval test in section 4. |
| `/logout` | Confirm sign-out, close all classroom tabs and check that reopening the page requires sign-in. |

The gateway keeps sessions in memory for up to one hour for teachers or four hours for students. It limits sign-in attempts per source IP and actions per session. A shared NAT can cause throttling during group sign-in. After a 429 wait a minute. Signing in again creates a new student identity. For login loops check the hostname, HTTPS, cookies and Cloudflare headers. For 502 errors check both gateway and classroom services. A disconnected tunnel requires checking the connector journal, token and outbound network access.

### Stop, update or rotate credentials

- To disable online access now and at boot, run `systemctl --user disable --now bett-tunnel bett-internet`. Local and intranet modes stay active. Remove the published route in Cloudflare if retiring the hostname.
- To resume with unchanged credentials, run `systemctl --user enable --now bett-internet bett-tunnel`. To update the connector, run `UPDATE_CLOUDFLARED=1 ./classroom/deploy/install-internet.sh classroom.example.org` during a maintenance window.
- To rotate a classroom password, disable both online services, move the corresponding `teacher` or `student` file to a protected backup outside the checkout and rerun the installer. For a compromised connector token rotate it in Cloudflare first, remove the old token file from use and rerun the installer. Do not publish the contents of the credentials directory.
- Reboot only after finishing the session. Test all enabled modes before desktop login. If the WAN fails, switch to the local or LAN URLs. In-memory work clears when the classroom worker restarts.
