# Lesson 008: Hands-On Exercises & Solutions

> 🌐 **Persian edition:** [008_Exercises_and_Solutions_Persian.md](008_Exercises_and_Solutions_Persian.md) | 🏠 **Main Index:** [README_English.md](../README_English.md)

Complete these 5 practical exercises to test your mastery of Linux routing, UCI, `fw4`, OpenVPN, and PBR. Write your own answer before expanding each solution.

---

## Exercise 1: Tracing the Routing Table
**Prompt:** Given the routing table below, which egress interface will packets destined for `10.8.0.2`, `8.8.8.8`, and `5.160.23.110` take, and why?

```text
0.0.0.0/1 via 10.10.11.1 dev tun0
default via 192.168.1.1 dev wan
5.160.23.110 via 192.168.1.1 dev wan
10.8.0.0/24 dev tun1 scope link src 10.8.0.1
128.0.0.0/1 via 10.10.11.1 dev tun0
```

<details>
<summary>Solution 1</summary>

1. **`10.8.0.2`** -> exits **`tun1`** (`/24` beats `/1` by Longest Prefix Match).
2. **`8.8.8.8`** -> exits **`tun0`** (`0.0.0.0/1` beats `default` `/0`).
3. **`5.160.23.110`** -> exits **`wan`** (exact `/32` host route prevents tunnel recursion).

</details>

---

## Exercise 2: Spot the Two Firewall Bugs
**Prompt:** Someone created the following rule to open OpenVPN Server on OpenWrt, yet external packets are rejected. Find the **two bugs**:

```uci
config rule
	option name 'Allow-OpenVPN-Broken'
	option src 'wan'
	option dest 'lan'
	option proto 'udp'
	option src_port '1194'
	option target 'ACCEPT'
```

<details>
<summary>Solution 2</summary>

1. **`option dest 'lan'` is wrong:** Setting `dest` turns the rule into a `FORWARD` rule instead of router `INPUT`. Omit `dest` when targeting a daemon running on the router.
2. **`option src_port '1194'` is wrong:** The mobile client uses a random ephemeral source port; the server listens on **destination** port `1194`. Change it to `option dest_port '1194'`.

</details>

---

## Exercise 3: Bypass VPN Client for One LAN Device via PBR
**Prompt:** Give a gaming console (`MAC AA:BB:CC:11:22:33`) a fixed IP `192.168.50.40` and route all its traffic directly over `wan` instead of `tun0`. Write the exact UCI commands.

<details>
<summary>Solution 3</summary>

```sh
# 1. Assign a static DHCP lease to the gaming console
uci add dhcp host
uci set dhcp.@host[-1].name='GameConsole'
uci set dhcp.@host[-1].mac='AA:BB:CC:11:22:33'
uci set dhcp.@host[-1].ip='192.168.50.40'
uci commit dhcp
/etc/init.d/dnsmasq restart

# 2. Route 192.168.50.40 directly via WAN in PBR
uci add pbr policy
uci set pbr.@policy[-1].name='GameConsole-Direct-WAN'
uci set pbr.@policy[-1].chain='prerouting'
uci set pbr.@policy[-1].src_addr='192.168.50.40'
uci set pbr.@policy[-1].interface='wan'
uci set pbr.@policy[-1].enabled='1'
uci commit pbr
/etc/init.d/pbr restart
```

</details>

---

## Exercise 4: Adding a Second Client (`laptop.ovpn`)
**Prompt:** You already have `phone.ovpn`. How do you generate a second profile `laptop.ovpn` so both devices can stay connected simultaneously without kicking each other off?

<details>
<summary>Solution 4</summary>

Each device needs its own unique certificate Common Name (CN) and `tls-crypt-v2` client key:

```sh
PUBLIC_HOST=78.38.59.121 PUBLIC_PORT=45324 CLIENT_NAME=laptop sh /tmp/003_setup_easyrsa_ovpn.sh
```

Copy `/tmp/laptop.ovpn` off the router via `scp` and import it into OpenVPN Connect on your laptop.

</details>

---

## Exercise 5: Debugging "Connected, Ping to `10.8.0.1` Works, Ping to `1.1.1.1` Fails"
**Prompt:** A cellular client connects to OpenVPN Server (`10.8.0.2`), can ping `10.8.0.1`, but cannot ping `1.1.1.1`. Name the 3 checks to run immediately.

<details>
<summary>Solution 5</summary>

1. Verify `tun1` is included in `forward_lan`:
   ```sh
   nft list chain inet fw4 forward
   ```
2. Verify `masquerade` is enabled on `wan` (`wan` and `tun0`):
   ```sh
   nft list chain inet fw4 srcnat
   nft list chain inet fw4 srcnat_wan
   ```
3. Verify IPv4 forwarding is enabled and the router itself has a healthy route to `1.1.1.1`:
   ```sh
   sysctl net.ipv4.ip_forward
   ip route get 1.1.1.1
   ```

</details>
