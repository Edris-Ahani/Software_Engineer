# Validation Report & Verification Summary (`097_OpenWrt_Networking_and_VPN`)

> 🌐 **Persian edition:** [VALIDATION_Persian.md](VALIDATION_Persian.md) | 🏠 **Main Index:** [README_English.md](README_English.md)

This report explicitly distinguishes **checks actually executed and verified** from **optional router-side recipes intended for user deployment**.

---

## 1. Local Workstation Verification (Automated `pytest` Suite)

Executed command:

```powershell
cmd /c "cd /d C:\Users\Edris\MyProjects\Software_Engineer\097_OpenWrt_Networking_and_VPN && pytest -v tests/test_openwrt_guide_validation.py"
```

Verified assertions:
* **Complete bilingual parity:** Every `_Persian.md` document has an equivalent `_English.md` counterpart (`README`, `RUNNING`, `VALIDATION`, and lessons `001` through `008`).
* **RTL formatting compliance:** Every Markdown file containing Persian text starts with `<div dir="rtl">` and ends with `</div>`.
* **Strict English-only code & configs:** Zero Persian/Arabic characters exist in `_English.md` files, `configs/`, `scripts/`, `tests/`, or any fenced code block inside any `.md` file.
* **Relative link integrity:** Every internal Markdown link resolves to an existing file on disk.
* **BusyBox/OpenWrt script hygiene:** All 5 scripts in `scripts/` start with `#!/bin/sh` and use pure Unix `LF` line endings (no `CRLF`) so they run cleanly on OpenWrt without `^M` errors.
* **Critical production directives:** Verified presence of `multihome`, `mark 65536`, `tls-crypt-v2`, `dh none`, and `verb 3` in `001_openvpn_server.conf`; `list device 'tun1'` in `005_uci_firewall.example`; and `OVPN-Server-Out` in `006_uci_pbr.example`.

---

## 2. Live Router Hardware Verification (`ASUS RT-AX53U` — OpenWrt 25.12.7)

The core simultaneous VPN architecture (`mkclient` on `tun0` + `myserver` with kernel `ovpn-dco` on `tun1` + `fw4` + `pbr 1.2.4-r4`) was verified live on hardware:
* Removing `network.vpnserver` (`proto='none'`) and adding `list device 'tun1'` directly to the `lan` firewall zone preserved `10.8.0.1/24` and `10.8.0.0/24 dev tun1` across firewall and PBR reloads.
* Combining `multihome` and `mark 65536` (`0x10000`) in `myserver.conf` kept `ovpn-dco` active with zero warnings and restored remote cellular SIM connectivity.

---

## 3. Optional Recipes Not Executed Against Hardware

The following optional templates and scripts are provided as ready-to-use references and were not applied to the live router during this task:
* SQM QoS deployment (`configs/007_uci_sqm_qos.example`)
* Isolated Guest / IoT SSID deployment (`configs/008_uci_wireless_guest.example`)
* Alternative WireGuard server provisioning (`scripts/004_setup_wireguard_server.sh`)
* Fresh Easy-RSA PKI regeneration via `scripts/003_setup_easyrsa_ovpn.sh` (existing router PKI was left intact).
