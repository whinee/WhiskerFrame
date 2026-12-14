# WhiskerFrame — Empirical System Context

Single-source technical audit of the repository at `main` (HEAD `a1fbfb7`, last commit 2026-11-02). Every claim below was verified against the file cited; items that exist only in docs/plans are marked **[PLANNED / NOT IN REPO]**. The authoritative design spec remains `docs/specifications/architecture.md`; this file is the *as-built* map.

**System in one paragraph:** A Raspberry Pi Zero 2W runs a hardened, headless Raspberry Pi OS (Debian trixie) host. Its only display is a CYD (ESP32-2432S028: ESP32-WROOM-32 + ILI9341 240×320 + CH340 USB-serial) coprocessor reached over USB-serial at 115200 baud. A Python daemon (`pi/terminal`) renders a real `bash -l` login shell — gated by a splash screen and PAM login — onto the CYD as a 53-column VT100 grid, typed on an M5Stack CardKB I2C keyboard. A Waveshare UPS Module 3S (INA219) reports 3S-pack telemetry over I2C-1. An Ansible layer from the dev workstation configures storage (btrfs SSD), memory safety, Wi-Fi persistence/self-heal, guest-demo containment, and native services.

---

## 1. Repository Inventory & Directory Map

```
9008 Cyberdeck/
├── WHISKERFRAME_SYSTEM_CONTEXT.md   ← this file
├── README.md                        Project overview + quickstart pointers
├── LICENSE                          AGPL-3.0 (applies to commits after 82ebe23; earlier = MIT)
├── pyproject.toml                   Root package `whiskerframe` (MIT-declared; see §5 drift note)
├── justfile                         Dev-host task runner (sync/apply/deploy/flash/verify/…)
├── .whiskerframe.yaml               LIVE host config (gitignored; recovered copy present in worktree)
├── .whiskerframe.example.yaml       Template config (ups/cardkb/cyd/components only)
├── ai-prompt.md                     Stray prompt scratch file at root
├── whiskerframe_2026-11-11_23-41-21.md  ~61k-line Repomix dump of all *.md (repo-hygiene debt)
│
├── whiskerframe/                    Host-side Python lib (pure command path; pydantic v2 models)
│   ├── __init__.py                  Public API surface
│   ├── protocol.py                  Wire codec: crc8, frame/serialize/decode, all opcodes
│   ├── transport.py                 Optional pyserial SerialTransport (lazy import, `serial` extra)
│   ├── models.py                    DrawText/DrawRect pydantic models (uint16-bounded)
│   ├── terminal.py                  TerminalGeometry (320×240 → cols×rows), DrawCells/Scroll/DrawImage/DisplaySleep models
│   ├── builder.py                   CommandBuilder: anchor→pixel resolution, multiline stacking (imagesmacker parity)
│   ├── coordinates.py               Rectangle models XYXY/XYWH/FourXY + anchor_coordinates
│   ├── anchors.py                   `[lmr][tmb]` anchor grammar, default "mm"
│   ├── metrics.py                   FONT_METRICS static table (sizes 1,3,4,5 → cell px)
│   ├── preview.py                   Optional Pillow host-side renderer (`preview` extra; lazy import)
│   ├── alerts.py                    Battery/thermal/memory alert evaluator + sensory-profile dispatch
│   └── status_bar.py                Re-export shim → pi/terminal/status_bar.py (sys.path hack)
│
├── pi/                              Raspberry Pi Zero 2W runtime (deploys to /opt/cyd-display-link/pi)
│   ├── README.md                    Pi-side setup notes
│   ├── bootstrap.sh                 Installs uv → `uv sync` (PEP-668-safe; never touches system pip)
│   ├── pyproject.toml               `cyd-pi-host`: whiskerframe[serial] + pyyaml + python-dotenv + simplepam; requires-python >=3.12
│   ├── terminal/                    CYD terminal daemon package
│   │   ├── daemon.py                Entrypoint `python -m terminal.daemon`; wires config + CardKB
│   │   ├── bridge.py                1337-line orchestrator: serial owner, PTY pump, login→shell FSM, ctrl-latch, mirror socket
│   │   ├── vt.py                    Pure VT100-subset emulator (ESC/CSI/OSC state machine → Grid)
│   │   ├── grid.py                  Character grid: cells, cursor, scroll, diff→CellRun coalescing
│   │   ├── workspaces.py            Multi-PTY i3-style workspaces (default 4, max 10) + UNIX-socket IPC
│   │   ├── login.py                 Pure login state machine + lazy simplepam auth adapter
│   │   ├── login_view.py            Login screen painter onto Grid (masked password only)
│   │   ├── splash.py                Streams pre-converted .rgb565 blob as DRAW_IMAGE chunks (no Pillow on Pi)
│   │   ├── status_bar.py            Anti-flicker status row: workspace/wifi/battery/host-link/time/ctrl-latch modules
│   │   ├── theme.py                 piiiiink palette loader + total SGR→RGB565 mapper (never raises)
│   │   ├── debug.py                 [TP] tracepoints gated on WHISKERFRAME_DEBUG (stdlib-only)
│   │   ├── terminal.service         systemd unit: runs as root (needed for `su`), Restart=always
│   │   ├── cyberdeck-goodbye-{shutdown,reboot}.service  oneshot splash hooks (≤8 s window)
│   │   └── install.sh               Idempotent unit installer (run on Pi as root)
│   ├── cardkb/
│   │   ├── reader.py                CardKB I2C driver: robust_keys() self-heal, KeyFilter (whitelist+30 ms debounce), SK6812 LED opcodes
│   │   └── __init__.py
│   ├── battery_monitor/             UPS Module 3S daemon (INA219 over I2C-1)
│   │   ├── daemon.py                Poll loop (10 s), backoff, CRITICAL log + optional auto-shutdown
│   │   ├── ina219.py                Stdlib i2c-dev INA219 driver (cal=4096, 32 V/2 A, 0.1 Ω shunt)
│   │   ├── battery.py               PackConfig (9.0–12.6 V → %), Reading/status model
│   │   ├── power_supply.py          Writes POWER_SUPPLY_* uevent + JSON to /run/battery_monitor/
│   │   ├── debug.py                 [TP] tracepoint mirror
│   │   ├── battery-monitor.service  Hardened unit (DeviceAllow=/dev/i2c-1 only, ProtectSystem=strict)
│   │   ├── battery-monitor.tmpfiles.conf  Recreates /run/battery_monitor on boot
│   │   └── install.sh               Installer
│   ├── storage/
│   │   ├── install_mount.py         Renders storage.mount.example + yaml → /etc/systemd/system/*.mount (--dry-run default)
│   │   ├── storage.mount.example    @STORAGE_*@ placeholder mount template
│   │   └── README.md
│   ├── komodo/
│   │   └── healthcheck.py           Komodo stack health probe (role itself shelved — see §4)
│   └── bin/                         On-device CLIs (all target ≤53 columns)
│       ├── wf                      Unified CLI: help/man/wifi/demo/terminal/workspace subcommands
│       ├── wifi                    NetworkManager helper (BCM43436 = 2.4 GHz only)
│       ├── keys                    CardKB cheatsheet + sticky-Ctrl reference
│       ├── profile                 Sensory presets CLASSROOM/OFFICE/COMMUTE + overload mute → /run/whiskerframe/sensory_profile.json
│       ├── power-profile           ACTIVE/POWERSAVE/AIRPLANE profiles → /run/whiskerframe/power_state.json
│       ├── workspace               WorkspaceClient CLI over /run/whiskerframe/workspaces.sock (SO_PEERCRED auth)
│       ├── wiki                    Offline wiki: kiwix-serve :8088 or man/bash-doc/python3-doc fallback
│       ├── demo                    Guest sandbox banner + `demo art` artwork streamer (DRAW_IMAGE)
│       └── goodbye_hook            Shutdown/reboot doodle blit, ≤8 s, silent-fail
│
├── firmware/cyd_display_link/       ESP32 PlatformIO firmware (the CYD coprocessor)
│   ├── platformio.ini               env=esp32dev, Arduino + TFT_eSPI 2.5.43
│   ├── main.cpp                     Serial frame decoder, opcode dispatch, host watchdog, sleep
│   ├── frame.h                      Frame struct + CRC8 (mirror of whiskerframe/protocol.py)
│   ├── render.h                     ILI9341 drawing ops: text/rect/cells/scroll/image, RGB565 blits
│   └── README.md
│
├── ansible/                         Dev-host→Pi provisioning (uvx ansible-core)
│   ├── ansible.cfg                  inventory.ini, vault pw ~/.config/whiskerframe/vault-pass
│   ├── inventory.ini                [cyberdeck] pi_zero; host/user/key via env lookups (.env)
│   ├── site.yml                     8 roles; komodo role NOT wired in (shelved, DEC-W10)
│   ├── requirements.yml             community.docker/general, ansible.posix
│   ├── group_vars/cyberdeck.yml     deploy_root=/opt/cyd-display-link; ssd_* derived from .whiskerframe.yaml
│   ├── roles/
│   │   ├── journald_ssd/            Persistent journal→SSD + log2ram 128M (asserts SSD mounted)
│   │   ├── wifi_persistence/        rfkill default_state=1, regdom PH (cmdline+iw), NM powersave off, autoconnect
│   │   ├── self_heal_watchdog/      fake-hwclock; net-heal timer 30 s (3-tier); systemd RuntimeWatchdogSec=60s
│   │   ├── memory_safety/           btrfs @swap swapfile 512M prio10 + zram prio100 + swappiness + earlyoom
│   │   ├── native_services/         git-over-SSH, Syncthing (127.0.0.1:8384), NetBird, File Browser — all MemoryMax'd
│   │   ├── netbird/                 NetBird client install/enroll (150M cap)
│   │   ├── guest_demo/              guest user, 8M tmpfs home, nftables egress drop, cgroup caps, 5 s reaper
│   │   ├── network_automation/      iwd+hostapd/dnsmasq arbiter — STAGED ONLY (apply=false default)
│   │   └── komodo/                  Komodo 1.19.4 + FerretDB 2.5.0 + docdb compose (ORPHANED — not in site.yml)
│   └── README.md
│
├── scripts/                         Dev-host tooling
│   ├── config.py                    .env + .whiskerframe.yaml loader (single source of truth)
│   ├── device_discovery.py          USB/serial enumeration vs baseline (finds CYD port)
│   ├── convert_splash.py            Pillow PNG→RGB565 blob on DEV HOST only (Pi never runs Pillow)
│   ├── generate_goodbye.py          Composites goodbye doodles → .rgb565 + preview PNGs
│   ├── flash_cyd_display_link.py    Gated CYD flasher (--dry-run/--app-only/--restore/--confirm)
│   ├── flash_gate.py                Requires valid 4 MiB backup @0x400000 before any write
│   ├── pi_env_check.py              Verifies components list on the Pi
│   ├── desktop_mirror.py            SSH/serial→preview mirror + keystroke forwarder (mock mode explicit)
│   ├── benchmark_transport.py       Baud/framing/diff-cost benchmarks (115200–921600)
│   ├── visual_verify.py             Render commands → PNG + text grid dumps
│   ├── wizard.py                    PEP-723 script (typer/rich/questionary) setup wizard
│   ├── verify_cicd_pipeline.py      CI/release gate audit
│   ├── verify_requirements_traceability.py  83-REQ reconciliation auditor
│   ├── verify_security_audit.py     Guest-containment + nftables + hardening checks (16 checks)
│   ├── run_all_acceptance_tests.py  12-ATP orchestrator
│   ├── backup-sync.sh               Network-gated (non-LTE) zstd SD-image rsync to dev host
│   ├── agent_deploy_hook.py         Claude Code PostToolUse/Stop deploy hook (queue→just apply/flash)
│   ├── apply-tsk05-safely.sh        TSK-05 applier with mandatory 90 s systemd-run rescue rollback
│   ├── acrylic-battle-royale.py     Acrylic sheet price/stiffness comparator (procurement helper)
│   ├── make_placeholder_icon.py     Deterministic 32×32 blurple PNG generator
│   ├── debug.py                     [TP] tracepoint helper (host mirror of pi copies)
│   ├── reliability/                 net_heal_drill.sh + serial-resilience/login-loop/stress/PTY-soak tests
│   └── ai/tmp/                      Agent scratch dir
│
├── test/                            ~16 hypothesis property tests + ~30 unit tests (pytest)
├── examples/                        01_coordinates.py, 02_text.py, 03_multiline_text.py
├── assets/
│   ├── themes/                      piiiiink-a11y.json, amber-crt.json, ice-cyan.json, mono-high-contrast.json
│   └── images/                      goodbye-{shutdown,reboot}.{rgb565,png previews}, lyra/lyra-icon-32.png
│
├── 3D Models/                       Mechanical CAD (see §5 licensing)
│   ├── CardKB Case/CKB_119/         Frame+keytop revs 0–4: FCStd/STL/STEP + reproduce_ckb119.py + SHA256SUMS
│   ├── CardKB Case/CKB_119t/        Keytop-only revs 1–6 (FCStd + rev6 STEP/STL)
│   ├── CardKB Case/Model/           Caliper guide PNG + UNTRACKED GrabCAD ATMega8A.step reference
│   └── THQWGD001C/                   1U wheel-encoder STEP set (base/board/cover/full/shaft/spacer/wheel×2)
│
├── docs/
│   ├── specifications/              architecture.md (authoritative), product-requirements.md (83 REQ-*),
│   │                                tasks.md, requirement-reconciliation-matrix.md, terminal.md,
│   │                                storage-mount.md, display-color.md, orchestration.md, sops.md,
│   │                                contracts/wire-protocol.md
│   ├── manual/domains/              12-domain operator/developer manual (01-capabilities … 12-modularity)
│   ├── dev/                         ai-decisions.md (DEC-W5…W40), manual-hardware-steps.md, tasks.md,
│   │                                acceptance-test-report.md, spec-interview/, ai/, outputs/, specimens/
│   ├── Pinouts.md / Schematics.md / Bill of Materials.md / Components.md
│   ├── LICENSE.md / NOTICE.md       Multi-license explanation + third-party attributions
│   ├── api/unreleased/              api-docs changelog fragments
│   └── (README.md etc.)
├── dev/                             values/constants/{build,cli,feature_flags}.yaml scaffolding
├── firmware/dist/                   COMMITTED build output: bootloader.bin, partitions.bin, firmware.bin, checksums.sha256 (`.gitignore` un-ignores it)
└── .kiro/specs/cyd-display-link/    Kiro spec artifacts (requirements.md etc.)
```

