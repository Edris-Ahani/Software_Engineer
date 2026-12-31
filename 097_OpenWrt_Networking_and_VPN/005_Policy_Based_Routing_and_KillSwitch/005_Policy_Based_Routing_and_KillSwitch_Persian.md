<div dir="rtl">

# درس ۰۰۵: مسیریابی مبتنی بر سیاست (`pbr`) و پیاده‌سازی Kill-Switch

> 🌐 **نسخه انگلیسی:** [005_Policy_Based_Routing_and_KillSwitch_English.md](005_Policy_Based_Routing_and_KillSwitch_English.md) | 🏠 **فهرست اصلی:** [README_Persian.md](../README_Persian.md)

وقتی VPN Client روی روتر فعال است، تمام ترافیک به صورت پیش‌فرض از `tun0` خارج می‌شود. سرویس **`pbr` (Policy-Based Routing)** این امکان را می‌دهد که برای هر سرویس، دستگاه، پورت یا دامنه دقیقاً مشخص کنید از `wan` (اینترنت مستقیم) خارج شود یا از `vpnclient` (`tun0`).

---

## ۱. سازوکار داخلی `pbr` در حالت `fw4 nft`

سرویس `pbr` دو ساختار در کرنل می‌سازد:
1. **جداول مسیریابی جداگانه برای هر گیت‌وی:**
   * `pbr_wan`: `default via 192.168.1.1 dev wan`
   * `pbr_vpnclient`: `default via 10.10.11.1 dev tun0`
2. **قوانین `nftables` در `/usr/share/nftables.d/ruleset-post/30-pbr.nft` + قوانین `ip rule`:**
   * `0x00010000` (`65536`) -> هدایت به جدول `pbr_wan`
   * `0x00020000` (`131072`) -> هدایت به جدول `pbr_vpnclient`

```mermaid
flowchart LR
    Pkt["Packet"] --> Chain{"Which Chain?"}
    Chain -->|"From LAN device (PC/TV/Phone)"| Pre["pbr_prerouting"]
    Chain -->|"From Router daemon (OpenVPN Server)"| Out["pbr_output"]
    Pre -->|"Matches WAN rule -> mark 0x10000"| WanTbl["ip rule -> table pbr_wan -> WAN"]
    Pre -->|"Default / VPN rule"| VpnTbl["table main / pbr_vpnclient -> tun0"]
    Out -->|"udp sport 1194 or socket mark 65536"| WanTbl
```

---

## ۲. چرا `OVPN-Server-Out` به تنهایی کافی نبود و ترکیب آن با `mark 65536` مشکل را حل کرد؟

در کرنل لینوکس، برای بسته‌های خروجی از خود روتر (`output`):
1. ابتدا کرنل پیش از اجرای `mangle_output` (`pbr_output`) یک جست‌وجوی مسیر اولیه در جدول `main` انجام می‌دهد تا **Source IP** بسته را تعیین کند.
2. اگر سوکت OpenVPN بدون `mark 65536` و بدون `multihome` باشد، برای IP عمومی سیم‌کارت مسیر `0.0.0.0/1 dev tun0` پیدا می‌شود و Source IP اشتباهاً `10.10.11.32` انتخاب می‌گردد!
3. بعد `pbr_output` بسته را به `wan` می‌فرستد، ولی Conntrack اتصال را نمی‌شناسد و `masquerade` پورت `1194` را به یک پورت تصادفی تغییر می‌دهد.
4. **راه‌حل قطعی:** ترکیب `mark 65536` + `multihome` در `server.conf` همراه با قانون `OVPN-Server-Out` در PBR، باعث می‌شود هم کنترل و هم دیتای کرنل (`ovpn-dco`) از اولین لحظه با `192.168.1.2:1194` از `wan` خارج شوند.

---

## ۳. سناریوهای پرکاربرد تقسیم ترافیک (Split-Tunneling)

قالب آماده در [`configs/006_uci_pbr.example`](../configs/006_uci_pbr.example) موجود است:

### الف) خروج یک دستگاه خاص (تلویزیون/کنسول بازی) مستقیم از WAN
1. ابتدا در **Network -> DHCP and DNS -> Static Leases** یک IP ثابت (مثلاً `192.168.50.30`) به مک‌آدرس دستگاه بدهید.
2. قانون PBR در زنجیره `prerouting` ثبت کنید:

```sh
uci add pbr policy
uci set pbr.@policy[-1].name='SmartTV-Direct-WAN'
uci set pbr.@policy[-1].chain='prerouting'
uci set pbr.@policy[-1].src_addr='192.168.50.30'
uci set pbr.@policy[-1].interface='wan'
uci set pbr.@policy[-1].enabled='1'
uci commit pbr
/etc/init.d/pbr restart
```

### ب) خروج کل یک ساب‌نت (مثلاً شبکه مهمان `192.168.60.0/24`) از WAN
کافی است `src_addr` را روی `192.168.60.0/24` و `interface` را روی `wan` قرار دهید.

### پ) خروج سایت‌های بانکی/ایرانی بر اساس دامنه (Domain-Based Routing)
برای پشتیبانی از مسیریابی دامنه‌محور (`dnsmasq.nftset`)، نسخه کامل **`dnsmasq-full`** مورد نیاز است (در صورت استفاده از `dnsmasq` سبک پیش‌فرض، PBR هشدار `dnsmasq.nftset is not supported` می‌دهد).

> [!CAUTION]
> هنگام جایگزینی `dnsmasq` با `dnsmasq-full`، مراقب باشید DNS روتر موقتاً قطع نشود؛ قبل از حذف `dnsmasq` یا بسته را دانلود کنید یا در یک دستور اتمی جایگزین کنید.

---

## ۴. ساخت Kill-Switch برای جلوگیری از نشت IP هنگام قطع VPN

اگر `mkclient` (`tun0`) قطع شود، ترافیک به صورت خودکار به مسیر `default via 192.168.1.1 dev wan` برمی‌گردد. برای جلوگیری از نشت IP:

### روش ۱: Kill-Switch سراسری (برای کل شبکه خانه)
1. یک زون جداگانه به نام `vpn` بسازید (`network='vpnclient'`، `masq='1'`، `mtu_fix='1'`).
2. فوروارد `lan -> wan` را حذف کنید و فقط فوروارد `lan -> vpn` نگه دارید.
3. در این حالت ترافیک LAN فقط از `tun0` اجازه عبور دارد، ولی خود روتر (`output`) همچنان می‌تواند به سرور VPN و کلاینت‌های `myserver` وصل شود.

### روش ۲: Kill-Switch انتخابی (فقط برای یک دستگاه حساس)
اگر می‌خواهید بعضی دستگاه‌ها همچنان از PBR روی `wan` استفاده کنند ولی یک سیستم خاص (مثلاً `192.168.50.50`) هرگز بدون VPN به اینترنت نرود، یک قانون `REJECT` روی خروجی `wan` برای آن IP در `/etc/config/firewall` بگذارید (نمونه در [`configs/005_uci_firewall.example`](../configs/005_uci_firewall.example)). برای تست عملی Kill-Switch و نبود نشت IP می‌توانید از اسکریپت [`scripts/005_check_killswitch_and_leak.sh`](../scripts/005_check_killswitch_and_leak.sh) استفاده کنید.

---

**درس بعدی:** [درس ۰۰۶: تمام قابلیت‌های کاربردی و پیشرفته OpenWrt](../006_Advanced_OpenWrt_Capabilities/006_Advanced_OpenWrt_Capabilities_Persian.md)

</div>
