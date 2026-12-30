# Security Policy and v0 Limitations

WhiskerFrame v0 is a proof-of-concept demonstrator. It is designed for a physically controlled demonstration deck and is not yet a hardened multi-tenant production appliance. This document records the implemented controls, accepted v0 risks, and the v1 Track A remediation path.

## Supported Versions

| Version | Status | Security support |
| --- | --- | --- |
| v0 proof-of-concept demonstrator | Current submission baseline | Best-effort fixes during evaluation; not production-supported |
| v1 Track A (CM4 Lite carrier) | Planned | Hardened target platform |

## Reporting a Vulnerability

Please report security issues privately through the GitHub security advisory flow at `https://github.com/whinee/WhiskerFrame/security/advisories/new` rather than opening a public issue with exploit details. Include the affected commit, reproduction steps, and whether physical access to the deck is required.

## Implemented Controls

- **Secrets hygiene:** `.env`, live `.whiskerframe.yaml`, private keys, and vault files are gitignored. `.env.example` uses placeholder host and key paths only. The guest account password hash is no longer committed; provisioning requires a SHA-512 crypt hash supplied through Ansible Vault or extra variables, and the role asserts that a hash is present before creating the account.
- **Guest demonstration sandbox:** the `guest` account has an ephemeral 8 MB tmpfs home, `nodev,nosuid,mode=0700` mount options, cgroup and ulimit caps, a 5-second process reaper, nftables egress isolation keyed on the guest UID, PAM session cleanup, and a staged SSH `DenyUsers` drop-in that is never reloaded automatically.
- **Local IPC permissions:** the terminal mirror socket at `/tmp/whiskerframe_mirror.sock` is created with mode `0600` so only the owning service account can attach and receive the frame stream. Workspace IPC at `/run/whiskerframe/workspaces.sock` (fallback `/tmp/whiskerframe_workspaces.sock`) remains mode `0666` so each logged-in user's CLI can request workspace operations; the daemon authenticates every request with Linux `SO_PEERCRED` and enforces per-user ownership checks. Moving workspace IPC behind a dedicated group and stricter runtime directory is a v1 hardening item.
- **Privilege boundary:** `terminal.service` deliberately runs as root with `NoNewPrivileges=false` because the PAM/`su` login gate must be able to start a shell as any configured account. The login gate, not a lower-privileged service user, is the v0 security boundary. Device access is restricted to the CYD serial device and CardKB I2C bus.
- **Configuration consistency:** storage templates and role defaults use `/mnt/250GB-SSD`; the example battery configuration enables `auto_shutdown: true` so a critical 3S pack triggers a clean poweroff.
- **Upstream separation:** PiKVM `kvmd` and `uStreamer` are GPLv3 system packages installed and updated separately from this repository. WhiskerFrame does not vendor them or link them into its MPL-2.0 code.

## Accepted v0 Risks and v1 Track A Roadmap

- **Root terminal bridge:** running the bridge as root with `NoNewPrivileges=false` is required by the current PAM/`su` design. v1 should split the privileged login broker from an unprivileged renderer/PTY service, use a dedicated login group, and constrain the broker with systemd sandboxing and seccomp.
- **Single shared mirror socket:** restricting the socket to `0600` limits access to the service owner, but a root-owned stream socket remains a high-value local target. v1 should move IPC to a root-owned runtime directory with explicit client authorization and audit logging.
- **Serial and memory ceilings:** the v0 115,200-baud UART link and ~416 MB Linux-usable RAM limit throughput and service isolation. The v1 Track A CM4 Lite carrier replaces these with native HDMI-CSI KVM and a dual-GbE tap.
- **Physical access:** the deck has no tamper-resistant enclosure or secure boot chain in v0. Treat physical possession as full compromise of the demonstration host unless disk encryption and verified boot are added.
- **Guest sandbox:** network and process containment are strong for a demo, but the guest shares the host kernel. Do not expose the guest account to untrusted networks without the staged SSH deny and nftables rules verified on the live host.