---

## 2. Hardware Topology & Bus Map

### 2.1 Compute targets

| Node | Role | Status |
|---|---|---|
| **Raspberry Pi Zero 2W** (BCM2710A1, quad Cortex-A53, 512 MB ≈416 MB usable, Wi-Fi BCM43436 2.4 GHz-only, BT) | Sole host: terminal bridge, daemons, storage, services | **Implemented / deployed** at `root@10.0.0.212` (`.env`, gitignored) |
| **ESP32-2432S028 "CYD"** (ESP32-WROOM-32 + ILI9341 + CH340 + microSD slot) | Display coprocessor; receives draw commands, owns panel | **Implemented**; firmware in `firmware/cyd_display_link/` |
| Raspberry Pi CM5 2GB + Waveshare CM5 IO Base B | v2 compute platform | **[PLANNED / NOT IN REPO]** — BoM lists it; no CM5 software/DT config exists |
| Hall-effect trackball (ICSH044A/ICSTATION), DS1307 RTC, MAX9814 mic, GY-NEO6MV2 GPS, RPi camera | v2 sensor/input suite | **[PLANNED / NOT IN REPO]** — BoM only; no drivers in tree |
| ZTE MF833V LTE modem, RTL-SDR | USB peripherals via unpowered OTG hub | Referenced in docs/architecture; no repo code drives them directly |

