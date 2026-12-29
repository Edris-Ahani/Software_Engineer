<div dir="rtl">

# راهنمای کامل و مرحله‌به‌مرحله اجرا، ساخت SSH Key و عملیات (`095_Ubuntu_Production_Server_and_Coolify`)

[نسخه انگلیسی](RUNNING_English.md) · [معرفی مبحث](README_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md)

برای راه‌اندازی اصولی یک سرور خام Ubuntu 22.04 / 24.04 LTS همراه با **Coolify**، **غیرفعال‌سازی کامل ورود با پسورد (فقط SSH Key)** و **تغییر بدون قطعی پورت SSH**، دقیقاً مراحل **۱ تا ۹** زیر را به ترتیب انجام دهید.

---

## گام ۱: ساخت کلید SSH روی سیستم شخصی خودتان (الزامی برای لاگین بدون پسورد)

اگر از قبل کلید `ed25519` دارید که می‌خواهید استفاده کنید، این مرحله را رد کنید.

روی **سیستم شخصی خودتان** (PowerShell / CMD ویندوز، یا Terminal در لینوکس و مک) دستور زیر را بزنید:

```bash
ssh-keygen -t ed25519 -C "prod-coolify-admin"
```

این دستور دو فایل می‌سازد:
- **کلید خصوصی (کاملاً محرمانه — هرگز آپلود نکنید):** `~/.ssh/id_ed25519` (در ویندوز: `C:\Users\<USER>\.ssh\id_ed25519`)
- **کلید عمومی (برای قرار دادن روی سرور):** `~/.ssh/id_ed25519.pub`

محتوای کلید عمومی را ببینید و کپی کنید (یک خط که با `ssh-ed25519 ...` شروع می‌شود):

```bash
# Linux / macOS / Git Bash
cat ~/.ssh/id_ed25519.pub
```

```bat
REM Windows Command Prompt (CMD)
type %USERPROFILE%\.ssh\id_ed25519.pub
```

---

## گام ۲: بررسی پیش‌نیازهای سرور اوبونتو

- **سیستم‌عامل:** سرور تمیز **Ubuntu 22.04 LTS** یا **Ubuntu 24.04 LTS** (`x86_64` یا `aarch64`).
- **حداقل سخت‌افزار (طبق مستندات رسمی Coolify):** ۲ هسته CPU، ۲ گیگابایت رم و حداقل ۱۰ گیگابایت فضای دیسک آزاد (برای محیط Production حداقل ۳۰ گیگابایت توصیه می‌شود).
- **دسترسی اولیه:** دسترسی SSH با `root` یا `sudo` (`ssh root@<SERVER_IP>`).

---

## گام ۳: انتقال پوشه به سرور (بدون کپی و پیست کردن اسکریپت‌ها)

### روش الف: ارسال مستقیم پوشه با `scp` از سیستم خودتان

```bash
scp -r 095_Ubuntu_Production_Server_and_Coolify root@<SERVER_IP>:/root/server-setup
ssh root@<SERVER_IP>
cd /root/server-setup
```

### روش ب: کلون مستقیم روی سرور با `git`

```bash
git clone <YOUR_REPO_URL> /root/handbook
cd /root/handbook/095_Ubuntu_Production_Server_and_Coolify
```

*(تمام فایل‌های `.sh` و `.env.example` با فرمت Unix LF ذخیره شده‌اند و بدون نیاز به `dos2unix` مستقیم روی اوبونتو اجرا می‌شوند.)*

---

## گام ۴: تنظیم فایل `config/server.env` (قرار دادن کلید SSH و پورت جدید)

ابتدا فایل تنظیمات را از روی فایل نمونه بسازید:

```bash
cp config/server.env.example config/server.env
nano config/server.env
```

مهم‌ترین متغیرهایی که باید بررسی کنید:

| متغیر | مقدار پیش‌فرض | توضیح |
| :--- | :---: | :--- |
| `ADMIN_USER` | `deploy` | نام کاربر مدیریتی غیرروت با دسترسی `sudo` و `docker` |
| `ADMIN_SSH_PUBLIC_KEY` | `""` | خط `ssh-ed25519 ...` کپی‌شده از گام ۱ را اینجا قرار دهید (به‌صورت خودکار برای **هر دو** کاربر `deploy` و `root` نصب می‌شود). اگر موقع خرید VPS کلید را در پنل هاستینگ اضافه کرده‌اید، می‌توانید خالی بگذارید؛ مرحله `005` کلیدهای `/root/.ssh/authorized_keys` را به‌صورت خودکار برای `deploy` هم کپی می‌کند! |
| `CURRENT_SSH_PORT` | `22` | پورت فعلی SSH پیش از اجرای نصب |
| `NEW_SSH_PORT` | `2222` | پورت جدید SSH که **پس از نصب Coolify** بدون قطع شدن ارتباط فعال می‌شود |
| `SSH_CLOSE_OLD_PORT_IN_UFW` | `false` | با `false` قانون پورت قدیم در UFW تا زمان تست لاگین جدید و هماهنگی Coolify باز می‌ماند؛ با `true` فوراً حذف می‌شود (ارتباط فعال فعلی قطع نمی‌شود) |
| `SWAP_SIZE_GB` | `2` | حجم Swap به گیگابایت (`0` برای غیرفعال کردن) |
| `TIMEZONE` | `UTC` | منطقه زمانی سرور (مثلاً `UTC` یا `Asia/Tehran`) |
| `INSTALL_COOLIFY` | `true` | اگر فقط امن‌سازی اوبونتو و Docker را می‌خواهید `false` بگذارید |

