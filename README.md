# BETT 2027 · MSI EdgeXpert AI Classroom

Visitors can ask an AI tutor for a hint, photograph handwritten maths and listen to feedback in British English. Teachers review work privately and choose which students receive their approved feedback. The standard EdgeXpert installation uses Ollama. The optional GB10 configuration runs the text tutor on llama.cpp with CUDA and keeps Ollama for handwritten maths. The exhibition profile pairs `qwen2.5vl:7b` for text with `gemma4:26b` for photo marking. Download the models and voices before disconnecting from the internet.

[Install the GB10 fast tutor](INSTALL.md#optional-gb10-fast-tutor-for-50-simultaneous-questions) · [Run a 30- or 50-student benchmark](BENCHMARK.md)

[Presentation brief](BETT_2027_BRIEF.md) · [GB10 measurements](evidence/gb10-classroom.csv)

## Opening the stand

[MSI UK illustrated handbook · 7 pages · print A4](docs/MSI-UK-Handbook.pdf) · [Editable HTML](docs/MSI-UK-Handbook.html) (keep [uk-screens](docs/uk-screens/) alongside it) · [Opening and recovery procedure](INSTALL.md#stand-opening-and-recovery)

Allow **60 seconds** after power-on. Check a phone can join the stand Wi-Fi, receive an answer and play it aloud before inviting visitors. Use **Class display** for the audience. Keep teacher review private.

On 30 December 2026, GB10-B served both pages by 22.5 s and completed a tutor reply by 23.5 s, before desktop login. Synthetic photo marking finished at 35.7 s, after login. No default route was detected during the checks. In a separate gateway interruption test, the student page returned after **10.74 s**. The classroom stayed running and all 14 archived submissions matched. These timings are observations from one host.

## Latest privacy update · 30 December 2026

The updated tutor completed 882 text requests alongside 20 simulated photos with 50 pupils. P95 was **2.01 s to first text, 10.86 s to completion and 8.01 s per photo**. These [model timings](docs/benchmarks/gb10-b-p0-20261230/) exclude the classroom gateway and network. Run [boot checks](INSTALL.md#gb10-boot-checks) before opening the booth.

## Earlier tuning run with simultaneous photo marking

On 30 December 2026, GB10-B served **881 text requests and 20 photos without a failed request**. With 50 simulated pupils sharing 40 pre-warmed llama.cpp slots, P95 was **1.99 s to first text, 9.67 s to a complete reply and 7.53 s per photo**. One reply exceeded 15 s. The test used local model endpoints and synthetic worksheets. Phone, Wi-Fi, safeguarding and answer quality need separate checks.

[Install the exhibition profile](INSTALL.md#gb10-hybrid-profile) · [Compare all three settings](BENCHMARK.md#hybrid-50)

## Earlier text-only test on 28 December 2026

On MSI EdgeXpert GB10-B, **all 50 simulated students received their first text within 1.73 seconds** with the pre-warmed llama.cpp tutor. The same 50 questions were submitted together on each runtime. The target was a 95th percentile time to first token (TTFT) of at most five seconds.

| Runtime | First text within 5 s | Mean TTFT | 95th percentile TTFT | All replies complete |
| --- | ---: | ---: | ---: | ---: |
| Ollama | 8/50 | 17.53 s | 31.81 s | 34.81 s |
| llama.cpp with 50 pre-warmed slots | 50/50 | 1.71 s | 1.72 s | 10.08 s |

Three further rounds used 150 different maths questions across three school levels. All succeeded, with a slowest first token of 1.82 s. These local HTTP tests include queuing and exclude startup, Wi-Fi and phone rendering. Long conversations still need testing. [Inspect the timings](docs/benchmarks/gb10-b-20261228/) or [repeat the test](BENCHMARK.md#gb10-b-首字延遲驗收).

## Choose where to connect

All three modes use the same EdgeXpert worker, model and in-memory classroom. Local and LAN use continue without internet. Use anonymous demonstration work only.

| Mode | Student and display | Teacher |
| --- | --- | --- |
| [Local](INSTALL.md#2-install-locally) | `http://127.0.0.1:8001/m` and `/wall` | On the host |
| [Intranet](INSTALL.md#3-optional-intranet-and-automatic-startup) | LAN address on port 8001 | On the host |
| [Internet via Cloudflare Tunnel](INSTALL.md#internet-mode) | HTTPS hostname with a classroom code | HTTPS `/teacher` with a separate password |

### Internet mode architecture

![A teacher PC, student phone and tablet connect over HTTPS through Cloudflare Tunnel to the MSI EdgeXpert, which hosts the frontend, backend and local AI model.](docs/images/classroom-architecture.png)

Internet mode is opt-in. Cloudflare processes traffic, including uploaded images. Never point a public route directly at the classroom (8001), Ollama (11434) or llama.cpp (18181).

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

On the configured GB10-B, join **BETT-GB10-B** and open [the student page](http://10.42.0.1:8001/m) or type `http://10.42.0.1`. The dedicated Wi-Fi address stays fixed when the wired venue address changes. See [moving between venues](INSTALL.md#moving-the-protected-booth-between-venues).

These links work on the host. For other devices, follow the [local network instructions](classroom/README.md#local-network). For rehearsal, data clearing and voice credits, see the [operator notes](classroom/DEMO.md).

## Teacher settings

With Internet mode installed, open **Settings** in the teacher workspace. Use `/settings` on your HTTPS hostname or [open Settings on the EdgeXpert](http://127.0.0.1:8010/settings). The local page works during a tunnel outage if the gateway is running. Changing saved credentials locally requires the current teacher password.

For a remote demonstration, choose **Create student PIN** for a shared six-digit PIN valid for one hour. On the EdgeXpert only, **Create teacher PIN** issues a private six-digit PIN for one sign-in within five minutes. Creating a replacement or selecting **Cancel PIN** stops new sign-ins with the old PIN. Existing sessions stay connected. Use **Saved credentials and online sessions** for permanent changes and the invitation QR.

### One teacher monitor, many phones

Open the [combined teacher workspace](http://127.0.0.1:8001/teacher) on the EdgeXpert. The local page combines the joining codes, live counters, individual activity and feedback controls. Select **Class display** to hide private work and stop any spoken draft. Turn the screen away from visitors before choosing **Back to teacher**. The standalone [display](http://127.0.0.1:8001/wall) remains available. Switch between **Teacher**, **Class display**, **Student**, **Camera** and **Settings** within the workspace. The local teacher needs no password. Visitors on the booth Wi-Fi can open [the student entrance](http://10.42.0.1) without a classroom code. Opening **Student** creates a browser session that can affect the connected count.

For a synchronisation demo, join from two phones. Match the anonymous labels on the phones and teacher page. On both phones choose **Check my work → Type your work for teacher review → Submit to teacher**. Select only the first submission, write a hint and choose **Approve and share**. The public counters should show two submissions, one approval and one receipt. The second inbox stays empty.

**Connected** counts recent browser sessions. **Submitted**, **Approved** and **Received** count current submissions at each milestone. Received means that the recipient browser displayed and acknowledged the latest feedback. It does not establish that a person read it. New submissions replace the previous work. Tutor questions are counted separately.

See the [operator card and three- and five-minute demonstrations](docs/BOOTH-GUIDE.md) for the two-code hotspot route, the online invitation, sample work and recovery steps.

1. In **Settings → Saved credentials and online sessions**, find **Scan to join** below **Generate code**. Choose **Show full screen** to hide the settings and enlarge the QR code.
2. Each visitor scans it with their phone camera, opens the link in a browser and joins automatically with the saved classroom code. No app or second monitor is needed.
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
