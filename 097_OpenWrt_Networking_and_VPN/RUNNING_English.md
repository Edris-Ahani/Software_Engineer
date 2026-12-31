# Installation, Execution & Operational Guide on OpenWrt

> 🌐 **Persian edition:** [RUNNING_Persian.md](RUNNING_Persian.md) | 🏠 **Main Index:** [README_English.md](README_English.md)

This guide covers exact package installation steps for OpenWrt (`apk` and `opkg`), safe execution procedures for every script in `scripts/`, expected outputs, rollback instructions, and local workstation validation.

---

## 1. Installing Required Packages on OpenWrt

Connect via SSH (`ssh root@192.168.50.1`) and run the command matching your OpenWrt release:

### OpenWrt 25.12+ (`apk` package manager)
```sh
apk update
# Core packages for simultaneous OpenVPN (with kernel DCO) and PBR
apk add openvpn-openssl kmod-ovpn-dco-v2 openvpn-easy-rsa luci-app-openvpn pbr luci-app-pbr

# Optional diagnostic and advanced capability packages
apk add tcpdump luci-app-sqm https-dns-proxy luci-app-https-dns-proxy
```

### OpenWrt 24.10 and earlier (`opkg` package manager)
```sh
opkg update
# Core packages for simultaneous OpenVPN and PBR
opkg install openvpn-openssl openvpn-easy-rsa luci-app-openvpn pbr luci-app-pbr

# Optional diagnostic and advanced capability packages
opkg install tcpdump luci-app-sqm https-dns-proxy luci-app-https-dns-proxy
```

> [!WARNING]
> **Flash storage & upgrade safety:** Always verify free overlay space (`df -h /overlay`) before installing optional packages. Never bulk-upgrade all installed packages on OpenWrt; always use `sysupgrade` for firmware/kernel upgrades.

---

## 2. Running the Operational Scripts (`scripts/`)

All scripts target **BusyBox `ash` / POSIX `sh`** so they run natively on OpenWrt without requiring `bash`.

### Safe Remote Execution from Windows (Zero Flash Writes)
To run the read-only diagnostic script directly from your Windows machine:

```powershell
cmd /c "ssh root@192.168.50.1 sh < C:\Users\Edris\MyProjects\Software_Engineer\097_OpenWrt_Networking_and_VPN\scripts\001_diag_network.sh"
```

### Script Reference: Purpose, Inputs, Expected Outputs & Limitations

| Script | Purpose | Command on Router | Expected Output | Limitations & Safety Notes |
| :--- | :--- | :--- | :--- | :--- |
| `001_diag_network.sh` | Full read-only snapshot of interfaces, `tun0`/`tun1`, `fw4`, `pbr`, and OpenVPN | `sh /tmp/001_diag_network.sh` | Prints IPv4 addresses for `tun0`/`tun1`, `pbr_wan`/`pbr_vpnclient` tables, `Allow-OpenVPN` counters, and redacted configs | 100% read-only; modifies nothing on the router. |
| `002_backup_openwrt.sh` | Full backup of OpenWrt UCI configs, OpenVPN, and Easy-RSA PKI | `sh /tmp/002_backup_openwrt.sh` | Creates timestamped archive `/tmp/openwrt-backup-YYYYMMDD-HHMMSS.tar.gz` | `/tmp` resides in RAM; copy the archive off-router via `scp` before rebooting. |
| `003_setup_easyrsa_ovpn.sh` | Automated Easy-RSA ECDSA PKI, `tls-crypt-v2`, and inline `.ovpn` generator | `PUBLIC_HOST=78.38.59.121 PUBLIC_PORT=45324 CLIENT_NAME=phone sh /tmp/003_setup_easyrsa_ovpn.sh` | Populates `/etc/easy-rsa/pki/` and outputs a ready-to-import `/tmp/phone.ovpn` | Uses fast EC keys (`dh none`); keep `/etc/easy-rsa/pki/private` strictly `chmod 700`. |
| `004_setup_wireguard_server.sh` | Complete WireGuard server provisioning via UCI with PBR `fwmark 0x10000` | `sh /tmp/004_setup_wireguard_server.sh` | Creates `wg0` (`10.9.0.1/24`), firewall rules, and prints mobile client config | Requires `wireguard-tools`; forward UDP `51820` on the upstream ISP modem. |
| `005_check_killswitch_and_leak.sh` | Verifies active egress route, public IP, DNS path, and `rp_filter` state | `sh /tmp/005_check_killswitch_and_leak.sh` | Shows `ip route get 1.1.1.1` resolving via `tun0`, `rp_filter=0`, and current public egress IP | Public IP lookup requires `curl` or `wget` and active internet access. |

---

## 3. Emergency Rollback Procedure

If a manual configuration change breaks connectivity:

```sh
# Restore a backup created by 002_backup_openwrt.sh
sysupgrade -r /tmp/openwrt-backup-YYYYMMDD-HHMMSS.tar.gz
reboot
```

If SSH/LuCI becomes completely unreachable, enter **OpenWrt Failsafe Mode** (press the hardware Reset button when the system LED blinks rapidly during boot, then connect via static IP `192.168.1.2/24` to `192.168.1.1`).

---

## 4. Running Local Automated Validation Tests

Run the `pytest` suite from your workstation to verify bilingual parity, RTL markers, English-only source/config hygiene, relative links, and script syntax:

```powershell
cmd /c "cd /d C:\Users\Edris\MyProjects\Software_Engineer\097_OpenWrt_Networking_and_VPN && pytest -v tests/test_openwrt_guide_validation.py"
```
