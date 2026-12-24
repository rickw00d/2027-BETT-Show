# BETT 2027 · MSI EdgeXpert AI Classroom

Visitors can ask an AI tutor for a hint, photograph handwritten maths and listen to feedback in British English. Teachers review work privately and choose which students receive their approved feedback. The demo runs on a local EdgeXpert with Ollama. Download the models and voices before disconnecting from the internet.

[Measure individual waiting times for 30 simultaneous questions](BENCHMARK.md)

[Presentation brief](BETT_2027_BRIEF.md) · [GB10 measurements](evidence/gb10-classroom.csv)

## Choose where to connect

All three modes use the same EdgeXpert worker, model and in-memory classroom. Local and LAN use continue without internet. Use anonymous demonstration work only.

| Mode | Student and display | Teacher |
| --- | --- | --- |
| [Local](INSTALL.md#2-install-locally) | `http://127.0.0.1:8001/m` and `/wall` | On the host |
| [Intranet](INSTALL.md#3-optional-intranet-and-automatic-startup) | LAN address on port 8001 | On the host |
| [Internet via Cloudflare Tunnel](INSTALL.md#internet-mode) | HTTPS hostname with a classroom code | HTTPS `/teacher` with a separate password |

### Internet mode architecture

![A teacher PC, student phone and tablet connect over HTTPS through Cloudflare Tunnel to the MSI EdgeXpert, which hosts the frontend, backend and local AI model.](docs/images/classroom-architecture.png)

Internet mode is opt-in. Cloudflare processes traffic, including uploaded images. Never point a public route directly at port 8001 or Ollama.

## Set up or run the demo

**First installation on Ubuntu** — sign in as the demo user with Git installed and internet access. For one computer, run these commands.

```bash
git clone https://github.com/rickw00d/2027-BETT-Show.git
cd 2027-BETT-Show
./install-bett.sh
```

For **intranet access and automatic startup**, follow the [installation guide](INSTALL.md#3-optional-intranet-and-automatic-startup) before running the last command. The guide covers prerequisites, firewall rules, cold boot checks, updates and recovery. Use anonymous demonstration work only. See the [manual setup](classroom/README.md) for alternative configurations.

**Already installed** — from the repository root on EdgeXpert, run these commands in a terminal. Review any preflight warnings before launching.

```bash
./launch-bett.sh --preflight
./launch-bett.sh
```

The launcher opens the teacher page and reuses a running classroom on port 8001. Use `./launch-bett.sh --serve` to run without opening a browser. Keep the terminal open when hosting from the interactive launcher. Managed systemd services run independently.

| Page on the EdgeXpert | What to try |
| --- | --- |
| [Student workspace](http://127.0.0.1:8001/m) | Choose a school level. Select **Show more questions** or type your own. |
| [Teacher workspace](http://127.0.0.1:8001/teacher) | Review selected work, edit a draft and choose **Approve and share**. |
| [Camera station](http://127.0.0.1:8001/station) | Allow camera access and check the live preview before showing a worksheet. |
| [Class display](http://127.0.0.1:8001/wall) | Show classroom activity on a separate screen. |

Each of the three school levels offers 120 sets of four English questions across maths, science, writing and biology. The browser combines topics, tasks and numbers locally. It remembers the remaining sets for each level until the cycle ends or site storage is cleared. Selecting a question sends it to the tutor. Changing the set alone does not.

[Show Wi-Fi and student-page QR codes on the EdgeXpert display](INSTALL.md#show-two-qr-codes-for-the-edgexpert-hotspot).

These links work on the host. For other devices, follow the [local network instructions](classroom/README.md#local-network). For rehearsal, data clearing and voice credits, see the [operator notes](classroom/DEMO.md).

## Teacher settings

With Internet mode installed, open **Settings** in the teacher workspace. Use `/settings` on your HTTPS hostname or [open Settings on the EdgeXpert](http://127.0.0.1:8010/settings). The local page works during a tunnel outage if the gateway is running. It asks for the current teacher password before each change.

### One teacher monitor, many phones

1. In **Settings**, find **Scan to join** below **Generate code**. Choose **Show full screen** to hide the settings and enlarge the QR code.
2. Each visitor scans it with their phone camera, opens the link in a browser and taps **Join class**. The saved classroom code is filled in automatically. No app or second monitor is needed.
3. Select **Back to Settings** when everyone has joined. For a new group, choose **Generate code** and **Save classroom code**, then confirm. This replaces the invitation and signs out online students, displays and camera stations.

**Keep the invitation private.** Anyone with a photo can reuse the saved code until you change it. For a public display, use the QR code on `/wall` or **Copy link**. Both require visitors to enter the code themselves in Internet mode. See the [phone rehearsal and troubleshooting steps](INSTALL.md#phone-sign-in-with-one-monitor).

### Manage access

- **Keep the same code.** Choose **Sign out all online students**. They can rejoin with the existing code.
- **Change password.** Enter the current teacher password and confirm a new one of 32–120 characters. See [who stays signed in](INSTALL.md#teacher-settings).

## Cloudflare troubleshooting

If visitors see **Error 1033** while the local classroom works, check the connector log before reinstalling. A running service can still be disconnected.

```bash
journalctl --user -u bett-tunnel -b -n 30 --no-pager
```

If both QUIC and HTTP/2 time out, check outbound port 7844 and the active network route. Our demonstration recovered on a mobile hotspot. Follow the [Cloudflare troubleshooting checklist](INSTALL.md#cloudflare-troubleshooting) to distinguish a network failure from a gateway or sign-in problem. Local and LAN modes remain available on their configured networks.

## Project notes

[開發交接](HANDOVER.md) · [開發規範](AGENTS.md) · [專案背景](PROJECT_CONTEXT.md) · [實測紀錄](DEVELOPMENT_STATUS.md) · [展前排程](ROADMAP.md)
