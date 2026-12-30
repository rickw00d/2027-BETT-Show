# Install BETT 2027 on MSI EdgeXpert

Use a normal desktop account on Ubuntu with permission to run individual commands through `sudo`. Start online. Choose **local** for a single computer or **intranet** for student devices and a separate display. Run commands from the repository root unless indicated.

For the 50-student exhibition setup, install the managed classroom in section 3, then [enable the llama.cpp fast tutor](#optional-gb10-fast-tutor-for-50-simultaneous-questions) before the checks in section 4. The basic installer leaves Ollama in charge of both text and images.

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

The script installs missing Ubuntu dependencies and creates a Python 3.11 virtual environment. If necessary it installs [uv](https://docs.astral.sh/uv/getting-started/installation/) in a private bootstrap environment to obtain Python. It asks before running the [official Ollama Linux installer](https://docs.ollama.com/linux). Review that installer or install Ollama separately if required by your organisation. The script reuses a running local Ollama, obtains `qwen2.5vl:7b` if missing, verifies the British English voice files against their SHA-256 checksums and tests playback. Allow access to Ubuntu package mirrors, PyPI, GitHub, Ollama and Hugging Face during setup.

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

### Show two QR codes for the EdgeXpert hotspot

Use the EdgeXpert's WPA-protected exhibition hotspot. Set up the intranet gateway in section 3 on the hotspot's own Wi-Fi interface and private subnet. Run `ip -br -4 addr` on the host to find the hotspot IP. From a phone already connected to that hotspot, verify `http://<hotspot-ip>:8001/m` loads.

Edit the existing private `classroom/.env` on the EdgeXpert and add these settings. Enter the actual SSID and passphrase and replace the example address with the hotspot IP. Keep `PUBLIC_URL` as configured for the classroom service.

```dotenv
BOOTH_WIFI_SSID=EdgeXpert-Classroom
BOOTH_WIFI_PASSWORD=
BOOTH_WIFI_URL=http://10.42.0.1:8001
```

Restart the classroom service after the current session. Refresh existing phone tabs to enable delivery acknowledgements. Open the [combined teacher workspace](http://127.0.0.1:8001/teacher) on the EdgeXpert. Choose **Class display** to hide private work while visitors scan. Use **Back to teacher** once the monitor is private again. A [standalone display](http://127.0.0.1:8001/wall) is also available. Scan **1. Join EdgeXpert Wi-Fi**, confirm joining on the phone, then scan **2. Open the student page**. If the phone reports limited internet access, stay connected to the Wi-Fi for the local classroom. The first QR code contains the hotspot password, so show this display only to visitors invited to use that network. The LAN and Internet display pages keep their usual student link.

### Moving the protected booth between venues

On the configured GB10-B, join **BETT-GB10-B** and open **http://10.42.0.1** in a browser. The short link redirects to **http://10.42.0.1:8001/m**. The second QR code uses the full address directly. Keep the explicit `http://` scheme. Joining Wi-Fi alone does not open a captive portal.

The access point has a fixed gateway of `10.42.0.1/24`. A phone should get a different `10.42.0.x` address by DHCP. Leave IP configuration on automatic. Do not enter a new venue Ethernet address in the hotspot QR settings. If the browser insists on HTTPS, use the full HTTP QR link. If the phone switches networks, choose to stay on the booth Wi-Fi and temporarily disable mobile data or a conflicting VPN, then restore the previous settings after testing.

The wired gateway waits for its approved subnet and rebinds when DHCP changes the address within it. It does not automatically expose the classroom on a new venue subnet. If the venue also uses `10.42.0.0/24`, disconnect the conflicting uplink for an offline demo or reconfigure the networks before showing the class. Never assign `10.42.0.1` to the phone.

#### Verify or restore the GB10-B shortcut

The shortcut is an add-on for an existing dedicated WPA access point with NetworkManager shared IPv4, `bett-booth.service`, the `inet bett_booth` firewall in `/etc/bett-booth.nft` and a separate `bett-hotspot.service` user gateway. Run the checks as the classroom account. A waiting wired service can be active without a listener.

```bash
ip -br -4 addr
systemctl is-active bett-booth.service bett-access.timer
systemctl --user is-active bett-classroom bett-hotspot
curl --noproxy '*' -fsSL -o /dev/null -w '%{url_effective} %{http_code}\n' http://10.42.0.1/
```

Expect the full student URL and 200. Test from a real phone as well. If the full URL works but the shortcut is missing after reinstalling system files, restore it with `bash classroom/deploy/hotspot/install.sh wlP9s9`, substituting the active booth Wi-Fi interface. The installer checks the active AP profile, adds a dedicated nftables table and installs a system timer. It does not create a new hotspot or change the wired allowed subnet.

While the booth service is active, the timer checks the saved Wi-Fi profile, address and firewall tables roughly every 20 seconds. Stop the booth service before deliberately switching Wi-Fi profiles. The check cannot override a hardware radio block, fix a broken adapter or force a phone to select the local route.

## 4. Verify before the event

1. Run `./launch-bett.sh --preflight` on the host. Confirm the model, maths check and British English voice. Check the camera preview and actual speaker output in the browser. Submit a real anonymous maths question and wait for a reply. The info endpoint alone cannot verify inference.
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
| Fast tutor unavailable | Check [fast tutor readiness and recovery](#fast-tutor-checks) and the classroom journal. |
| No AI reply with standard Ollama | Check `ollama list`, `systemctl status ollama` and `journalctl -u ollama -b -n 50`. Run `ollama pull qwen2.5vl:7b` if missing. Check `ollama ps` during inference. |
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

### Teacher settings

After installing Internet mode, open **Settings** in the teacher navigation bar. The workspace keeps your draft while you switch between **Teacher**, **Class display**, **Student**, **Camera** and **Settings**. Leaving Camera releases the webcam. Open [Teacher](http://127.0.0.1:8001/teacher) locally without signing in. For remote access, sign in as a teacher at `https://classroom.example.org/settings` using your own hostname. On the host, [local settings](http://127.0.0.1:8010/settings) require the internet gateway to be running and the current teacher password to change saved credentials. Students cannot use these controls.

For a remote demonstration, choose **Create student PIN** for a shared six-digit PIN valid for one hour. On the EdgeXpert only, **Create teacher PIN** issues a private six-digit PIN for one sign-in within five minutes. Creating a replacement or selecting **Cancel PIN** stops new sign-ins with the old PIN. Existing sessions stay connected. Use **Saved credentials and online sessions** for permanent changes and the invitation QR.

- **Scan to join** uses the current saved code. Follow the [single-monitor instructions](#phone-sign-in-with-one-monitor) to invite students.
- **Generate code** creates a candidate. Use **Show** to check a manually entered code. Use **Copy code** if you need a manual backup. Choose **Save classroom code** and confirm. Only share the new code after you see the success message. Manual codes must contain 12–120 characters. Saving signs out all online student sessions, including displays and camera stations.
- **Sign out all online students** preserves the current code. Students can rejoin with it.
- **Change password** requires the current password and a distinct new password of 32–120 characters entered twice. Other online teachers must sign in again. A change from the host signs out all online teachers.

Keep the teacher password and classroom code distinct. Avoid leading or trailing spaces. **Copy link** and the **class display** QR contain only the student URL. The new code field in Settings starts blank. To retrieve the existing code privately, follow [Sign in and test](#sign-in-and-test).

Saved credentials survive gateway restarts. Temporary PINs and online sessions expire on restart. No classroom restart is needed. Local and LAN users stay connected. Signing out does not clear class work, but a new sign-in starts a different inbox.

### Phone sign-in with one monitor

The invitation QR is part of Internet mode. It works with the existing tunnel and needs no extra public route. For an existing installation upgrading to this release, pull the update from a clean checkout with `git pull --ff-only origin main`, then run `systemctl --user restart bett-internet` between sessions. This reloads the gateway and signs out online users. For installed LAN and hotspot gateways, also restart the corresponding user units (`bett-intranet` and `bett-hotspot`) so they serve the shared stylesheet. Refresh the teacher tab. A fresh installation already includes this feature.

1. **Prepare privately.** Verify the public student page opens from a phone on mobile data. Open **Settings → Saved credentials and online sessions** on the teacher computer. The QR code below **Generate code** works even when the new code field is blank. Generating or typing a draft leaves the current invitation active until you save.
2. **Invite the group.** Select **Show full screen**. Each student scans the same QR code with their phone camera and opens the link in their browser. On a signed-out phone, check that the invitation opens the student workspace automatically. A phone that is already signed in may go straight to the workspace.
3. **Check the session.** Have two students join on separate phones and send one test question each. Select **Back to Settings** on the teacher monitor and return to the teacher tab. Keep private work out of view while visitors can see the monitor.
4. **Change groups.** Save a different code to invalidate the previous invitation. Verify a new scan works and the previous code is rejected. **Sign out all online students** alone leaves the same invitation valid.

| What you see | What to do |
| --- | --- |
| A blank code field on the phone | Scan the QR in **Settings**. The public display QR and **Copy link** carry only the URL. If the scanner drops the part after `#`, open the original scan in the phone browser or enter the saved code manually. |
| The phone rejects the invitation | Refresh Settings and rescan after the teacher has saved the new code. A screenshot of the previous invitation can contain an expired code. |
| The invitation is missing or the phone cannot connect | Sign in again as a teacher and check the gateway and tunnel below. Local Settings can work while the public hostname is unreachable. |

The invitation includes the classroom code in the URL fragment. The login page clears the fragment from the address bar after reading it. A camera app may retain the scanned link. Keep invitation screenshots and full scan URLs out of public documents, chat and Git.

### Cloudflare troubleshooting

Start on the EdgeXpert as the demo user. Substitute your public hostname below. These checks leave live work intact.

```bash
host=classroom.example.org
curl -fsS http://127.0.0.1:8001/api/info
curl -sS -o /dev/null -w 'Local settings HTTP %{http_code}\n' http://127.0.0.1:8010/settings
systemctl --user is-active bett-classroom bett-internet bett-tunnel
journalctl --user -u bett-tunnel -u bett-internet -b -n 40 --no-pager
curl -sS --max-time 15 -w '\nHTTP %{http_code}\n' "https://$host/m" | grep -Ei '<title>|error code|^HTTP '
```

| Observation | Next step |
| --- | --- |
| Local classroom fails on 8001 | Check `journalctl --user -u bett-classroom -b -n 30`. Start the managed worker if stopped. Restarting a running worker clears class work. |
| Local Settings fails on 8010 | Check that Internet mode is installed. Run `systemctl --user start bett-internet` if stopped. Check the journal for configuration or file permission errors. |
| HTTP 530 with Cloudflare error 1033 | Cloudflare cannot find a healthy connector for the hostname. Check for recent `Registered tunnel connection` entries. If the tunnel is healthy, verify DNS points to the intended tunnel in the dashboard. See [Cloudflare error 1033](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-1xxx-errors/error-1033/). |
| HTTP 502 | Verify the published route uses **HTTP** `127.0.0.1:8010` and preserves the public Host header. Check both local endpoints above. Keep ports 8001 and 11434 private. |
| Student gets 403 on Settings | Expected. Open a separate teacher browser profile and use the teacher password. If the teacher also gets 403, verify HTTPS, the exact configured hostname and the browser origin. |
| Sign-in repeats or returns 429 | Allow cookies, use a separate profile for each role and wait a minute after repeated attempts. A shared network can put several visitors under the same login limit. |

#### If port 7844 times out

1. Check the latest connector log for `QUIC connection failed`, `dial tcp ...:7844: i/o timeout` or a failed HTTP/2 precheck. DNS resolution and successful API calls on 443 can coexist with a blocked tunnel. A registered HTTP/2 connection is usable even if QUIC fails.
2. Ask the network administrator to allow **outbound UDP 7844** for QUIC and **outbound TCP 7844** for HTTP/2 to `region1.v2.argotunnel.com` and `region2.v2.argotunnel.com`. See [Cloudflare firewall requirements](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/) for address ranges and SNI rules. No inbound tunnel port is required.
3. If permitted, test with a phone hotspot using mobile data. Run `ip -4 route show default` and `ip -6 route show default`. Confirm the hotspot is the preferred route. Ethernet may still take priority. Only disconnect it if you have local control and can interrupt wired LAN clients. Switching Wi-Fi on the same router may leave the same restriction in place.
4. Give the connector time to reconnect. If needed, restart only the connector and inspect the latest entries. This briefly interrupts public traffic but keeps the classroom and gateway sessions running.

```bash
systemctl --user restart bett-tunnel
journalctl --user -u bett-tunnel --since '2 minutes ago' --no-pager
```

5. Look for a **new** `Registered tunnel connection` after the network change. From a second network, open `/m`, sign in, ask a short question and wait for the complete streamed reply. Check `/teacher` and `/settings` in a separate teacher profile. An HTTP 200 login page alone does not test inference. Restore the exhibition LAN and repeat these checks before the event.

### Stop, update or rotate credentials

- To disable online access now and at boot, run `systemctl --user disable --now bett-tunnel bett-internet`. Local and intranet modes stay active. Remove the published route in Cloudflare if retiring the hostname.
- To resume with unchanged credentials, run `systemctl --user enable --now bett-internet bett-tunnel`. To update the connector, run `UPDATE_CLOUDFLARED=1 ./classroom/deploy/install-internet.sh classroom.example.org` during a maintenance window.
- For routine changes use [Teacher settings](#teacher-settings). If you have lost access and need to regenerate a credential, disable both online services, move the corresponding `teacher` or `student` file to a protected backup outside the checkout and rerun the installer. For a compromised connector token rotate it in Cloudflare first, remove the old token file from use and rerun the installer. Do not publish the contents of the credentials directory.
- Reboot only after finishing the session. Test all enabled modes before desktop login. If the WAN fails, switch to the local or LAN URLs. In-memory work clears when the classroom worker restarts.

## Optional GB10 fast tutor for 50 simultaneous questions

### Requirements and activation

This option changes the managed `bett-classroom.service` through a systemd user override. A manual launch uses the original settings in `classroom/.env`. Complete section 3 first and run the commands as the same demo user. Confirm that the classroom is idle and save anything needed before restarting.

Tested on GB10-B with Ollama 0.40.18, its bundled llama-server and CUDA 13 libraries under `/usr/local/lib/ollama`, and the system Ollama copy of `qwen2.5vl:7b`. Keep the standard local installation for image marking. The original text-only tuning uses about 27 GiB of GPU-addressable memory, 50 slots of 8,192 tokens each and an authenticated loopback endpoint on port 18181. A long conversation may exceed the slot limit. Run between sessions because restarting the classroom clears in-memory work.

```bash
systemctl --user is-enabled bett-classroom
test -x /usr/local/lib/ollama/llama-server && echo "Server found"
test -r /usr/local/lib/ollama/cuda_v13/libggml-cuda.so && echo "CUDA library found"
ollama show qwen2.5vl:7b
```

Proceed when the service is enabled, both checks print confirmation and the model is available. The installer reads the system model manifest under `/usr/share/ollama/.ollama/models`. Keep port 18181 on loopback only.

### GB10 hybrid profile

For the 30 December exhibition setup, run this block **before** the activation command below. Skip it on a fresh host for the original 50-slot configuration. Check existing overrides before replacing them. Save current work first. Restarting clears live submissions and feedback. Migration of the earlier teacher records on GB10-B was a separate operation. The installer does not export them.

```bash
ollama pull gemma4:26b && ollama show gemma4:26b
```

After confirming the model is available locally, configure the two user services.

```bash
units="$HOME/.config/systemd/user"
mkdir -p "$units/bett-fast-tutor.service.d" "$units/bett-classroom.service.d"
cat > "$units/bett-fast-tutor.service.d/95-hybrid.conf" <<'EOF'
[Service]
Environment=BETT_TUTOR_SLOTS=40
Environment=BETT_TUTOR_BATCH=2048
Environment=BETT_TUTOR_UBATCH=512
EOF
cat > "$units/bett-classroom.service.d/95-hybrid.conf" <<'EOF'
[Service]
Environment=GRADER_MODEL=gemma4:26b
Environment=GRADER_BASE_URL=http://127.0.0.1:11434/v1
Environment=MAX_GRADER_JOBS=1
EOF
```

The classroom accepts 50 concurrent text requests. llama.cpp schedules them across 40 slots of 8,192 tokens each with continuous batching and Flash Attention. Ollama marks one photo at a time with reasoning disabled. Activate either profile from the repository root.

```bash
bash classroom/deploy/install-fast-tutor.sh --activate
systemctl --user is-active bett-fast-tutor bett-classroom
journalctl --user -u bett-fast-tutor -n 8
```

### GB10 boot checks

Run as the exhibition desktop user after installing the hybrid profile, intranet and hotspot units. The script uses the existing systemd services. It leaves Cloudflare and the public gateway unchanged.

- `./boot-bett.sh --check` checks startup settings, running units and local HTTP endpoints without making changes.
- `./boot-bett.sh --enable` enables user lingering and the four user services for future boots. The system Ollama service must already be enabled. This does not restart a class.
- `./boot-bett.sh --start` starts missing user services when Ollama is running. It leaves active units running. Repeat the check after warm-up if needed.

Verify a cold boot separately with the internet disconnected and a second device connected to the hotspot before desktop login. Confirm a live question and photo submission. For the tested GB10-B Python environment, use `classroom/requirements-gb10.lock` as a pip constraints file with the required packages. Fresh installation from this snapshot is pending verification.

### Stand opening and recovery

Print the [MSI UK handbook](docs/MSI-UK-Handbook.pdf) and keep a copy beside the monitor. Run terminal commands from the repository root as the exhibition user.

1. Before an offline cold start, save authorised work, shut down normally and disconnect upstream links. Keep the Wi-Fi hotspot configured. For a recorded test, arm the check **before shutdown** as described below.
2. Power on and allow 60 seconds. For pre-login acceptance, use a second device before signing in. Disable mobile data temporarily, join BETT-GB10-B and open http://10.42.0.1. Check a streamed reply, **Listen** on the speaker and photo marking with anonymous work. Restore mobile data afterwards.
3. Sign in. Run `./boot-bett.sh --check`. Open [Teacher](http://127.0.0.1:8001/teacher) privately. Confirm two phones can join and only the selected recipient gets approved feedback. Switch to **Class display** before showing the monitor.
4. If both phones lose access, allow 15 seconds and retry in the same tab. Check the hotspot and run the checks again. With Ollama active, use `./boot-bett.sh --start` for missing services. Recheck after warm-up. If unresolved, use the printed examples. Obtain approval and preserve live work before any classroom restart.

**GB10-B evidence, 30 December 2026.** The first attempt detected a wired default route and stopped. On the second boot, 40 slots were ready at 21.29 s, both pages at 22.5 s, WAV synthesis at 23.0 s and a streamed answer at 23.5 s. Login occurred at 34.2 s. A synthetic image was processed at 35.7 s. The wired default route appeared at 115.74 s. The checks establish local operation without a detected default route at sampling times. Physical power removal, phone use and audible output require an observer.

In a separate test with Ethernet connected, the main `bett-hotspot` process received SIGTERM. The student page became unavailable and systemd restored it in 10.74 s. The classroom PID stayed unchanged and 14 archived records matched. This tested the gateway only. [Detailed test log](DEVELOPMENT_STATUS.md).

### One-off offline cold boot verification

On the configured GB10-B hotspot host with Pillow installed, run `./arm-offline-check.sh` as the exhibition user before shutting down. Save any live work first. Disconnect upstream links, retain the hotspot and power on. Before signing in, join BETT-GB10-B on a phone with mobile data off and test http://10.42.0.1, a question, Listen and a photo. After login read `cat ~/.local/state/bett-classroom/boot-$(cat /proc/sys/kernel/random/boot_id).log`. Re-arm before each new attempt. A default route at a sampling point stops the check. Local probes cannot prove physical power loss, continuous network isolation, speaker output or phone connectivity. The synthetic check creates a test session without submitting class work. Disable the unit with `systemctl --user disable bett-offline-check.service` if no longer needed.

### Fast tutor checks

Wait for **40 tutor slots ready** on the hybrid profile or **50 tutor slots ready** on the original profile. The user service primes the shared teaching instructions before the classroom starts. The key stays under the user's private configuration directory. Do not copy it into the repository. Check GPU use with `nvidia-smi`. Recheck the bundled executable and model paths after Ollama upgrades. The model must stay installed.

Confirm that `systemctl --user is-enabled bett-fast-tutor` reports `enabled` and `curl -fsS http://127.0.0.1:8001/api/info` shows `max_tutor` of 50. Ask a new question in [Student](http://127.0.0.1:8001/m) and check that the answer streams. Test photo marking separately. A green health check alone does not verify either task.

If the tutor fails to start, inspect `journalctl --user -b -u bett-fast-tutor -u bett-classroom -n 60`. Check the model manifest, CUDA library, free memory and port 18181. Check that the demo user can read the private key without printing it. After correcting the fault, run `systemctl --user restart bett-fast-tutor` and wait for the readiness message. Confirm the before-login test in section 4 on each new host.

For hybrid operation also check `grader_model` is `gemma4:26b` and `max_grader` is 1 in the local API response. [Repeat the 50-pupil mixed test](BENCHMARK.md#hybrid-50). GB10-B recorded P95 of 1.99 s for first text, 9.67 s for full replies and 7.53 s for photos.

### Earlier text-only benchmark acceptance

On GB10-B on 28 December 2026, the same model and 600-token output limit were used with 50 simultaneous requests. The target is 50 successful replies per round and a 95th percentile time to first non-blank text of at most five seconds. The 48th fastest request determines this percentile. [Run both workloads](BENCHMARK.md#gb10-b-首字延遲驗收) and compare the [recorded CSV files](docs/benchmarks/gb10-b-20261228/).

| Workload | Successful | First text P95 | Slowest first text | Whole batch |
| --- | ---: | ---: | ---: | ---: |
| Ollama, fixed questions | 50/50 | 31.815 s | 33.256 s | 34.813 s |
| llama.cpp, fixed questions | 50/50 | 1.720 s | 1.725 s | 10.077 s |
| llama.cpp, mixed levels, round 1 | 50/50 | 1.820 s | 1.822 s | 7.260 s |
| llama.cpp, mixed levels, round 2 | 50/50 | 1.495 s | 1.496 s | 5.273 s |
| llama.cpp, mixed levels, round 3 | 50/50 | 1.253 s | 1.254 s | 5.847 s |

These are local HTTP measurements after warm-up. An earlier run without priming all slots recorded a P95 of 13.40 s. Check readiness before admitting visitors. Measure phone and network delays separately. The teacher page's **Run once** uses background workers and does not measure simultaneous HTTP arrival.

### Return to Ollama

To return to the original Ollama configuration between sessions, disable the hybrid and fast tutor overrides, reload and restart the classroom, then stop the additional runtime.

```bash
for f in "$HOME"/.config/systemd/user/bett-{fast-tutor,classroom}.service.d/95-hybrid.conf; do
  if [ -f "$f" ]; then mv "$f" "$f.disabled"; fi
done
mv ~/.config/systemd/user/bett-classroom.service.d/fast-tutor.conf ~/.config/systemd/user/bett-classroom.service.d/fast-tutor.conf.disabled
systemctl --user daemon-reload
systemctl --user restart bett-classroom
systemctl --user disable --now bett-fast-tutor
```
