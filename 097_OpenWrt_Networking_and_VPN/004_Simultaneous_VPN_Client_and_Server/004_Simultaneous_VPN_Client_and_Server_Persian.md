<div dir="rtl">

# درس ۰۰۴: اجرای هم‌زمان OpenVPN Client و Server روی یک روتر (+ WireGuard)

> 🌐 **نسخه انگلیسی:** [004_Simultaneous_VPN_Client_and_Server_English.md](004_Simultaneous_VPN_Client_and_Server_English.md) | 🏠 **فهرست اصلی:** [README_Persian.md](../README_Persian.md)

اجرای هم‌زمان **OpenVPN Client** (برای عبور کل ترافیک خانه از تونل `tun0`) و **OpenVPN Server** (برای اتصال از بیرون با اینترنت سیم‌کارت به شبکه خانه روی `tun1`) نیازمند تفکیک دقیق اینترفیس‌ها، زیرشبکه‌ها و مسیر برگشت پاسخ سرور است.

---

## ۱. اصطلاحات و گزینه‌های کلیدی OpenVPN 2.6 / 2.7+

| دستور / اصطلاح | نقش و دلیل استفاده |
| :--- | :--- |
| **`ovpn-dco` (Data Channel Offload)** | ماژول کرنل لینوکس (`ovpn`) که رمزنگاری و انتقال دیتای تونل را در کرنل انجام می‌دهد؛ سرعت را چند برابر و مصرف CPU روتر را به‌شدت کاهش می‌دهد. |
| **`dev tun0` و `dev tun1`** | جدا کردن صریح نام دستگاه کلاینت (`tun0`) از سرور (`tun1`) تا هیچ‌گاه با هم جابه‌جا نشوند. |
| **`topology subnet`** | آدرس‌دهی استاندارد مدرن (`10.8.0.1` سرور، `10.8.0.2` به بعد کلاینت‌ها). |
| **`dh none`** | با کلیدهای مدرن Elliptic Curve (ECDSA)، دیگر نیازی به پارامتر کند و سنگین Diffie-Hellman نیست. |
| **`tls-crypt-v2`** | رمزنگاری و احراز هویت کل Handshake کنترلی با کلید اختصاصی هر کلاینت (امنیت بالا، دفع اسکن و مخفی‌سازی الگوی اولیه). |
| **`multihome`** | حیاتی برای سرور UDP روی روتر چندگیت‌وی! با `IP_PKTINFO` تضمین می‌کند پاسخ هر بسته دقیقاً از همان IP مقصد ورودی (`192.168.1.2`) ارسال شود. |
| **`mark 65536`** | معادل هگز `0x00010000` (دقیقاً `fwmark` جدول `pbr_wan`). باعث می‌شود خود سوکت OpenVPN در Userspace و Kernel `ovpn-dco` از همان ابتدا از `wan` مسیریابی شود! |
| **`push "redirect-gateway def1 bypass-dhcp"`** | هدایت کل ترافیک اینترنت گوشی از طریق خانه (و سپس خروج از `tun0` به اینترنت آزاد). |
| **`explicit-exit-notify 1`** | اعلام فوری قطع اتصال کلاینت روی UDP (در صورت مهاجرت به TCP باید حذف شود). |
| **`verb 3`** | ثبت کامل تلاش‌های اتصال و خطاهای Handshake در `logread`. |

---

## ۲. پیکربندی OpenVPN Client (`mkclient` روی `tun0`)

1. فایل کانفیگ سرور VPN خود را در `/etc/openvpn/mkclient.ovpn` قرار دهید (قالب استاندارد: [`configs/002_openvpn_client.ovpn`](../configs/002_openvpn_client.ovpn)).
2. در صورت نیاز به احراز هویت نام کاربری/رمز عبور، آن را در `/etc/openvpn/mkclient.auth` با دسترسی `chmod 600` ذخیره کنید.
3. ثبت سرویس در UCI و تعریف `vpnclient` برای مانیتورینگ PBR:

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

## ۳. پیکربندی OpenVPN Server (`myserver` روی `tun1`)

1. **ساخت PKI، گواهی‌ها و کلید `tls-crypt-v2`:** اسکریپت خودکار [`scripts/003_setup_easyrsa_ovpn.sh`](../scripts/003_setup_easyrsa_ovpn.sh) تمام مراحل Easy-RSA و تولید فایل یکپارچه `phone.ovpn` را انجام می‌دهد.
2. **کانفیگ سرور (`/etc/openvpn/myserver.conf`):** از [`configs/001_openvpn_server.conf`](../configs/001_openvpn_server.conf) استفاده کنید.
3. **ثبت سرویس در UCI و بایند مستقیم `tun1` در فایروال:**

```sh
uci set openvpn.myserver='openvpn'
uci set openvpn.myserver.config='/etc/openvpn/myserver.conf'
uci set openvpn.myserver.enabled='1'
uci commit openvpn

# Bind tun1 directly to lan zone (never create network.vpnserver with proto='none')
uci add_list firewall.@zone[0].device='tun1'
uci commit firewall

/etc/init.d/firewall reload
/etc/init.d/openvpn restart myserver
```

4. **تنظیمات مودم اصلی (در سناریوی Double NAT):**
   * ثبت **DHCP Reservation** روی مودم برای مک‌آدرس WAN روتر OpenWrt روی `192.168.1.2`.
   * ثبت **Port Forwarding**: پورت بیرونی `45324` به پورت داخلی `1194` روی `192.168.1.2` با پروتکل `UDP` (یا `Both`).

---

## ۴. تغییر به TCP در صورت مسدود بودن UDP در شبکه سیم‌کارت

اگر اپراتور موبایل ترافیک UDP را Drop کند، این ۴ نقطه را به `TCP` (مثلاً پورت بیرونی `443` یا `8443`) تغییر دهید:
1. `/etc/openvpn/myserver.conf`: تغییر `proto udp` به `proto tcp-server` و حذف `explicit-exit-notify 1`.
2. فایل گوشی (`phone.ovpn`): تغییر `proto udp` به `proto tcp-client` و به‌روزرسانی پورت `remote`.
3. فایروال (`Allow-OpenVPN`) و PBR (`OVPN-Server-Out`): تغییر پروتکل از `udp` به `tcp`.
4. Port Forwarding مودم اصلی: تغییر به `TCP` (یا `Both`).

---

## ۵. مقایسه با WireGuard به عنوان جایگزین مدرن

| معیار | OpenVPN (با `ovpn-dco`) | WireGuard |
| :--- | :--- | :--- |
| **سرعت و مصرف باتری** | بسیار خوب (با DCO) | عالی (سبک‌ترین و سریع‌ترین سوییچ Wi-Fi/4G) |
| **پشتیبانی از TCP** | بله (حیاتی در شبکه‌های دارای محدودیت UDP) | خیر (فقط UDP) |
| **مدیریت کلیدها** | مبتنی بر PKI/گواهی (Easy-RSA) | بسیار ساده (جفت کلید عمومی/خصوصی) |
| **هم‌زیستی با PBR** | گزینه `mark 65536` + `multihome` | گزینه بومی `fwmark '0x10000'` در UCI |

برای راه‌اندازی سریع سرور WireGuard سازگار با PBR، اسکریپت آماده [`scripts/004_setup_wireguard_server.sh`](../scripts/004_setup_wireguard_server.sh) را ببینید.

---

**درس بعدی:** [درس ۰۰۵: Policy-Based Routing (`pbr`) و Kill-Switch](../005_Policy_Based_Routing_and_KillSwitch/005_Policy_Based_Routing_and_KillSwitch_Persian.md)

</div>
