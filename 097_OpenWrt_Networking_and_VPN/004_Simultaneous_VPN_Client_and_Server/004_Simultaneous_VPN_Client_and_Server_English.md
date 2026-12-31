# Lesson 004: Simultaneous OpenVPN Client & Server (+ WireGuard)

> 🌐 **Persian edition:** [004_Simultaneous_VPN_Client_and_Server_Persian.md](004_Simultaneous_VPN_Client_and_Server_Persian.md) | 🏠 **Main Index:** [README_English.md](../README_English.md)

Running an **OpenVPN Client** (routing your home LAN through `tun0`) and an **OpenVPN Server** (allowing remote cellular access back into your home via `tun1`) on the same OpenWrt router requires clean separation of devices, subnets, and egress routing marks.

---

## 1. Key Modern OpenVPN 2.6 / 2.7+ Directives

| Directive / Term | Purpose & Why It Matters |
| :--- | :--- |
| **`ovpn-dco` (Data Channel Offload)** | Linux kernel module (`ovpn`) that offloads tunnel encryption and forwarding into kernel space, drastically increasing throughput and lowering router CPU usage. |
| **`dev tun0` & `dev tun1`** | Explicitly pins client to `tun0` and server to `tun1` so startup order never swaps interfaces. |
| **`topology subnet`** | Modern IP allocation model (`10.8.0.1` for server, `10.8.0.2+` for clients). |
| **`dh none`** | With Elliptic Curve (ECDSA) certificates, legacy slow Diffie-Hellman parameters (`dh2048.pem`) are unnecessary. |
| **`tls-crypt-v2`** | Encrypts and authenticates the entire TLS control channel using per-client keys, defeating port scanners and obscuring the OpenVPN handshake. |
| **`multihome`** | Essential for UDP servers on multi-homed routers; uses `IP_PKTINFO` so replies always originate from the exact WAN IP (`192.168.1.2`) that received the packet. |
| **`mark 65536`** | Hex `0x00010000` (identical to PBR's `pbr_wan` fwmark). Tags the OpenVPN UDP socket directly so both userspace handshakes and kernel `ovpn-dco` data packets route via `wan` from the first lookup. |
| **`push "redirect-gateway def1 bypass-dhcp"`** | Routes all remote client internet traffic through the home router (and out `tun0`). |
| **`explicit-exit-notify 1`** | Cleanly signals disconnects on UDP (must be removed if switching to TCP). |
| **`verb 3`** | Logs TLS handshake attempts and errors clearly in `logread`. |

---

## 2. Configuring OpenVPN Client (`mkclient` on `tun0`)

1. Place your upstream VPN provider profile at `/etc/openvpn/mkclient.ovpn` (reference template: [`configs/002_openvpn_client.ovpn`](../configs/002_openvpn_client.ovpn)).
2. If using username/password auth, store credentials in `/etc/openvpn/mkclient.auth` with `chmod 600`.
3. Register the UCI instance and create `vpnclient` so PBR monitors `tun0`:

```sh
uci set openvpn.mkclient='openvpn'
uci set openvpn.mkclient.config='/etc/openvpn/mkclient.ovpn'
uci set openvpn.mkclient.enabled='1'
uci commit openvpn

uci set network.vpnclient='interface'
uci set network.vpnclient.proto='none'
uci set network.vpnclient.device='tun0'
uci commit network

uci add_list firewall.@zone[1].network='vpnclient'
uci commit firewall
```

---

## 3. Configuring OpenVPN Server (`myserver` on `tun1`)

1. **Generate PKI, certificates, and `tls-crypt-v2` keys:** Run [`scripts/003_setup_easyrsa_ovpn.sh`](../scripts/003_setup_easyrsa_ovpn.sh) to automate Easy-RSA setup and build an inline `phone.ovpn`.
2. **Server config (`/etc/openvpn/myserver.conf`):** Use [`configs/001_openvpn_server.conf`](../configs/001_openvpn_server.conf).
3. **Register in UCI and bind `tun1` directly in `fw4`:**

```sh
uci set openvpn.myserver='openvpn'
uci set openvpn.myserver.config='/etc/openvpn/myserver.conf'
uci set openvpn.myserver.enabled='1'
uci commit openvpn

# Bind tun1 directly to lan zone (do NOT define network.vpnserver with proto='none')
uci add_list firewall.@zone[0].device='tun1'
uci commit firewall

/etc/init.d/firewall reload
/etc/init.d/openvpn restart myserver
```

4. **Upstream ISP Modem Setup (Double NAT):**
   * Create a **DHCP Reservation** on the ISP modem pinning the OpenWrt WAN MAC to `192.168.1.2`.
   * Create a **Port Forward**: External Port `45324` -> Internal Port `1194` on `192.168.1.2` (`UDP` or `Both`).

---

## 4. Falling Back to TCP When Carriers Block UDP

If your mobile operator drops high-port UDP, switch these 4 items to `TCP` (e.g., external port `443` or `8443`):
1. `/etc/openvpn/myserver.conf`: Change `proto udp` to `proto tcp-server` and remove `explicit-exit-notify 1`.
2. Mobile profile (`phone.ovpn`): Change `proto udp` to `proto tcp-client` and update the `remote` port.
3. Firewall (`Allow-OpenVPN`) and PBR (`OVPN-Server-Out`): Change protocol from `udp` to `tcp`.
4. Upstream modem Port Forwarding: Set protocol to `TCP` (or `Both`).

---

## 5. Modern Alternative: Comparing with WireGuard

| Criterion | OpenVPN (with `ovpn-dco`) | WireGuard |
| :--- | :--- | :--- |
| **Speed & Mobile Battery** | Very good (with DCO) | Excellent (instant Wi-Fi/cellular roaming) |
| **TCP Support** | Yes (crucial on UDP-restricted cellular networks) | No (UDP only) |
| **Key Management** | PKI certificates (Easy-RSA) | Minimalist public/private key pairs |
| **PBR Compatibility** | `mark 65536` + `multihome` | Native UCI `option fwmark '0x10000'` |

See [`scripts/004_setup_wireguard_server.sh`](../scripts/004_setup_wireguard_server.sh) for a turnkey WireGuard server setup compatible with PBR.

---

**Next Lesson:** [Lesson 005: Policy-Based Routing (`pbr`) & Kill-Switch](../005_Policy_Based_Routing_and_KillSwitch/005_Policy_Based_Routing_and_KillSwitch_English.md)