### 2.2 Host GPIO / bus assignments (verified in `docs/Pinouts.md`, `docs/Schematics.md`, `docs/dev/manual-hardware-steps.md`, `.whiskerframe.yaml`, `terminal.service`)

| Bus | Pi pins | Device | Address / params | Config mechanism |
|---|---|---|---|---|
| **USB-OTG → CH340** | USB port | CYD serial | `/dev/ttyUSB0` or `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`, 115200 baud runtime (460800 esptool flash), `usb_id 1a86:7523` | `cyd.usb_id`/`port`/`baud`, `terminal.serial_port` in `.whiskerframe.yaml`; `DeviceAllow=/dev/ttyUSB0 rw` |
| **I2C-0 (VC)** | GPIO 0/1 = physical pins 27/28 | M5Stack CardKB v1.1 | `/dev/i2c-0` @ `0x5F`, 50-key matrix → ASCII byte stream (`0x00` idle) | `dtparam=i2c_vc=on` + `dtoverlay=i2c0,pins_0_1` in `/boot/firmware/config.txt`; `cardkb.*` in yaml; `DeviceAllow=/dev/i2c-0 rw` |
| **I2C-1 (ARM)** | GPIO 2/3 = physical pins 3/5 | Waveshare UPS 3S → INA219 | `/dev/i2c-1` @ `0x41`, shunt 0.1 Ω, cal=4096, 32 V/2 A | `dtparam=i2c_arm=on` + `i2c-dev` in `/etc/modules`; `ups.*` in yaml; `DeviceAllow=/dev/i2c-1 rw` |
| **I2C-1 (ARM)** | same bus | DS3231 RTC @ `0x68` | hardware RTC | `dtoverlay=i2c-rtc,ds3231` — **[PLANNED / HARDWARE GATED]**; interim = `fake-hwclock` (ansible `self_heal_watchdog`) |
| UART | GPIO 14/15 | — | Not used by current firmware path (serial is USB) | — |
| DSI/CSI | — | — | Not used | — |

