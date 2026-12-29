<div dir="rtl">

# راهنمای اجرا، عملیات و عیب‌یابی (`095_Ubuntu_Production_Server_and_Coolify`)

[نسخه انگلیسی](RUNNING_English.md) · [معرفی مبحث](README_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md)

این راهنما نحوه انتقال بدون کپی و پیست اسکریپت‌ها به سرور خام Ubuntu 22.04 / 24.04 LTS، تنظیم فایل `server.env`، اجرای خودکار، تغییر بدون قطعی پورت SSH، خواندن گزارش نهایی ترمینال و قفل‌گذاری پورت‌ها پس از اتصال دامنه HTTPS در Coolify را توضیح می‌دهد.

---

## ۱. پیش‌نیازهای سرور اوبونتو

- **سیستم‌عامل:** سرور تمیز **Ubuntu 22.04 LTS** یا **Ubuntu 24.04 LTS** (۶۴ بیتی `x86_64` یا `aarch64`).
- **حداقل منابع سخت‌افزاری (طبق مستندات رسمی Coolify):** ۲ هسته CPU، ۲ گیگابایت رم و حداقل ۱۰ گیگابایت فضای دیسک آزاد (برای محیط Production حداقل ۳۰ گیگابایت توصیه می‌شود).
- **دسترسی:** دسترسی SSH با کاربر `root` یا `sudo`. توصیه می‌شود کلید عمومی SSH خود را از قبل روی سرور گذاشته باشید یا در `ADMIN_SSH_PUBLIC_KEY` قرار دهید.

---

## ۲. انتقال پوشه به سرور (بدون کپی و پیست مداوم)

### روش اول: ارسال مستقیم پوشه با `scp` از سیستم خودتان

```bash
scp -r 095_Ubuntu_Production_Server_and_Coolify root@<SERVER_IP>:/root/server-setup
ssh root@<SERVER_IP>
cd /root/server-setup
```

### روش دوم: کلون مستقیم روی سرور با `git`

```bash
git clone <YOUR_REPO_URL> /root/handbook
cd /root/handbook/095_Ubuntu_Production_Server_and_Coolify
```

*(نکته: تمام فایل‌های `.sh` این پوشه با فرمت Unix LF ذخیره شده‌اند تا بدون هیچ خطای `\r` مستقیماً روی اوبونتو اجرا شوند.)*

---

## ۳. تنظیم فایل `config/server.env`

ابتدا فایل تنظیمات را از روی فایل نمونه بسازید:

```bash
cp config/server.env.example config/server.env
nano config/server.env
```

متغیرهای کلیدی:

| متغیر | مقدار پیش‌فرض | توضیح |
| :--- | :---: | :--- |
| `ADMIN_USER` | `deploy` | نام کاربر مدیریتی غیرروت با دسترسی `sudo` و `docker` |
| `ADMIN_SSH_PUBLIC_KEY` | `""` | کلید عمومی SSH برای نصب روی هر دو کاربر `ADMIN_USER` و `root` (اگر VPS کلید را قبلاً گذاشته، خالی بگذارید) |
| `CURRENT_SSH_PORT` | `22` | پورت فعلی SSH قبل از شروع نصب |
| `NEW_SSH_PORT` | `2222` | پورت جدید SSH که **پس از نصب Coolify** بدون قطع شدن ارتباط اعمال می‌شود |
| `SSH_CLOSE_OLD_PORT_IN_UFW` | `false` | با `false` قانون پورت قدیم در UFW تا زمانی که لاگین جدید و Coolify را تست کنید باز می‌ماند؛ با `true` فوراً حذف می‌شود (بدون قطع شدن نشست فعال فعلی) |
| `SWAP_SIZE_GB` | `2` | حجم فایل Swap بر حسب گیگابایت (`0` برای صرف‌نظر کردن) |
| `TIMEZONE` | `UTC` | منطقه زمانی سرور (مثلاً `UTC` یا `Asia/Tehran`) |
| `INSTALL_COOLIFY` | `true` | در صورت `false` فقط امن‌سازی اوبونتو و Docker انجام می‌شود |

> **اولویت متغیرهای خط فرمان:** هر متغیری که مستقیم در دستور اجرا بدهید بر `config/server.env` اولویت دارد:
> ```bash
> sudo NEW_SSH_PORT=2422 bash bootstrap.sh
> # Or using the flag:
> sudo bash bootstrap.sh --ssh-port 2422
> ```

