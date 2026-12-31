<div dir="rtl">

# درس ۰۰۸: تمرین‌های عملی و پاسخ کامل

> 🌐 **نسخه انگلیسی:** [008_Exercises_and_Solutions_English.md](008_Exercises_and_Solutions_English.md) | 🏠 **فهرست اصلی:** [README_Persian.md](../README_Persian.md)

این ۵ تمرین عملی طراحی شده‌اند تا مطمئن شوید تمام مفاهیم شبکه، UCI، `fw4`، OpenVPN و PBR را به صورت واقعی یاد گرفته‌اید. پیش از دیدن پاسخ، ابتدا خودتان راه‌حل را بنویسید.

---

## تمرین ۱: تحلیل جدول مسیریابی (Routing Table)
**سوال:** در جدول مسیریابی زیر، یک بسته با مقصد `10.8.0.2` و یک بسته با مقصد `8.8.8.8` و یک بسته با مقصد `5.160.23.110` دقیقاً از کدام اینترفیس خارج می‌شوند؟ چرا؟

```text
0.0.0.0/1 via 10.10.11.1 dev tun0
default via 192.168.1.1 dev wan
5.160.23.110 via 192.168.1.1 dev wan
10.8.0.0/24 dev tun1 scope link src 10.8.0.1
128.0.0.0/1 via 10.10.11.1 dev tun0
```

<details>
<summary>پاسخ تمرین ۱</summary>

1. **`10.8.0.2`** -> از **`tun1`** خارج می‌شود (تطابق با `/24` که از `/1` دقیق‌تر است).
2. **`8.8.8.8`** -> از **`tun0`** خارج می‌شود (تطابق با `0.0.0.0/1` که از `default` یعنی `/0` دقیق‌تر است).
3. **`5.160.23.110`** -> از **`wan`** خارج می‌شود (تطابق دقیق `/32` برای جلوگیری از حلقه افتادن تونل کلاینت داخل خودش).

</details>

---

## تمرین ۲: پیدا کردن اشتباه در یک قانون فایروال LuCI
**سوال:** کاربری قانون زیر را برای باز کردن OpenVPN Server نوشته است اما هیچ پکتی از بیرون پذیرفته نمی‌شود. **دو اشتباه** این قانون چیست؟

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
<summary>پاسخ تمرین ۲</summary>

1. **`option dest 'lan'` اشتباه است:** این گزینه قانون را تبدیل به `FORWARD` به شبکه LAN می‌کند، در حالی که OpenVPN Server روی **خود روتر** اجرا می‌شود (`INPUT`). برای `INPUT` باید `dest` حذف شود.
2. **`option src_port '1194'` اشتباه است:** پورت مبدا گوشی تصادفی است و فقط پورت **مقصد** `1194` است؛ بنابراین باید `option dest_port '1194'` باشد.

</details>

---

## تمرین ۳: استثنا کردن یک دستگاه LAN از VPN Client با PBR
**سوال:** می‌خواهید کنسول بازی با مک‌آدرس `AA:BB:CC:11:22:33` همیشه IP ثابت `192.168.50.40` بگیرد و ترافیک آن بدون VPN مستقیم از `wan` خارج شود. دستورات کامل UCI را بنویسید.

<details>
<summary>پاسخ تمرین ۳</summary>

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

## تمرین ۴: ساخت کلاینت دوم (لپ‌تاپ) برای OpenVPN Server
**سوال:** الان فایل `phone.ovpn` دارید. چطور یک فایل مستقل و امن `laptop.ovpn` بسازید که هم‌زمان با گوشی به `myserver` وصل شود بدون اینکه همدیگر را قطع کنند؟

<details>
<summary>پاسخ تمرین ۴</summary>

هر دستگاه باید گواهی (CN) و کلید `tls-crypt-v2` اختصاصی خودش را داشته باشد (چون اگر دو دستگاه با یک CN وصل شوند، سرور دومی را جایگزین اولی می‌کند):

```sh
PUBLIC_HOST=78.38.59.121 PUBLIC_PORT=45324 CLIENT_NAME=laptop sh /tmp/003_setup_easyrsa_ovpn.sh
```

سپس فایل `/tmp/laptop.ovpn` را با `scp` منتقل و روی لپ‌تاپ ایمپورت کنید.

</details>

---

## تمرین ۵: عیب‌یابی سناریوی «وصل می‌شود ولی هیچ سایتی باز نمی‌شود»
**سوال:** گوشی روی سیم‌کارت به OpenVPN Server متصل می‌شود (`Connected`، آدرس `10.8.0.2`)، پینگ `10.8.0.1` جواب می‌دهد، اما پینگ `1.1.1.1` تایم‌اوت می‌دهد. ۳ موردی که باید فوراً چک کنید کدام‌ها هستند؟

<details>
<summary>پاسخ تمرین ۵</summary>

1. بررسی کنید `tun1` در زنجیره `forward_lan` فایروال باشد:
   ```sh
   nft list chain inet fw4 forward
   ```
2. بررسی کنید `masquerade` روی زون `wan` (`wan` و `tun0`) فعال باشد:
   ```sh
   nft list chain inet fw4 srcnat
   nft list chain inet fw4 srcnat_wan
   ```
3. بررسی کنید `ip_forward = 1` باشد و مسیر پیش‌فرض `tun0` یا `wan` در جدول `main` سالم و متصل به اینترنت باشد:
   ```sh
   sysctl net.ipv4.ip_forward
   ip route get 1.1.1.1
   ```

</details>

</div>