> CardKB is on the **VideoCore I2C** (`i2c_vc`, pins 0/1) — distinct from the ARM I2C-1 used by the UPS. Both must be enabled in `config.txt`; see `docs/dev/manual-hardware-steps.md` §D.2/§E.

### 2.3 Display subsystem (single active path)

| Property | Value | Source |
|---|---|---|
| Panel | ILI9341 240×320, rotation 1 → **320×240 landscape** | `firmware/.../platformio.ini`, `render.h` |
| Interface | SPI @ **40 MHz**: MISO=12, MOSI=13, SCLK=14, CS=15, DC=2, BL=21, RST=-1 (unconnected) | `platformio.ini` build flags / `render.h` |
| Colors | RGB565; panel requires `invertDisplay(true)` | `render.h`/`main.cpp` |
| Rear RGB LED | GPIO 4/16/17, **active-LOW** | `render.h` |
| Sleep | opcode `0x06` → DISPOFF/SLPIN + backlight off + 80 MHz CPU; wakes on next frame | `main.cpp`, `protocol.py` |
| Host watchdog | No valid frame for **60 s** → firmware banner `! HOST LINK LOST (>60s) - RECOVERY` | `main.cpp` (`kHostWatchdogTimeoutMs=60000`) |
| Frame cap | LEN u16; practical payload ≤ ~2 KB; splash streamed as 120 × 1280-byte chunks (320×2 px each) | `protocol.py`, `pi/terminal/splash.py` |
| Character grid | Font size 1: 6×8 px cell → **53×30**; font 5: 8×12 → 40×20; font 3: 18×24 → 17×10 (resize chord cycles sizes 1→5→3) | `whiskerframe/metrics.py`, `bridge.py` `RESIZE_SIZES` |

> Secondary/direct DSI/DSI-ST7789 path: **[PLANNED / NOT IN REPO]** — architecture docs mention it as an option; only the ESP32 USB-serial path is implemented.

### 2.4 Wire protocol (host `whiskerframe/protocol.py` ⇄ firmware `frame.h`)

```text
[SOF 0xA5][LEN u16 LE][OPCODE u8][PAYLOAD][CRC8-8/SMBUS poly 0x07 over OPCODE+PAYLOAD]
```

| Opcode | Name | Payload (actual, from `protocol.py` encoders) |
|---|---|---|
| 0x01 | DRAW_TEXT | packed header (x,y,fg,bg,font,anchor byte,flags u8, line_h u8) + UTF-8 text |
| 0x02 | DRAW_RECT | x,y,w,h,color u16 LE + filled flag |
| 0x03 | DRAW_CELLS | start_col,row u8, fg,bg u16, glyph_run bytes (VT grid diff) |
| 0x04 | SCROLL | top_row,bot_row u8, count i8, fill_color u16 |
| 0x05 | DRAW_IMAGE | x,y,w,h u16 + raw RGB565 block (**endianness disputed — see §4**) |
| 0x06 | SLEEP | empty |
| 0x10 | CLEAR | reserved/accepted, handled host-side as full-panel DRAW_RECT wash |
| 0x1F | FLUSH | reserved/no-op |

CardKB→firmware LED control rides the same serial link? **No** — SK6812 NeoPixel on the CardKB is driven by CardKB MCU opcodes `0x13` (set RGB) / `0x11` issued over **I2C-0** by `cardkb/reader.py` (`set_led`/`clear_led`), not by the CYD.

### 2.5 Input subsystem

