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
