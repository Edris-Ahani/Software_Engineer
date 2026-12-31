# Lesson 002: OpenWrt Internal Architecture, UCI, `netifd` & DSA

> 🌐 **Persian edition:** [002_OpenWrt_Architecture_and_UCI_Persian.md](002_OpenWrt_Architecture_and_UCI_Persian.md) | 🏠 **Main Index:** [README_English.md](../README_English.md)

OpenWrt is a full, modular, lightweight Linux distribution tailored for embedded routers. Understanding its core daemons bridges the gap between the LuCI web UI and SSH administration.

---

## 1. Unified Configuration Interface (`UCI`)

OpenWrt stores nearly all system settings in uniform files under `/etc/config/`. Both LuCI and the `uci` CLI edit these exact same files:

| File under `/etc/config/` | Responsibility |
| :--- | :--- |
| `network` | Switch ports, `br-lan` bridge, WAN/LAN/Guest IPs, and VPN interfaces |
| `wireless` | Wi-Fi radios (2.4GHz / 5GHz), encryption, and Guest SSIDs |
| `firewall` | `fw4`/`nftables` zones, forwarding policies, redirects, and traffic rules |
| `dhcp` | `dnsmasq` DHCP pools, static leases, and DNS forwarding |
| `openvpn` | Registered OpenVPN service instances and config file paths |
| `pbr` | Policy-Based Routing rules and interface monitoring |
| `system` | Hostname, NTP time sync, logging, and LEDs |
| `dropbear` | Lightweight OpenWrt SSH server |

### Essential `uci` Commands
```sh
# Inspect entire firewall or network config
uci show network
uci show firewall

# Read a single value
uci get network.lan.ipaddr

# Change, commit to flash, and reload service
uci set system.@system[0].hostname='HomeRouter'
uci commit system
/etc/init.d/system reload

# View uncommitted changes or revert mistakes
uci changes
uci revert firewall
```

> [!TIP]
> **Three-step UCI lifecycle:** 1) `uci set` (stages in memory) -> 2) `uci commit` (persists to flash) -> 3) service `reload`/`restart` (applies live to kernel).

---

## 2. Core OpenWrt Subsystems

### A) `netifd` and Device vs Interface
* **Device (Layer 2):** Kernel physical/virtual link such as `wan`, `lan1`, `br-lan`, `tun0`, `tun1`.
* **Interface (Layer 3):** Logical config block in `/etc/config/network` assigning a protocol (`static`, `dhcp`, `pppoe`, `wireguard`, `none`) to a Device.
* **The `proto='none'` Pitfall:** When an external daemon (like OpenVPN Server on `tun1`) creates a device and configures its own IPv4 address, declaring an unmanaged `proto='none'` interface on `tun1` can cause `netifd` to flush `10.8.0.1/24` during network reloads! For OpenVPN Server (`tun1`), omit `network.vpnserver` entirely and bind `tun1` directly in the firewall (Lesson 003).

### B) DSA (Distributed Switch Architecture)
Modern OpenWrt routers (including ASUS RT-AX53U / MT7621) use DSA instead of legacy `swconfig`. Each physical Ethernet port appears as a standard Linux netdev (`lan1`, `lan2`, `lan3` enslaved to `br-lan`, and `wan` standalone), making bridges and VLANs clean and predictable.

### C) `procd` & Hotplug
Services in `/etc/init.d/` are supervised by `procd` and automatically respawned on failure:

```sh
# Restart one OpenVPN instance without interrupting the other
/etc/init.d/openvpn restart myserver
/etc/init.d/openvpn restart mkclient
```

### D) `dnsmasq` (DHCP + DNS)
Acts as both the LAN DHCP server (allowing **Static Leases** by MAC address for TVs, servers, or PBR targets) and the local caching DNS resolver.

---

## 3. Package Management (`apk` on 25.12+ vs `opkg` on 24.10-)

```sh
# OpenWrt 25.12+ (apk)
apk update
apk add tcpdump luci-app-sqm

# OpenWrt 24.10 and earlier (opkg)
opkg update
opkg install tcpdump luci-app-sqm
```

> [!WARNING]
> **Critical Mistake to Avoid:** Never run bulk package upgrades (`opkg upgrade` / `apk upgrade`) on OpenWrt. Kernel modules (`kmod-*`) require exact build parity and bulk upgrades can break bootability or fill overlay flash. Always upgrade via **Sysupgrade**.

---

## 4. Resource Checks & Safe Backups

Before modifying configs or installing packages, check free flash/RAM and take a backup (or run [`scripts/002_backup_openwrt.sh`](../scripts/002_backup_openwrt.sh)):

```sh
# Check free flash storage (overlay) and RAM
df -h /overlay
free -m

# Create a full OpenWrt configuration backup archive
sysupgrade -b /tmp/openwrt-backup.tar.gz
```

---

**Next Lesson:** [Lesson 003: Firewall `fw4` & `nftables`](../003_Firewall_fw4_and_nftables/003_Firewall_fw4_and_nftables_English.md)