| Item | Detail | Source |
|---|---|---|
| CardKB scan | I2C-0 @0x5F, `poll_interval_seconds: 0.05`; `robust_keys()` reopens bus on OSError (EBUSY/ENODEV/EIO) with 100 ms backoff | `pi/cardkb/reader.py` |
| Key filter | Whitelist: C0 `0x01–0x1F`, printable `0x20–0x7E`, `0x7F`, Fn layer `0x80–0xAF`, arrows `0xB4–0xB7`; drops `0x00/0xFF`/garbage; 30 ms identical-byte debounce | `reader.py` KeyFilter; `docs/specifications/terminal.md` |
| Sticky Ctrl | `Fn+Tab` = `0x8C` arms latch 3.0 s; next `[a-zA-Z@[\]^_ ]` emitted as `char & 0x1F`; yellow cursor + NeoPixel `255,200,0`; auto-expire/toggle | `bridge.py` `CTRL_LATCH_*` |
| Font resize | `Fn+Del` = `0x8B` cycles font sizes (1,5,3); old `Ctrl+]` unreachable (no Ctrl key) | `bridge.py` `RESIZE_*` |
| Arrows | `0xB4–0xB7` → ANSI `\x1b[D/C` etc. | `bridge.py` `_KEY_TRANSLATIONS` |
| NeoPixel feedback | CardKB SK6812 LED yellow on Ctrl-latch; cleared on release | `bridge.py` `set_ctrl_led`, `reader.py` |
| Rotary encoder / Hall trackball / mouse switches / haptics / piezo | — | **[PLANNED / NOT IN REPO]** (`REQ-INP-06/07`, BoM, THQWGD001C CAD only) |

### 2.6 Power & UPS telemetry

| Item | Value | Source |
|---|---|---|
| Pack | 3S 18650, full 12.6 V = 100 %, empty 9.0 V = 0 % (linear, clamped) | `.whiskerframe.yaml` `ups.*`, `battery.py` |
| Sensor | INA219 @0x41 on I2C-1; `bus_voltage_V = (reg 0x02 >> 3) × 0.004`; `current_mA = signed(reg 0x04) × 0.1` | `ina219.py` |
| Poll | 10 s; transient I2C errors → bounded exponential backoff, never crash | `daemon.py` |
| Thresholds | ≤15 % WARNING, ≤5 % CRITICAL (`whiskerframe/alerts.py` adds thermal ≥80/≥75 °C, MemAvailable <50/100 MB) | `alerts.py`, yaml |
| Auto-shutdown | `auto_shutdown` flag → clean `poweroff` at critical; **daemon default/docstring = true, live `.whiskerframe.yaml` = `false`** (see §4) | `daemon.py`, `.whiskerframe.yaml` |
| Publish | userspace `power_supply` uevent mirror + JSON under `/run/battery_monitor/` (tmpfiles.d recreates dir); kernel `ina2xx` DT-overlay path documented but not used | `power_supply.py`, `battery-monitor.tmpfiles.conf` |
| Power profiles | `pi/bin/power-profile`: ACTIVE ~3.2 W @1.0 GHz ondemand · POWERSAVE ~1.8 W @600 MHz + `hdparm -y` · AIRPLANE ~0.55 W + `rfkill` all + SLEEP opcode; state `/run/whiskerframe/power_state.json` | `power-profile`, DEC-W21/W39 |

---

## 3. Software & Firmware Stack

### 3.1 OS baseline & boot configuration

- **OS**: Raspberry Pi OS, Debian **trixie** (arm64), headless, single user accounts `root`/`neko`/`guest`. Python ≥3.12 via **uv-managed** venv at `/opt/cyd-display-link/pi/.venv` (`pi/pyproject.toml` `requires-python = ">=3.12"`; system Python never touched — PEP 668).
- **`/boot/firmware/config.txt`** (applied by `docs/dev/manual-hardware-steps.md`, not committed): `dtparam=i2c_arm=on`, `dtparam=i2c_vc=on`, `dtoverlay=i2c0,pins_0_1` (CardKB on VC I2C), `dtoverlay=i2c-rtc,ds3231` **[PLANNED]**, `dtoverlay=gpio-poweroff` **[PLANNED/HARDWARE GATED]**.
- **`/boot/firmware/cmdline.txt`**: `cfg80211.ieee80211_regdom=PH` enforced by `wifi_persistence` role (`iw reg set PH` at runtime too).
- **`/etc/modules`**: `i2c-dev`. **`/etc/modprobe.d/rfkill_default.conf`**: `options rfkill default_state=1`.
- **Packages (apt, via ansible)**: `i2c-tools`, `fake-hwclock`, `btrfs-progs`, `earlyoom`, `zram-tools`/`zram`, `log2ram`, `iwd`, `hostapd`, `dnsmasq`, `nftables`, `git`, `syncthing`, `netbird`, `docker-ce` (komodo only), `kiwix-tools` (wiki; in yaml `components`), `python3-doc`/`bash-doc`/`man-db`.
- **Memory floor**: earlyoom + systemd `MemoryMax=` on every service; zram 208 MB `zstd`/`lzo-rle` priority 100; btrfs `@swap` subvol swapfile 512 MB priority 10; low swappiness; SD-card swap (`/var/swap`, `rpi-zram-writeback`) masked/purged. **Invariant: swap never on SD card** (`memory_safety` asserts btrfs mount).

### 3.2 Daemons & systemd units (startup order ≈ `multi-user.target`)

