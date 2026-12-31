# Lesson 006: Advanced OpenWrt Router Capabilities

> 🌐 **Persian edition:** [006_Advanced_OpenWrt_Capabilities_Persian.md](006_Advanced_OpenWrt_Capabilities_Persian.md) | 🏠 **Main Index:** [README_English.md](../README_English.md)

An OpenWrt router (especially capable hardware like the ASUS RT-AX53U with dual-core MT7621, 256 MB RAM, and USB) is a full embedded Linux server. Below are the highest-value real-world capabilities you can deploy on it.

---

## 1. Eliminating Lag & Bufferbloat with SQM QoS (`Cake`)

When heavy downloads or uploads cause gaming ping spikes and choppy video calls, the culprit is **Bufferbloat**.
* **Packages:** `luci-app-sqm` (`sqm-scripts` + `cake` qdisc).
* **Setup:** Target interface `wan`, set download/upload limits to **85%–90%** of measured line bandwidth, and select `cake` with `piece_of_cake.qos`.
* Ready-to-use template: [`configs/007_uci_sqm_qos.example`](../configs/007_uci_sqm_qos.example).

---

## 2. Guest Wi-Fi & IoT Network Isolation

Keep guests and untrusted smart-home gadgets (cameras, TVs, smart plugs) completely isolated from your private LAN (`192.168.50.0/24`):
1. Create a static `guest` interface on a separate subnet (`192.168.60.1/24`) in `/etc/config/network`.
2. Attach a dedicated Wi-Fi SSID with **`option isolate '1'`** (client-to-client isolation) in `/etc/config/wireless` (see [`configs/008_uci_wireless_guest.example`](../configs/008_uci_wireless_guest.example)).
3. Create a `guest` firewall zone forwarding **only to `wan`**, plus an input accept rule solely for DHCP/DNS (`53, 67, 68`).

---

## 3. Network-Wide Ad Blocking & Encrypted DNS (DoH / DoT)

* **DNS-over-HTTPS (prevents ISP DNS hijacking/poisoning):**
  Install `https-dns-proxy` + `luci-app-https-dns-proxy` to forward all LAN DNS queries over encrypted HTTPS to Cloudflare (`1.1.1.1`) or Quad9.
* **Router-level Ad Blocking:**
  Install `adblock-fast` + `luci-app-adblock-fast` (lightweight, native `dnsmasq` integration), or deploy **AdGuard Home** (when flash/USB space permits) for per-device dashboards and parental filters.

---

## 4. Router Security Hardening

1. **SSH Key-Only Authentication:**
   Add your workstation's SSH public key to `/etc/dropbear/authorized_keys`, verify login works, then disable password logins in `dropbear`.
2. **Automated Threat Blocking (`banIP`):**
   Install `banip` + `luci-app-banip` to drop known scanners, botnets, and brute-force sources natively in `nftables`.
3. **Never Expose Admin Ports on WAN:**
   Keep LuCI (`80/443`) and SSH (`22`) closed on `wan`. For remote administration, connect via your OpenVPN/WireGuard server first, then access `192.168.50.1`.

---

## 5. Dynamic DNS (DDNS) for Non-Static Public IPs

If your ISP public IP changes, install `luci-app-ddns` with **DuckDNS** or **Cloudflare DNS**. OpenWrt automatically updates your hostname whenever the WAN IP changes so mobile `.ovpn` profiles (`remote home.example.com 45324`) never break.

---

## 6. Multi-WAN Failover & USB Tethering Backup

Install `luci-app-mwan3` plus USB networking drivers (`kmod-usb-net-rndis` for Android or `kmod-usb-net-ipheth` for iOS) so plugging in a 4G phone or USB modem automatically takes over internet egress if fiber goes down.

---

## 7. Traffic Monitoring, Wake-on-LAN & USB NAS

| Capability | Recommended Package | Real-World Use |
| :--- | :--- | :--- |
| **Per-Device Bandwidth Usage** | `luci-app-nlbwmon` | Track monthly download/upload totals per phone/PC |
| **Total Interface Traffic Graphs** | `luci-app-vnstat2` | Hourly, daily, and monthly WAN/VPN bandwidth reports |
| **Remote Wake-on-LAN** | `luci-app-wol` | Connect via VPN and wake your powered-off home desktop |
| **USB Home NAS** | `luci-app-samba4` + `kmod-fs-ext4` | Share an external USB drive across your local network |

---

**Next Lesson:** [Lesson 007: 5-Layer Troubleshooting Playbook & Real Case Study](../007_Troubleshooting_Playbook_and_Case_Study/007_Troubleshooting_Playbook_and_Case_Study_English.md)