### سازوکار غیرفعال‌سازی ورود با پسورد و قفل ایمنی ضد Lockout

- مرحله `005` فایل `/etc/ssh/sshd_config.d/00-production-hardening.conf` را می‌سازد؛ پیشوند `00-` باعث می‌شود طبق قانون **First-Match-Wins** در OpenSSH، این تنظیمات بر فایل‌های ابری مانند `50-cloud-init.conf` (که گاهی `PasswordAuthentication yes` دارند) اولویت داشته باشد!
- مقادیر `PubkeyAuthentication yes`، `PermitRootLogin prohibit-password` (ضروری برای اتصال داخلی Coolify به `localhost`)، `PasswordAuthentication no` و `KbdInteractiveAuthentication no` اعمال و با دستور واقعی `sshd -T` تایید می‌شوند.
- **قفل ایمنی ضد قطع دسترسی:** اگر هیچ کلید عمومی معتبری نه در `ADMIN_SSH_PUBLIC_KEY`، نه در `/root/.ssh/authorized_keys` و نه در `/home/$ADMIN_USER/.ssh/authorized_keys` نباشد، اسکریپت **عمداً ورود با پسورد را نمی‌بندد** و هشدار `WARN` ثبت می‌کند تا قفل نشوید. هر زمان کلید را اضافه کردید فقط کافی است بزنید:
  ```bash
  sudo bash bootstrap.sh --only 005
  ```

---

## گام ۵: پیش‌نمایش امن (`--dry-run`) و اجرای خودکار

### ۵.۱ پیش‌نمایش بدون اعمال هیچ تغییر روی سرور

```bash
bash bootstrap.sh --dry-run
```

### ۵.۲ اجرای کامل و تمام‌اتوماتیک (فقط یک دستور)

```bash
sudo bash bootstrap.sh
```

یا تعیین مستقیم پورت جدید SSH در لحظه اجرا (مقدار خط فرمان همیشه بر `config/server.env` اولویت دارد):

```bash
sudo NEW_SSH_PORT=2244 bash bootstrap.sh
# Equivalent flag syntax:
sudo bash bootstrap.sh --ssh-port 2244
```

### فلگ‌های کاربردی `bootstrap.sh`

```bash
# Run only specific steps (e.g., SSH hardening or SSH port migration)
sudo bash bootstrap.sh --only 005
sudo NEW_SSH_PORT=2244 bash bootstrap.sh --only 010

# Skip specific steps (e.g., Swap and Coolify)
sudo bash bootstrap.sh --skip 003,009

# Stop immediately on first error instead of continuing and reporting all
sudo bash bootstrap.sh --stop-on-error
```

---

## گام ۶: بررسی گزارش نهایی کامل در ترمینال

در پایان اجرای `bootstrap.sh` یک جدول رنگی جامع چاپ می‌شود:

- **`PASS` (سبز):** مرحله با موفقیت انجام و تایید شده است.
- **`WARN` (زرد):** مرحله انجام شده اما نیازمند اقدام یا بررسی تکمیلی است (مثلاً یادآوری تغییر پورت SSH سرور `localhost` در Coolify پس از مرحله `010` یا نبود کلید SSH).
- **`SKIP` (خاکستری):** مرحله به صورت عمدی رد شده است (تنظیمات، `--skip` یا نصب‌بودن قبلی).
- **`FAIL` (قرمز):** مرحله با خطا مواجه شده؛ علت خطا در بخش `[ACTION REQUIRED — FAILED MODULES]` نوشته شده و لاگ کامل در `/var/log/ubuntu-coolify-setup-<timestamp>.log` ذخیره شده است.

---

## گام ۷: تست لاگین فقط با کلید و اطمینان از بسته شدن پسورد (پیش از بستن ترمینال فعلی!)

**ترمینال فعلی را نبندید!** یک **ترمینال جدید** روی سیستم شخصی خودتان باز کنید و هر دو تست زیر را انجام دهید:

### ۷.۱ تست موفقیت‌آمیز لاگین با SSH Key روی پورت جدید

```bash
ssh -i ~/.ssh/id_ed25519 -p 2222 deploy@<SERVER_IP>
```

### ۷.۲ تست رد شدن لاگین با پسورد