| Unit | Runs as | Purpose | Hardening |
|---|---|---|---|
| `terminal.service` | **root** (required for `su -` to any login user; `NoNewPrivileges=false` deliberate) | CYD terminal bridge: splash → PAM login → `bash -l` PTY → VT grid → serial | `Restart=always` (3 s), `DeviceAllow=/dev/ttyUSB0` + `/dev/i2c-0` only |
| `battery-monitor.service` | root | INA219 poll → `/run/battery_monitor/` | `Restart=on-failure`, strict sandbox (`ProtectSystem=strict`, `DeviceAllow=/dev/i2c-1` only, `DevicePolicy=closed`) |
| `cyberdeck-goodbye-{shutdown,reboot}.service` | root | oneshot doodle blit before poweroff/reboot; `Conflicts=terminal.service`, `TimeoutSec=10` | `WantedBy=poweroff/halt/reboot.target` |
| tmpfiles | — | `/run/battery_monitor` (0755) | `battery-monitor.tmpfiles.conf` |
| ansible-installed | various | `netbird.service` (150M), syncthing (200M, user `neko`), filebrowser, git-shell account, iwd/hostapd/dnsmasq (staged), `cyberdeck-net-heal.timer` (30 s), `fake-hwclock-save.timer`, systemd watchdog drop-in `00-watchdog.conf` (`RuntimeWatchdogSec=60s`, `RebootWatchdogSec` per template) | per-role `MemoryMax` |

**IPC surfaces**: CYD serial (exclusive owner = `terminal.service`); `/tmp/whiskerframe_mirror.sock` (UNIX, mode **0777**) streams framed frames to `desktop_mirror.py` clients; `/run/whiskerframe/workspaces.sock` (fallback `/tmp/whiskerframe_workspaces.sock`) for `wf workspace`, authenticated via `SO_PEERCRED`; state JSONs `/run/whiskerframe/{power_state,sensory_profile}.json`.

**Terminal data path**: CardKB byte → `KeyQueue` (worker thread, non-blocking) → `bridge.py` FSM (login/shell) → keystroke to PTY master → shell output → `vt.py` VT100-subset → `grid.py` `diff()` → coalesced `CellRun`s → `DRAW_CELLS` frames → serial. Whole-row `SCROLL` for scrollback; keyframe repaint every 30 s (`keyframe_interval_seconds`). Status bar occupies row 0 (`position: "top"`), diffed like any row → zero redraw when telemetry unchanged (anti-flicker design).

### 3.3 Firmware (ESP32-2432S028)

- **Toolchain**: PlatformIO, `env=esp32dev`, framework Arduino, **TFT_eSPI 2.5.43**; build via `just build-firmware` → `firmware/dist/` + `checksums.sha256`.
- **`main.cpp`**: serial RX → `frame.h` decoder (CRC8 verify, resync on SOF) → opcode dispatch to `render.h`; host watchdog (60 s) banner; `SLEEP` opcode → DISPOFF/SLPIN + backlight off + 80 MHz; RGB LED backend.
- **`render.h`**: ILI9341 primitives — `drawText` (TFT_eSPI fonts), `drawRect`, `drawCells` (glyph runs), `scroll` (region copy), `drawImage` (RGB565 `pushImage`), `sleep`/`wake`.
- **Flash procedure**: `scripts/flash_cyd_display_link.py --confirm` → `flash_gate.py` demands a valid **4 MiB factory backup at `0x400000`** first; writes with `write_flash -z` (no chip erase → preserves RF cal/NVS); `--app-only` @`0x10000`, `--restore` @`0x0`; warns if `terminal.service` holds the port (serial exclusivity). Manual steps: `docs/dev/manual-hardware-steps.md` §C.

### 3.4 Deploy & config flow

- **Single source of truth**: `.whiskerframe.yaml` (+ `.env` for host/key/venv). `scripts/config.py` loads both; ansible `group_vars/cyberdeck.yml` parses the same yaml controller-side for `ssd_mount_point`/`ssd_device_uuid`.
- **Sync**: `just sync` rsyncs repo → Pi honoring `pi/deploy-exclude.txt`; `just apply` restarts `terminal.service`; `just deploy` = `uvx --from ansible-core ansible-playbook site.yml`.
- **Ansible roles** (all assert SSD mounted before writing state to it): journald_ssd → wifi_persistence → self_heal_watchdog → memory_safety → native_services → netbird → guest_demo → network_automation (**staged, `apply=false`**). **Komodo role exists but is not in `site.yml`** (DEC-W10: DB-backed containers OOM-thrash 416 MB).
- **Destructive ops stay human-gated**: SSD reformat/mount-enable, TSK-05 network apply (90 s `systemd-run` rescue rollback via `apply-tsk05-safely.sh`), firmware flash (`--confirm`), sshd guest-deny.

---

## 4. Known Technical Debt, Failure Modes & Bottlenecks

### 4.1 Verified inconsistencies / defects

