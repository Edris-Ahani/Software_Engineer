# Lesson 007: 5-Layer Troubleshooting Playbook & Real Case Study

> 🌐 **Persian edition:** [007_Troubleshooting_Playbook_and_Case_Study_Persian.md](007_Troubleshooting_Playbook_and_Case_Study_Persian.md) | 🏠 **Main Index:** [README_English.md](../README_English.md)

Guessing wastes hours in network engineering. By tracing a packet across 5 ordered layers, you can isolate any VPN, firewall, or PBR fault in under 3 minutes. (Run [`scripts/001_diag_network.sh`](../scripts/001_diag_network.sh) to capture all 5 layers in one read-only pass.)

---

## 1. The 5-Layer Diagnostic Checklist

### Layer 1: Is the Daemon Running and Listening on the Right Port?
```sh
ps w | grep openvpn
netstat -ulnp | grep 1194
```
* If port `1194` is missing, the daemon failed to start; inspect `logread -e openvpn`.

### Layer 2: Do `tun0` and `tun1` Have Valid IPv4 Addresses and Routes?
```sh
ip -4 addr show tun0
ip -4 addr show tun1
ip route show
```
* Confirm `10.8.0.1/24` on `tun1` and route `10.8.0.0/24 dev tun1`.
* Confirm client IP on `tun0` plus `0.0.0.0/1` and `128.0.0.0/1`.

### Layer 3: Are Packets Reaching the OpenWrt Firewall?
```sh
nft list chain inet fw4 input_wan | grep 1194
```
* Trigger a cellular connection attempt and re-run the command. If `packets` stays `0`, the blockage is upstream of OpenWrt (ISP modem Port Forwarding, changed public IP, or carrier UDP filtering).

### Layer 4: Is OpenVPN Seeing Packets and Replying via `wan` with the Right Source IP?
```sh
logread -f -e openvpn
ip rule show
ip route show table pbr_wan
tcpdump -n -i wan udp port 1194
```
* Every inbound `SIM_IP.xxxx > 192.168.1.2.1194` must produce a matching reply `192.168.1.2.1194 > SIM_IP.xxxx` on `wan`.

### Layer 5: Connected, But No Internet? (Forwarding, NAT & DNS)
```sh
nft list chain inet fw4 forward
nft list chain inet fw4 srcnat
sysctl net.ipv4.ip_forward net.ipv4.conf.all.rp_filter net.ipv4.conf.wan.rp_filter
```
* Ping in order from the connected phone: 1) `10.8.0.1` (tunnel health), 2) `1.1.1.1` (forwarding + masquerade), 3) `google.com` (DNS resolution).

---

## 2. Real-World Case Study: 3 Simultaneous Bugs on OpenWrt 25.12 + OpenVPN 2.7

This real production case occurred on an `ASUS RT-AX53U` running simultaneous OpenVPN Client and Server (`ovpn-dco`) and demonstrates every layer of this handbook:

| # | Observed Symptom | Verified Root Cause | Production Fix |
| :--- | :--- | :--- | :--- |
| **1** | Connected client had zero data flow and disconnected after 26s | Declaring `network.vpnserver` (`proto='none'`) caused `netifd` to flush `10.8.0.1/24` off `tun1`, deleting route `10.8.0.0/24` (`Address not available`). | Deleted `network.vpnserver` and bound `list device 'tun1'` directly in `lan` zone of `/etc/config/firewall`. |
| **2** | Worked from modem LAN (`192.168.1.1`), completely silent over SIM cellular data | Without `multihome` and `mark 65536`, replies to public SIM IPs picked `10.10.11.32` (`tun0`) as Source IP before PBR ran, breaking Conntrack and forcing `masquerade` to rewrite port `1194`. | Added `multihome` and `mark 65536` (`0x00010000` = `pbr_wan`) to `myserver.conf` so userspace and kernel `ovpn-dco` both egress cleanly via `wan`. |
| **3** | Zero error lines in `openvpn(myserver)` logs during failed attempts | Missing `verb` defaulted OpenVPN to `verb 1`, hiding uncompleted TLS handshake packets. | Added `verb 3` and `explicit-exit-notify 1` to `myserver.conf`. |

---

## 3. Essential OpenWrt Command Cheat Sheet

```sh
# Interfaces & Routing
ip -4 addr                              # Show all IPv4 addresses
ip route show                           # Show main routing table
ip rule show                            # Show policy routing rules
ip route get 1.1.1.1                    # Check exact route for a destination

# Firewall (fw4 / nftables)
nft list chain inet fw4 input_wan       # Show WAN input rules + counters
nft list chain inet fw4 forward         # Show forwarding rules
nft list chain inet fw4 srcnat          # Show masquerade rules
/etc/init.d/firewall reload             # Reload firewall safely

# Services & Logs
logread -f                              # Stream live system logs
logread -e openvpn | tail -n 50         # Recent OpenVPN logs
logread -e pbr | tail -n 30             # Recent PBR logs
/etc/init.d/openvpn restart myserver    # Restart only myserver
/etc/init.d/pbr status                  # Check PBR status
```

---

**Next Lesson:** [Lesson 008: Hands-On Exercises & Solutions](../008_Exercises_and_Solutions/008_Exercises_and_Solutions_English.md)
