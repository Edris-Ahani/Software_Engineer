# Complete Guide to OpenWrt Networking, `fw4` Firewall, Simultaneous VPN & PBR

> 🌐 **Persian edition of this guide:** [README_Persian.md](README_Persian.md)

This topic is a **self-contained, end-to-end practical handbook** for mastering **OpenWrt routers (24.10 with `opkg` and 25.12+ with `apk`, Linux kernel networking, and `fw4`/`nftables`)**. Rather than blindly pasting commands, you will learn exactly how packets are routed, filtered, NATed, and tunneled inside Linux so you can architect, configure, and troubleshoot any home or lab router setup yourself.

---

## Prerequisites

* A router running **OpenWrt 23.05 / 24.10 / 25.12+** (reference hardware used throughout this guide: `ASUS RT-AX53U` running OpenWrt 25.12.7 with `OpenVPN 2.7.10` behind an ISP fiber modem).
* SSH access (`ssh root@192.168.50.1`) or LuCI web interface access.
* Basic command-line familiarity — all Linux networking concepts and UCI tools are taught from first principles.

---

## Ordered Learning Path (8 Complete Lessons)

| Lesson | Topic | Link |
| :--- | :--- | :--- |
| **`001`** | Linux Networking Fundamentals (IP/CIDR, Routing Tables, NAT/Double NAT/Hairpin, Conntrack, `ip rule`, `fwmark`, `rp_filter`, MTU) | [Lesson 001: Networking Fundamentals](001_Networking_Fundamentals/001_Networking_Fundamentals_English.md) |
| **`002`** | OpenWrt Internal Architecture (`UCI`, `netifd`, `DSA`, `procd`, `dnsmasq`, Device vs Interface, `apk`/`opkg` packages, Backups) | [Lesson 002: OpenWrt Architecture & UCI](002_OpenWrt_Architecture_and_UCI/002_OpenWrt_Architecture_and_UCI_English.md) |
| **`003`** | `fw4` & `nftables` Firewall (`input/output/forward`, Zones, Traffic Rules vs Port Forwards, Masquerade, direct `tun1` binding) | [Lesson 003: Firewall fw4 & nftables](003_Firewall_fw4_and_nftables/003_Firewall_fw4_and_nftables_English.md) |
| **`004`** | Simultaneous OpenVPN Client & Server (`ovpn-dco`, `tls-crypt-v2`, `dh none`, `multihome`, `mark 65536`, Easy-RSA, TCP fallback & WireGuard) | [Lesson 004: Simultaneous VPN Client & Server](004_Simultaneous_VPN_Client_and_Server/004_Simultaneous_VPN_Client_and_Server_English.md) |
| **`005`** | Policy-Based Routing (`pbr`), dynamic routing tables, solving UDP Source IP/Masquerade collisions, split-tunneling & Kill-Switch | [Lesson 005: PBR & Kill-Switch](005_Policy_Based_Routing_and_KillSwitch/005_Policy_Based_Routing_and_KillSwitch_English.md) |
| **`006`** | Full OpenWrt Router Capabilities (SQM/Cake anti-bufferbloat, Guest/IoT isolation, Adblock & DoH/DoT DNS, SSH hardening & BanIP, DDNS, Multi-WAN/USB, NAS & WoL) | [Lesson 006: Advanced OpenWrt Capabilities](006_Advanced_OpenWrt_Capabilities/006_Advanced_OpenWrt_Capabilities_English.md) |
| **`007`** | 5-Layer Troubleshooting Playbook + Real Router Case Study (3 real root causes analyzed & fixed) + Command Cheat Sheet | [Lesson 007: Troubleshooting Playbook & Case Study](007_Troubleshooting_Playbook_and_Case_Study/007_Troubleshooting_Playbook_and_Case_Study_English.md) |
| **`008`** | Hands-On Progressive Exercises with Complete Solutions and Verification Criteria | [Lesson 008: Exercises & Solutions](008_Exercises_and_Solutions/008_Exercises_and_Solutions_English.md) |

---

## Companion Guides & Operational Assets

* **Installation, Execution & Backup Guide:** [RUNNING_English.md](RUNNING_English.md)
* **Validation Report & Test Results:** [VALIDATION_English.md](VALIDATION_English.md)