| # | Issue | Evidence |
|---|---|---|
| D1 | **License metadata drift**: `LICENSE` = AGPL-3.0 (post-`82ebe23`), but `pyproject.toml` still declares `license = "MIT"` and URLs/maintainer point to `github.com/whinee/AllTheUtils` (unrelated upstream project name) | `LICENSE`, `docs/LICENSE.md`, `pyproject.toml` |
| D2 | **`auto_shutdown` disagreement**: daemon docstring + template default `true`; live `.whiskerframe.yaml` sets `false` → critical-battery pack protection is **disabled on the live config** | `pi/battery_monitor/daemon.py`, `.whiskerframe.yaml` vs `.whiskerframe.example.yaml` |
| D3 | **Sensory-state filename drift**: code/docs use `/run/whiskerframe/sensory_profile.json`; `docs/specifications/architecture.md` says `sensory_state.json` | `whiskerframe/alerts.py:83`, `pi/bin/profile:35` |
| D4 | **DRAW_IMAGE endianness contradiction**: `docs/specifications/contracts/wire-protocol.md` + `scripts/convert_splash.py` + `scripts/generate_goodbye.py` emit **big-endian** RGB565; `pi/terminal/splash.py` docstring says **little-endian**; `render.h` comment mandates **native/little-endian** ("MUST emit little-endian"). One of these is wrong — colors would swap R↔B if mismatched | cited files |
| D5 | **Stale wire-protocol spec**: `contracts/wire-protocol.md` payload tables don't match `protocol.py` encoders (e.g., DRAW_TEXT field list, SCROLL/CLEAR/FLUSH semantics) | `protocol.py` `_encode_*` vs spec table |
| D6 | **`font_size: 2` silently ignored**: live yaml sets `terminal.font_size: 2`, but `FONT_METRICS` only has keys {1,3,4,5}; `_valid_font_size` clamps to default 1 with no warning | `.whiskerframe.yaml`, `metrics.py`, `bridge.py:390` |
| D7 | **Storage mount drift**: live yaml `storage.enabled: false`, `mount_point: "/mnt/storage"`, `device_uuid: ""`; ansible/DEC-W12 docs reference `/mnt/250GB-SSD` (label `cyberdeck-ssd`, UUID `98bb87d2-…`). Group vars derive from yaml → roles would target `/mnt/storage` while defaults fallback says `/mnt/250GB-SSD` | `.whiskerframe.yaml`, `memory_safety/defaults`, `group_vars` |
| D8 | **RTC naming**: docs/REQ-HW-01 specify **DS3231** @0x68; BoM lists **DS1307**; neither is wired — overlay + fake-hwclock interim only | `requirement-reconciliation-matrix.md`, `Bill of Materials.md` |
| D9 | **Orphaned Komodo role**: `ansible/roles/komodo/` + `pi/komodo/healthcheck.py` exist but `site.yml` never invokes the role (DEC-W10 shelve) — dead deploy surface | `ansible/site.yml` |
| D10 | **Spec duplication**: `docs/specifications/tasks.md` and `docs/dev/tasks.md` both track TSK status — drift risk | both files |
| D11 | **NOTICE.md vs git reality**: NOTICE claims `CKB_119t_.stl` is "not distributed," but `git ls-files` shows it tracked; `CKB_119b.stl` is genuinely untracked. Attribution doc needs reconciliation | `docs/NOTICE.md`, `git ls-files` |
| D12 | **Committed firmware binaries**: `firmware/dist/{bootloader,partitions,firmware}.bin` + `checksums.sha256` are tracked in git (`.gitignore` explicitly un-ignores `firmware/dist/`) — binaries in VCS can drift from source | `.gitignore:484-486`, `git ls-files firmware/dist` |

### 4.2 Architectural bottlenecks

- **Serial bandwidth ceiling**: 115200 baud ≈ 11.5 KB/s. Worst-case full-panel `DRAW_IMAGE` = 153 600 B ≈ **13.4 s** theoretical; mitigated by cell-diff coalescing, row scrolling, status-bar anti-flicker, and 30 s keyframes — but bitmap-heavy ops (splash, `demo art`) are inherently slow. `scripts/benchmark_transport.py` quantifies 115200→921600 scaling; firmware/host both fixed at 115200 in config.
- **Single-threaded bridge pump**: `bridge.py` serializes all draws through one loop; a slow frame blocks input echo (latency budget REQ-INP-02 = 50 ms is met for cell runs, not for images).
- **CardKB polling**: 50 ms I2C poll + 30 ms debounce → worst-case ~80 ms key latency floor; acceptable per spec but hard-bounded.
- **416 MB RAM**: every long-running unit carries `MemoryMax=`; Komodo/container stack proven to OOM (DEC-W10) — any new service must be native + capped.
- **Exclusive serial ownership**: `terminal.service` holds `/dev/ttyUSB0`; flashing or diagnostics require `systemctl stop terminal` (documented, manual step — easy to forget).

### 4.3 Failure modes & boot races

- **Boot race**: `terminal.service` is `After=multi-user.target` only — CardKB I2C and CYD may enumerate late; mitigated by `robust_keys()` bus reopen + serial reopen backoff (0.5→5 s) + `Restart=always`, but first-boot splash can be skipped.
- **Serial link loss**: firmware watchdog banner at 60 s; host `_ensure_serial` reopens with backoff; splash/blob failures are silent-skip by design (login is safe idle).
- **Power-loss corruption**: journald/log2ram on SSD; btrfs `@data` compress=zstd; swapfile isolated on nodatacow `@swap` subvol; SD card protected from swap/journal writes.
- **Headless network lockout**: `network_automation_apply=false` default + mandatory 90 s rescue timer; NM powersave disabled, rfkill forced unblocked, regdom pinned PH.
- **Guest containment**: `guest` password hash committed in `ansible/roles/guest_demo/defaults/main.yml` (known creds `guest`/`guest` — by design for demo; nftables `skuid guest` egress drop + 8 MB tmpfs + 5 s reaper + staged sshd deny mitigate).
- **Mirror socket exposure**: `/tmp/whiskerframe_mirror.sock` chmod **0777** — any local user can attach and receive the full frame stream (and `desktop_mirror.py` forwards keystrokes).
- **Privilege surface**: `terminal.service` runs as **root** with `su` capability and `NoNewPrivileges=false` — deliberate (PAM boundary is the login gate), but it is the largest attack surface on the box.
- **`goodbye_hook` ≤8 s** window on shutdown; fails silent by contract.

### 4.4 Repo hygiene

