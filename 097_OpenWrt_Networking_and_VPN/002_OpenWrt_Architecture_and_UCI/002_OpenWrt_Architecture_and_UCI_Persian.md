<div dir="rtl">

# درس ۰۰۲: معماری داخلی OpenWrt، سیستم UCI، `netifd` و DSA

> 🌐 **نسخه انگلیسی:** [002_OpenWrt_Architecture_and_UCI_English.md](002_OpenWrt_Architecture_and_UCI_English.md) | 🏠 **فهرست اصلی:** [README_Persian.md](../README_Persian.md)

OpenWrt یک توزیع کامل، ماژولار و سبک لینوکس برای تجهیزات شبکه است. شناخت اجزای داخلی آن باعث می‌شود دیگر بین پنل وب (LuCI) و خط فرمان (SSH) سردرگم نشوید.

---

## ۱. سیستم یکپارچه تنظیمات (`UCI`)

در OpenWrt تمام تنظیمات اصلی در پوشه `/etc/config/` ذخیره می‌شوند و هم پنل LuCI و هم دستور `uci` دقیقاً همین فایل‌ها را ویرایش می‌کنند:

| فایل در `/etc/config/` | مسئولیت |
| :--- | :--- |
| `network` | پورت‌ها، بریج `br-lan`، آدرس‌های WAN/LAN/Guest و اینترفیس‌های VPN |
| `wireless` | تنظیمات رادیوهای Wi-Fi (2.4GHz / 5GHz)، رمزنگاری و SSID مهمان |
| `firewall` | قوانین فایروال `fw4`/`nftables` (زون‌ها، فورواردینگ و قوانین ورودی) |
| `dhcp` | تنظیمات `dnsmasq` (توزیع IP، رزرو Static Lease و DNS) |
| `openvpn` | معرفی سرویس‌های OpenVPN و مسیر فایل کانفیگ آن‌ها |
| `pbr` | قوانین Policy-Based Routing |
| `system` | نام روتر، ساعت (NTP)، لاگ و تنظیمات پایه |
| `dropbear` | سرور SSH سبک OpenWrt |

### دستورات پرکاربرد `uci`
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
> **قاعده سه مرحله‌ای UCI:** ۱) `uci set` (تغییر در حافظه موقت) -> ۲) `uci commit` (ذخیره روی حافظه فلش) -> ۳) `reload/restart` سرویس (اعمال روی کرنل).

---

## ۲. اجزای کلیدی سیستم‌عامل OpenWrt

### الف) `netifd` و تفاوت Device با Interface
* **Device (لایه ۲):** دستگاه فیزیکی یا مجازی کرنل مانند `wan`، `lan1`، `br-lan`، `tun0`، `tun1`.
* **Interface (لایه ۳):** تعریف منطقی در `/etc/config/network` که پروتکل (`static`, `dhcp`, `pppoe`, `wireguard`, `none`) را روی یک Device سوار می‌کند.
* **تله مهم `proto='none'`:** وقتی یک سرویس بیرونی (مثل OpenVPN Server روی `tun1`) خودش دستگاه می‌سازد و به آن IP می‌دهد، تعریف کردن یک Interface با `proto='none'` روی آن باعث می‌شود `netifd` هنگام Reload آدرس IPv4 آن را پاک کند! برای OpenVPN Server (`tun1`) بهتر است هیچ Interface در `network` نسازید و `tun1` را مستقیم در فایروال اضافه کنید (درس ۰۰۳).

### ب) معماری سوئیچ DSA (Distributed Switch Architecture)
در روترهای جدید (از جمله ASUS RT-AX53U با MT7621)، هر پورت فیزیکی یک اینترفیس مستقل لینوکس است (`lan1`، `lan2`، `lan3` داخل `br-lan` و پورت `wan` جداگانه). این معماری استفاده از VLAN و Bridge را بسیار استانداردتر و شفاف‌تر کرده است.

### پ) `procd` و Hotplug
سرویس‌های `/etc/init.d/` توسط `procd` مدیریت می‌شوند و در صورت کرش کردن خودکار ری‌استارت می‌شوند:

```sh
# Manage OpenVPN instances individually without disrupting the other tunnel
/etc/init.d/openvpn restart myserver
/etc/init.d/openvpn restart mkclient
```

### ت) `dnsmasq` (DHCP + DNS)
هم سرور DHCP شبکه داخلی است (امکان ثبت **Static Lease** بر اساس MAC Address برای دستگاه‌هایی مثل تلویزیون یا سرور خانگی) و هم DNS Resolver محلی روتر.

---

## ۳. مدیریت پکیج‌ها (`apk` در 25.12+ و `opkg` در 24.10 و قبل‌تر)

```sh
# OpenWrt 25.12+ (apk)
apk update
apk add tcpdump luci-app-sqm

# OpenWrt 24.10 and earlier (opkg)
opkg update
opkg install tcpdump luci-app-sqm
```

> [!WARNING]
> **اشتباه رایج و خطرناک:** هرگز روی OpenWrt دستور آپگرید همه پکیج‌ها (`opkg upgrade` یا `apk upgrade`) را اجرا نکنید؛ ماژول‌های کرنل (`kmod-*`) به نسخه دقیق فریم‌ور وابسته‌اند و آپگرید تکی می‌تواند سیستم را ناپایدار یا حافظه Overlay را پر کند. برای ارتقا همیشه از **Sysupgrade** استفاده کنید.

---

## ۴. بررسی منابع و بکاپ‌گیری ایمن

پیش از هر تغییر یا نصب پکیج جدید، حافظه فلش و رم را چک کنید و بکاپ بگیرید (یا از اسکریپت [`scripts/002_backup_openwrt.sh`](../scripts/002_backup_openwrt.sh) استفاده کنید):

```sh
# Check free flash storage (overlay) and RAM
df -h /overlay
free -m

# Create a full OpenWrt configuration backup archive
sysupgrade -b /tmp/openwrt-backup.tar.gz
```

---

**درس بعدی:** [درس ۰۰۳: فایروال `fw4` و `nftables`](../003_Firewall_fw4_and_nftables/003_Firewall_fw4_and_nftables_Persian.md)

</div>