### Ready-to-Use Configuration Templates (`configs/`)
* [`configs/001_openvpn_server.conf`](configs/001_openvpn_server.conf) — Production OpenVPN 2.7+ Server (`ovpn-dco` + `tls-crypt-v2` + `multihome` + `mark 65536`)
* [`configs/002_openvpn_client.ovpn`](configs/002_openvpn_client.ovpn) — Production OpenVPN Client template for whole-home egress (`tun0`)
* [`configs/003_openvpn_mobile_client.ovpn`](configs/003_openvpn_mobile_client.ovpn) — Mobile/laptop client profile template
* [`configs/004_uci_network.example`](configs/004_uci_network.example) — Reference `/etc/config/network` (LAN, WAN, `vpnclient`, and optional Guest network)
* [`configs/005_uci_firewall.example`](configs/005_uci_firewall.example) — Reference `/etc/config/firewall` (direct `tun1` binding, `Allow-OpenVPN`, Guest isolation, Kill-Switch)
* [`configs/006_uci_pbr.example`](configs/006_uci_pbr.example) — Reference `/etc/config/pbr` (`OVPN-Server-Out`, LAN device bypass, domain routing)
* [`configs/007_uci_sqm_qos.example`](configs/007_uci_sqm_qos.example) — Anti-bufferbloat SQM configuration (`cake` + `piece_of_cake.qos`)
* [`configs/008_uci_wireless_guest.example`](configs/008_uci_wireless_guest.example) — Isolated Guest/IoT Wi-Fi SSID configuration

### Runnable BusyBox/OpenWrt Scripts (`scripts/`)
* [`scripts/001_diag_network.sh`](scripts/001_diag_network.sh) — Read-only full diagnostic snapshot of interfaces, routes, `fw4`, `pbr`, and OpenVPN
* [`scripts/002_backup_openwrt.sh`](scripts/002_backup_openwrt.sh) — Safe pre-change backup of OpenWrt UCI and Easy-RSA configurations
* [`scripts/003_setup_easyrsa_ovpn.sh`](scripts/003_setup_easyrsa_ovpn.sh) — Automated Easy-RSA PKI, `tls-crypt-v2`, and inline client `.ovpn` generator
* [`scripts/004_setup_wireguard_server.sh`](scripts/004_setup_wireguard_server.sh) — Full WireGuard server setup via UCI with PBR-compatible `fwmark 0x10000`
* [`scripts/005_check_killswitch_and_leak.sh`](scripts/005_check_killswitch_and_leak.sh) — Verify active egress route, public IP, DNS, and Kill-Switch behavior

---

## Reference Architecture

```mermaid
flowchart LR
    Phone["Remote Client (SIM Data)"] -->|"UDP 45324 -> Public IP"| Modem["ISP Fiber Modem (192.168.1.1)"]
    Modem -->|"Port Forward 45324 -> 1194"| WAN["OpenWrt WAN (192.168.1.2)"]
    subgraph OpenWrt["OpenWrt Router (192.168.50.1)"]
        WAN --> FW["fw4 / nftables"]
        FW --> OVPN_S["OpenVPN Server tun1 (10.8.0.1/24)"]
        LAN["Home LAN br-lan (192.168.50.0/24)"] --> FW
        OVPN_S -->|"Zone: lan -> wan"| OVPN_C["OpenVPN Client tun0 (10.10.11.32)"]
        FW -->|"mark 0x10000 -> table pbr_wan"| WAN
    end
    OVPN_C -->|"Encrypted Tunnel"| RemoteVPN["Remote VPN Server"]
    RemoteVPN --> Internet["Open Internet"]
```

---

## Quick Local Validation Command

Run the automated validation suite on your workstation to verify bilingual pairs, RTL wrappers, English-only code/configs, markdown links, and script syntax:

```powershell
cmd /c "cd /d C:\Users\Edris\MyProjects\Software_Engineer\097_OpenWrt_Networking_and_VPN && pytest -v tests/test_openwrt_guide_validation.py"
```

---

## Official Documentation Sources

* [OpenWrt Official Documentation](https://openwrt.org/docs/start)
* [OpenWrt Firewall (`fw4` / UCI Firewall)](https://openwrt.org/docs/guide-user/firewall/firewall_configuration)
* [OpenWrt Policy-Based Routing (`pbr`) Documentation](https://docs.openwrt.melmac.ca/pbr/)
* [OpenVPN 2.6 / 2.7 Reference Manual](https://openvpn.net/community-resources/reference-manual-for-openvpn-2-6/)
* [OpenWrt SQM QoS Guide](https://openwrt.org/docs/guide-user/network/traffic-shaping/sqm)
* [OpenWrt WireGuard Guide](https://openwrt.org/docs/guide-user/services/vpn/wireguard/start)
