# WhiskerFrame v0 Proof-of-Concept Demonstrator

**WhiskerFrame** is a compact, open-source cyberdeck platform by **Lyra Solutions**. The v0 demonstrator pairs a **Raspberry Pi Zero 2W** host with an **ESP32 CYD (Cheap Yellow Display)** coprocessor over USB-serial UART, an **M5Stack CardKB** I2C keyboard, and a **Waveshare UPS Module 3S** (INA219) battery monitor.

The v0 build is a working proof-of-concept for a low-power, headless, terminal-first field computer with a physical login gate, a hardened guest demonstration sandbox, resilient storage and network recovery, telemetry, offline documentation, and multi-PTY workspaces. It is submitted for **DICT SGF Track A** evaluation as the validated v0 baseline for the v1 hardware platform.

## What the v0 Demonstrator Does

- **CYD terminal bridge:** renders a real `bash -l` login shell as a 53-column VT100 grid on the ESP32-driven 320x240 display over a 115,200-baud serial link.
- **PAM login gate:** presents a user picker and masked password entry, authenticates against the host with PAM/`su`, and returns to the login screen on logout.
- **CardKB input:** polls the M5Stack CardKB over I2C, filters idle/garbage bytes with debounce, supports a sticky Ctrl latch, and provides SK6812 NeoPixel feedback.
- **Guest demonstration sandbox:** unprivileged `guest` account with an ephemeral 8 MB tmpfs home, cgroup/ulimit caps, a 5-second process reaper, nftables egress isolation, and staged SSH deny configuration.
- **Power and telemetry:** INA219 3S pack monitoring, low/critical battery alerts, clean critical-battery shutdown, and three-tier power profiles (`ACTIVE`, `POWERSAVE`, `AIRPLANE`).
- **Storage and resilience:** UUID-bound BTRFS data mount, zram plus SSD swap hierarchy, journald persistence, Wi-Fi persistence, and a three-tier self-healing network watchdog.
- **Offline tools:** 53-column `wf` CLI, Wi-Fi helper, offline `wiki` helper, workspace switcher, sensory profiles, and shutdown/reboot splash hooks.
- **Hardware enclosure:** parametric CardKB enclosure derivatives published under CC BY-SA 4.0 with reproducible CAD scripts and checksums.

## Verified QA Baseline

The repository is verified on the audit workstation before submission. Counts below are from the current `chore/dict-sgf-pre-submission-audit` branch and are re-run after all pre-submission changes:

| Gate | Command | Result |
| --- | --- | --- |
| Pytest suite | `.venv/bin/python -m pytest -q` | **276 passed**, 6 subtests passed, 5 warnings |
| Stress and endurance | `.venv/bin/python -m pytest -q scripts/reliability/test_stress_endurance.py` | **5/5 passed** |
| Master acceptance suite | `.venv/bin/python scripts/run_all_acceptance_tests.py` | **13/13 ATPs passed** |
| Security audit | `.venv/bin/python scripts/verify_security_audit.py` | **16/16 checks passed** |

The acceptance report is generated at [`docs/dev/acceptance-test-report.md`](docs/dev/acceptance-test-report.md), with traceability in [`docs/dev/feature-inventory-and-acceptance-tests.md`](docs/dev/feature-inventory-and-acceptance-tests.md).

## v1 Track A Roadmap

The v0 Raspberry Pi Zero 2W platform validated the software architecture, but two physical limits bound the next stage: **512 MB physical RAM (~416 MB Linux-usable)** and a **115,200-baud UART** display link. The v1 Track A platform therefore targets a **Raspberry Pi CM4 Lite carrier** with **native HDMI-CSI KVM** and a **dual-GbE tap** for out-of-band management and network visibility. This removes the serial bandwidth ceiling and the small-memory ceiling while preserving the WhiskerFrame terminal, login, sandbox, and recovery software stack.

Upstream components such as PiKVM `kvmd` and `uStreamer` remain **separate GPLv3 system packages**; they are not vendored into this repository and are not covered by WhiskerFrame's MPL-2.0 license. See [`docs/LICENSE.md`](docs/LICENSE.md) and [`docs/NOTICE.md`](docs/NOTICE.md).

## Quick Start

```bash
# Clone and enter the repository
git clone https://github.com/whinee/WhiskerFrame.git
cd whiskerframe

# Create the local environment from the committed template
cp .env.example .env
cp .whiskerframe.example.yaml .whiskerframe.yaml
# Edit .env and .whiskerframe.yaml for your host

# Run the test suite
uv sync
uv run pytest -q

# Generate the acceptance report
uv run python scripts/run_all_acceptance_tests.py
```

## Documentation

- **Architecture and requirements:** [`docs/specifications/architecture.md`](docs/specifications/architecture.md), [`docs/specifications/product-requirements.md`](docs/specifications/product-requirements.md)
- **Operator and developer manual:** [`docs/manual/README.md`](docs/manual/README.md)
- **Hardware build and pinouts:** [`docs/Pinouts.md`](docs/Pinouts.md), [`docs/Schematics.md`](docs/Schematics.md), [`docs/Bill of Materials.md`](docs/Bill%20of%20Materials.md), [`docs/dev/manual-hardware-steps.md`](docs/dev/manual-hardware-steps.md)
- **Demo-day and field guide:** [`docs/dev/demo-day.md`](docs/dev/demo-day.md), [`docs/dev/operator-field-guide.md`](docs/dev/operator-field-guide.md)
- **Security posture and limitations:** [`SECURITY.md`](SECURITY.md)
- **Licensing and third-party notices:** [`docs/LICENSE.md`](docs/LICENSE.md), [`docs/NOTICE.md`](docs/NOTICE.md)

## Licensing

WhiskerFrame custom source code, scripts, and technical documentation are licensed under the **Mozilla Public License 2.0 (MPL-2.0)**. Historical commits up to the documented boundary remain available under the MIT License; see [`docs/LICENSE.md`](docs/LICENSE.md) for the exact boundary and scope.

- **CKB_119 CardKB enclosure derivatives and upstream STEP:** CC BY-SA 4.0, attributed to n602 in [`docs/NOTICE.md`](docs/NOTICE.md).
- **THQWGD001C wheel encoder CAD:** CC BY 4.0, attributed to Taro Hayashi in [`docs/NOTICE.md`](docs/NOTICE.md).
- **Historical Cess artwork:** excluded from the project license and documented in [`docs/NOTICE.md`](docs/NOTICE.md#artwork-by-cess-historical).
- **Separate system packages:** PiKVM `kvmd` and `uStreamer` are upstream GPLv3 packages and remain separate from this repository.