```bash
ssh -o PubkeyAuthentication=no -p 2222 deploy@<SERVER_IP>
```

خروجی مورد انتظار: `Permission denied (publickey).`

### ۷.۳ اختیاری: ساخت میان‌بر دائمی در `~/.ssh/config` سیستم شخصی

این بلوک را در فایل `~/.ssh/config` سیستم خودتان ذخیره کنید تا همیشه فقط با `ssh coolify-prod` متصل شوید:

```text
Host coolify-prod
    HostName <SERVER_IP>
    Port 2222
    User deploy
    IdentityFile ~/.ssh/id_ed25519
```

---

## گام ۸: تنظیم اولیه Coolify و هماهنگی پورت SSH سرور `localhost` (حیاتی)

۱. آدرس `http://<SERVER_IP>:8000` را در مرورگر باز کنید و حساب ادمین Coolify را بسازید.
۲. در پنل Coolify وارد مسیر **Servers** -> **localhost** -> **General** شوید.
۳. مقدار **SSH Port** را از `22` به `2222` (همان `NEW_SSH_PORT`) تغییر دهید.
۴. روی **Save** کلیک کنید و سپس **Validate Server** را بزنید تا اتصال داخلی Coolify روی پورت جدید تایید شود.

---

## گام ۹: اتصال دامنه از طریق CDN (Cloudflare / ArvanCloud) و قفل‌گذاری نهایی فایروال

برای اتصال اصولی دامنه روی HTTPS (`443`) در پشت CDN بدون خطای ریدایرکت یا قطعی لاگ‌های زنده، دقیقاً این ترتیب را اجرا کنید:

۱. **ساخت رکورد DNS در حالت بدون پروکسی (DNS-Only) در مرحله اول:**
   - یک رکورد `A` (مثلاً `coolify.yourdomain.com -> <SERVER_IP>`) بسازید و در چند دقیقه اول پراکسی CDN (ابر نارنجی/آبی) را **خاموش (DNS-Only)** بگذارید تا Traefik داخل Coolify گواهی Let's Encrypt را روی پورت `80/443` بدون خطا دریافت کند.
   - *(اختیاری برای سرویس‌ها: می‌توانید یک رکورد Wildcard مانند `*.yourdomain.com -> <SERVER_IP>` نیز بسازید تا هر اپلیکیشنی که در Coolify دیپلوی می‌کنید به‌صورت خودکار زیردامنه و HTTPS بگیرد.)*
۲. **ثبت دامنه در پنل Coolify:**
   - در Coolify وارد **Settings -> Instance's Domain** شوید و آدرس `https://coolify.yourdomain.com` را ثبت کنید.
   - مطمئن شوید پنل روی HTTPS (پورت `443`) با گواهی معتبر باز می‌شود.
۳. **روشن کردن پراکسی CDN و تنظیم صحیح SSL و WebSocket:**
   - حالا پراکسی CDN را برای `coolify.yourdomain.com` **روشن** کنید.
   - حالت **SSL/TLS** را در پنل CDN حتماً روی **`Full (Strict)`** بگذارید (**هرگز** روی `Flexible` نگذارید چون خطای `ERR_TOO_MANY_REDIRECTS` ایجاد می‌کند).
   - مطمئن شوید گزینه **WebSockets** در تنظیمات شبکه CDN فعال است تا لاگ‌های زنده Build/Deploy و وب‌نرمینال Coolify از روی همان پورت `443` کار کنند.
۴. **نکته مهم درباره اتصال SSH در کنار CDN:**
   - CDN فقط ترافیک وب (`80`/`443`) را پراکسی می‌کند و **اتصال SSH از پشت آن عبور نمی‌کند**. برای اتصال SSH روی `<NEW_SSH_PORT>` همیشه یا از **IP مستقیم سرور** استفاده کنید یا یک ساب‌دامین جداگانه (مثلاً `ssh.yourdomain.com`) در حالت **DNS-Only (ابر خاموش)** بسازید.
۵. **اجرای قفل‌گذاری نهایی فایروال (فقط پس از اطمینان از باز شدن HTTPS):**
   ```bash
   sudo bash scripts/012_lockdown_after_domain.sh --close-old-ssh
   ```
   این دستور پورت‌های مستقیم `8000`، `6001`، `6002` و پورت قدیم SSH (`22/tcp`) را در UFW می‌بندد تا فقط `<NEW_SSH_PORT>`، `80` و `443` روی سرور باز بمانند.

---

## تغییر مجدد پورت SSH در آینده (اجرای مستقل)

```bash
sudo CURRENT_SSH_PORT=2222 NEW_SSH_PORT=2525 bash scripts/010_change_ssh_port.sh
```

---

## اجرای تست‌های اعتبارسنجی محلی پیش از ارسال به سرور

```bat
cmd /c py -3.12 -m unittest discover -s tests -v
```

</div>