- `whiskerframe_2026-11-11_23-41-21.md` (~4 MB Repomix dump) and `ai-prompt.md` at root; `__pycache__/` dirs present inside `3D Models/` and packages (gitignored but present in worktree); untracked `M5Stack CardKB ATMega8A.step` sits in `3D Models/CardKB Case/Model/` (consistent with NOTICE.md claim it was never committed — verified via `git ls-files`/`git log`).

---

## 5. Licensing & Dependency Audit

### 5.1 License structure (per `LICENSE` + `docs/LICENSE.md`)

| Scope | License | Notes |
|---|---|---|
| Code/scripts/docs, commits **≤ `82ebe23`** | MIT | `docs/licenses/MIT.txt` |
| Code/scripts/docs, commits **> `82ebe23`** (incl. HEAD) | **AGPL-3.0** | root `LICENSE`; network-use copyleft |
| `3D Models/CardKB Case/` (CKB_119/CKB_119t derivatives) | **CC BY-SA 4.0** | derivative of n602 Thingiverse 3359571; NOT AGPL |
| `3D Models/THQWGD001C/` | **CC BY 4.0** | Taro Hayashi, github.com/Taro-Hayashi/THQWGD001 |
| `assets/images/lyra/lyra-icon-32.png` | **TBD** | original; excluded from AGPL pending maintainer decision |
| `assets/images/cess/*` | removed at HEAD | historical artwork excluded from MIT+AGPL (NOTICE.md) |

**Conflicts flagged**: (a) `pyproject.toml` still says MIT while repo relicensed to AGPL — package metadata misrepresents terms; (b) CC BY-SA 4.0 CAD derivatives inside an AGPL repo are properly siloed per `docs/LICENSE.md`, but any distributed "kit" must keep the BY-SA notice attached; (c) upstream GrabCAD ATMega8A STEP is reference-only, non-redistributable — currently untracked, consistent with policy.

### 5.2 Third-party Python deps

| Dep | Where | License |
|---|---|---|
| pydantic ≥2.10.6 | root `whiskerframe` | MIT |
| pyserial ≥3.5 (`serial` extra) | transport + Pi host | BSD |
| Pillow ≥10 (`preview` extra, dev-host only) | preview/convert_splash/generate_goodbye | MIT-CMU (HPND) |
| PyYAML, python-dotenv | Pi host config | MIT |
| simplepam ≥0.1.5 | Pi login gate | MIT |
| hypothesis, pytest-ecosystem, ruff, mypy, black, esptool, rich, typer, questionary, pdoc3, no-implicit-optional, alltheutils | dev group | various permissive |

Pi venv deliberately minimal: `whiskerframe[serial]` + pyyaml + dotenv + simplepam only.

### 5.3 Firmware / system deps

| Dep | Where | Notes |
|---|---|---|
| TFT_eSPI **2.5.43** (pinned) | `firmware/cyd_display_link/platformio.ini` | Arduino lib; MIT |
| PlatformIO `esp32dev` + Arduino-ESP32 core | firmware build | espressif |
| esptool ≥5.4.0 | dev group / flash path | GPL-2.0 (tool only, not shipped) |
| Kiwix (`kiwix-serve` :8088) | `pi/bin/wiki`, `kiwix-tools` component | AGPL-3.0 (service, separate process) |
| Komodo Core 1.19.4 + FerretDB 2.5.0 + mongodb-documentdb 17-0.106.0 | `roles/komodo` (orphaned) | Komodo MIT-ish/custom; images pinned, not `:latest` |
| NetBird, Syncthing, File Browser, earlyoom, zram-tools, log2ram, iwd, hostapd, dnsmasq, nftables, fake-hwclock, btrfs-progs, git | ansible apt/Galaxy | assorted OSS; Galaxy: community.docker ≥3.10, community.general ≥8.0, ansible.posix ≥1.5 |

### 5.4 Upstream mechanical/CAD assets

| Asset | Upstream | License | Repo status |
|---|---|---|---|
| CKB_119 frame/keytop STEP `CKB_119_.stp` (SHA-256 `bb4c78bd…`) | n602 / Thingiverse 3359571 | CC BY-SA 4.0 | tracked |
| CKB_119t_.stl keytop reference | n602 / Thingiverse 3359571 | CC BY-SA 4.0 | **tracked** — contradicts NOTICE.md "not distributed" claim (flag) |
| THQWGD001C STEP ×8 | Taro-Hayashi/THQWGD001 | CC BY 4.0 | tracked, checksums in NOTICE.md |
| M5Stack CardKB ATMega8A.step | GrabCAD (Jason Febbraro) | non-redistributable reference | **untracked** on disk only |

---

## 6. Quick-onboarding cheat sheet

- **Run terminal locally**: `just sync` → on Pi `systemctl status terminal`; logs `journalctl -u terminal -f`; `[TP]` tracepoints via `WHISKERFRAME_DEBUG=1`.
- **Flash CYD**: `just build-firmware` → `scripts/flash_cyd_display_link.py --confirm` (needs 4 MiB backup @0x400000; stop `terminal.service` first).
- **Rebuild splash**: `just splash` (dev host only — Pillow never on Pi) → `just sync`.
- **Change hardware config**: edit `.whiskerframe.yaml` → `just sync` (+ `pi/*/install.sh` where units changed) → `just apply`.
- **Provision host**: `uvx --from ansible-core ansible-playbook -i ansible/inventory.ini ansible/site.yml` (vault pw at `~/.config/whiskerframe/vault-pass`).
- **Verify**: `just verify`, `scripts/run_all_acceptance_tests.py`, `scripts/verify_security_audit.py`, `scripts/verify_requirements_traceability.py`.