---

## ۴. پیش‌نمایش امن (`--dry-run`) و اجرای تمام‌اتوماتیک

### گام ۱: پیش‌نمایش بدون اعمال هیچ تغییری

```bash
bash bootstrap.sh --dry-run
```

### گام ۲: اجرای کامل و خودکار

```bash
sudo bash bootstrap.sh
```

### گزینه‌های کاربردی `bootstrap.sh`

```bash
# Run only specific steps (e.g., SSH port migration)
sudo NEW_SSH_PORT=2422 bash bootstrap.sh --only 010

# Skip Swap creation and Coolify installation
sudo bash bootstrap.sh --skip 003,009

# Stop immediately on the first failed step
sudo bash bootstrap.sh --stop-on-error
```

---

## ۵. تفسیر گزارش کامل نهایی در ترمینال

در پایان اجرای `bootstrap.sh`، یک جدول رنگی جامع در ترمینال نمایش داده می‌شود:

- **`PASS` (سبز):** مرحله با موفقیت کامل انجام و تایید شده است.
- **`WARN` (زرد):** مرحله انجام شده اما نیازمند توجه یا یک اقدام تکمیلی از سمت شماست (مثلاً نبود کلید SSH و باز نگه داشتن ورود پسورد برای جلوگیری از قفل شدن، یا یادآوری تغییر پورت SSH سرور `localhost` در پنل Coolify پس از مرحله `010`).
- **`SKIP` (خاکستری):** مرحله به صورت عمدی رد شده است (به دلیل تنظیمات، `--skip` یا از قبل نصب بودن سرویس).
- **`FAIL` (قرمز):** مرحله با خطا مواجه شده؛ علت خلاصه آن در بخش `[ACTION REQUIRED — FAILED MODULES]` نمایش داده می‌شود و خروجی کامل در فایل `/var/log/ubuntu-coolify-setup-<timestamp>.log` ثبت شده است.

---

## ۶. اقدامات ضروری پس از تغییر پورت SSH (بسیار مهم)

اگر `NEW_SSH_PORT` را به پورتی غیر از `CURRENT_SSH_PORT` تغییر داده‌اید:

۱. **ترمینال فعلی خود را نبندید** (ارتباط فعلی شما همچنان برقرار است).
۲. یک **ترمینال جدید** باز کنید و اتصال با پورت جدید را تست کنید:
   ```bash
   ssh -p 2222 deploy@<SERVER_IP>
   ```
۳. داشبورد Coolify را در آدرس `http://<SERVER_IP>:8000` باز کرده و حساب ادمین اولیه را بسازید.
۴. پورت جدید SSH را به خود Coolify معرفی کنید:
   - وارد **Servers** -> **localhost** -> تب **General** شوید.
   - مقدار **SSH Port** را از `22` به `2222` (همان `NEW_SSH_PORT`) تغییر دهید.
   - روی **Save** و سپس **Validate Server** کلیک کنید.
۵. پس از تنظیم دامنه HTTPS برای پنل Coolify (مثلاً `https://coolify.yourdomain.com`) و اطمینان از باز شدن روی پورت `443`، اسکریپت قفل‌گذاری نهایی را اجرا کنید:
   ```bash
   sudo bash scripts/012_lockdown_after_domain.sh --close-old-ssh
   ```
   این دستور پورت‌های مستقیم `8000`، `6001`، `6002` و پورت قدیم SSH `22/tcp` را در UFW می‌بندد تا فقط `<NEW_SSH_PORT>`، `80` و `443` باز بمانند.

---

## ۷. تغییر مجدد پورت SSH در آینده (اجرای مستقل)

در هر زمان می‌توانید فقط اسکریپت تغییر پورت را به تنهایی اجرا کنید:

```bash
sudo CURRENT_SSH_PORT=2222 NEW_SSH_PORT=2525 bash scripts/010_change_ssh_port.sh
```

---

## ۸. اجرای تست‌های اعتبارسنجی محلی (روی ویندوز/لینوکس/مک)

پیش از انتقال به سرور می‌توانید تست‌های خودکار ساختار، LF بودن خطوط، محافظ‌های امنیتی و `--dry-run` را اجرا کنید:

```bat
cmd /c py -3.12 -m unittest discover -s tests -v
```

</div>
