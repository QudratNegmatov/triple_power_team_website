# Saytni o'z serverga joylash (Ubuntu)

Bu yo'riqnoma saytni Render'dan o'z serverimizga ko'chirish uchun. Postgres
bazasi (`tpt_db`, foydalanuvchi `tpt_user`), firewall va kunlik backup
serverda allaqachon sozlangan.

Kerakli fayllar shu papkada:

| Fayl | Nima uchun |
|---|---|
| `env.example` | Sozlamalar namunasi → `/srv/tpt/.env` |
| `tpt.service` | Saytni (gunicorn) fon xizmati sifatida ishga tushiradi |
| `nginx-tpt.conf` | Nginx: Cloudflare orqali HTTPS, static va media fayllar |
| `update-cloudflare-ips.sh` | Cloudflare IP ro'yxatini yangilaydi (nginx va firewall), oyda bir marta |
| `sshd-hardening.conf` | SSH: faqat kalit bilan kirish, parol o'chirilgan |
| `deploy.sh` | Yangi kodni serverga yangilash uchun bitta buyruq |

Quyidagi buyruqlar `root` sifatida yoziladi. Domen: **tpt-service.com**.

**Muhim tartib:** baza allaqachon shu serverda, shuning uchun ma'lumot ko'chirish
kerak emas — Render ham, yangi server ham bitta bazadan o'qiydi. Avval serverni
to'liq ishga tushiring (1–11-qadamlar), saytni `https://tpt-service.com` da
tekshiring, keyingina Render'ni o'chiring (12-qadam).

## 0. Domen

Domen provayderi (Cloudflare) panelida → DNS → ikkita **A record** qo'shing:

| Name | Value |
|---|---|
| `@` | serverning IP manzili |
| `www` | serverning IP manzili |

Dastlab **Proxy status = DNS only (kulrang bulut)** qoldiring. Server
sozlanib, sayt ishlagandan keyin (10-qadam) to'q sariq bulutga (**Proxied**)
o'tkazamiz. Avval o'tkazsangiz, sayt 521/525/526 xatosi beradi.

Tekshirish (server IP'si chiqishi kerak; ba'zan 1 soatgacha kutish kerak bo'ladi):

```
getent hosts tpt-service.com
getent hosts www.tpt-service.com
```

Email (Zoho Mail) uchun MX, SPF (TXT), DKIM (TXT) yozuvlarini Zoho qanday
bersa, shunday qo'shing — ular saytga ta'sir qilmaydi. Ularni doim "DNS only"
qoldiring.

Cloudflare hisobi va domenni himoyalang (domen egaligi shu hisobda):

- Hisobga **2FA** (authenticator yoki hardware kalit) yoqing, zaxira kodlarni
  xavfsiz joyda saqlang.
- Domain Registration → Manage Domains → domen → **Domain Locking** yoqilgan,
  **Auto renew** yoqilgan bo'lsin.
- Registrar sahifasida **Enable DNSSEC** ni bosing (24 soatgacha faollashadi).
- Email yubormaydigan bo'lsangiz: TXT `@` = `v=spf1 -all`, TXT `_dmarc` =
  `v=DMARC1; p=reject;`. Zoho ishlatilsa, Zoho bergan SPF/DKIM qiymatlarini
  qo'ying va `_dmarc` ga `v=DMARC1; p=quarantine; rua=mailto:<email>`.

Cloudflare'da **SSL/TLS → Overview → Configure → Custom SSL/TLS → Full**
(10-qadamda Full (strict) ga o'tkaziladi). "Automatic SSL/TLS" ni ishlatmang:
u rejimni o'zi tanlaydi va zaifroq variantni qo'yishi mumkin.
**SSL/TLS → Edge Certificates**: Always Use HTTPS, TLS 1.3 va Automatic HTTPS
Rewrites yoqilgan, Minimum TLS Version 1.2.

## 1. Kerakli dasturlar

```
apt update
apt install -y git nginx python3-venv python3-dev fail2ban
systemctl enable --now fail2ban
```

(`certbot` kerak emas: HTTPS sertifikati Cloudflare Origin CA'dan olinadi, 7-qadam.)

## 2. Sayt uchun alohida foydalanuvchi va kod

```
adduser --system --group --home /srv/tpt tpt
sudo -u tpt git clone https://github.com/QudratNegmatov/triple_power_team_website.git /srv/tpt/app
```

Repo **private** bo'lsa, GitHub parol so'raydi. Unda server uchun "deploy key" kerak:

```
sudo -u tpt mkdir -p -m 700 /srv/tpt/.ssh
sudo -u tpt ssh-keygen -t ed25519 -N "" -f /srv/tpt/.ssh/id_ed25519
cat /srv/tpt/.ssh/id_ed25519.pub
```

Chiqqan qatorni GitHub → repo → Settings → Deploy keys → **Add deploy key**
ga qo'ying (Allow write access — **belgilamang**). Keyin:

```
sudo -u tpt git clone git@github.com:QudratNegmatov/triple_power_team_website.git /srv/tpt/app
```

Server `main` branch'ida ishlaydi (kerakli kod hammasi shu yerda):

```
cd /srv/tpt/app && sudo -u tpt git checkout main
```

Nginx (`www-data`) static fayllarni o'qiy olishi va sayt kesh/ GeoIP papkasiga
yoza olishi uchun:

```
chmod 711 /srv/tpt
sudo -u tpt mkdir -p /srv/tpt/app/var/cache /srv/tpt/app/var/geoip /srv/tpt/app/media
```

## 3. Python muhiti

```
sudo -u tpt python3 -m venv /srv/tpt/venv
sudo -u tpt /srv/tpt/venv/bin/pip install -r /srv/tpt/app/requirements.txt
```

## 4. Sozlamalar (.env)

```
cp /srv/tpt/app/deploy/env.example /srv/tpt/.env
chown tpt:tpt /srv/tpt/.env && chmod 600 /srv/tpt/.env
nano /srv/tpt/.env
```

To'ldiring:

- `DJANGO_SECRET_KEY` — yangi kalit yarating:
  `python3 -c "import secrets; print(secrets.token_urlsafe(50))"`
- `DJANGO_ALLOWED_HOSTS` va `DJANGO_CSRF_TRUSTED_ORIGINS` — bo'sh qoldiring,
  `tpt-service.com` allaqachon `SITE_DOMAINS` orqali ruxsat etilgan.
- `DATABASE_URL` — `PASSWORD` o'rniga `tpt_user` paroli. Baza shu serverda,
  shuning uchun `localhost` va `sslmode` kerak emas.
- `CLOUDINARY_*` — **majburiy**: hozirgi barcha rasmlar Cloudinary'da. Render →
  Environment bo'limidagi uchta qiymatni aynan ko'chiring, aks holda saytdagi
  rasmlar ochilmaydi.
- `DJANGO_ADMIN_URL` — tasodifiy nom qo'ying (oson topiladigan so'z emas):
  `python3 -c "import secrets; print('tpt-' + secrets.token_hex(6))"`.
  Bo'sh qoldirilsa panel `/admin/` da bo'ladi, botlar uni doim sinab ko'radi.
  Manzilni parol menejerda saqlang. Cloudflare rate-limit qoidasi ham shu yo'lga
  yozilgan bo'lishi kerak.
- `DJANGO_PANEL_URL` (ixtiyoriy) — panelning o'zi (dashboard, ro'yxatlar) login sahifasidan
  **boshqa** manzilda bo'lsin desangiz: `python3 -c "import secrets; print('p-' + secrets.token_hex(6))"`.
  Login `DJANGO_ADMIN_URL` da qoladi (`/<ADMIN_URL>/login/`), kirgandan keyin panel
  `/<PANEL_URL>/` da ochiladi. Bu manzil `robots.txt` da yozilmaydi va login sahifasidan
  ko'rinmaydi. Bo'sh qoldirilsa, hammasi `DJANGO_ADMIN_URL` ostida bo'ladi. Muhim:
  `robots.txt` login manzilini ochiq ko'rsatadi, shuning uchun himoya login cheklovi va 2FA'ga
  tayanadi, manzil sirli emas. Cloudflare rate-limit qoidasi (`URI Path contains <ADMIN_URL>`)
  endi faqat login sahifalariga tegadi, panel ichida ishlashga halaqit bermaydi.
- `DJANGO_SSL_REDIRECT=True` — qatorni `env.example` dan oling.
- Qiymatlar `KEY=value` ko'rinishida bo'lsin: `=` atrofida bo'sh joy va qo'shtirnoq
  yo'q. Aks holda Django o'qimaydi (`DJANGO_SECRET_KEY must be set`).
- `CANONICAL_HOST=tpt-service.com` — `www.` va boshqa manzillar asosiy
  domenga 301 bilan yo'naltiriladi.

## 5. Baza va static fayllar

```
cd /srv/tpt/app
sudo -u tpt bash -c 'set -a; . /srv/tpt/.env; set +a
  /srv/tpt/venv/bin/python manage.py migrate --noinput
  /srv/tpt/venv/bin/python manage.py collectstatic --noinput'
```

Admin foydalanuvchi bazada yo'q bo'lsa (Render orqali yaratilgan bo'lsa — bor):

```
sudo -u tpt bash -c 'set -a; . /srv/tpt/.env; set +a
  /srv/tpt/venv/bin/python manage.py createsuperuser'
```

## 6. Saytni xizmat sifatida ishga tushirish

```
cp /srv/tpt/app/deploy/tpt.service /etc/systemd/system/tpt.service
systemctl daemon-reload
systemctl enable --now tpt
systemctl status tpt --no-pager
```

`active (running)` ko'rinishi kerak. Xato bo'lsa: `journalctl -u tpt -n 50 --no-pager`
(sayt xatolari ham shu yerga yoziladi).

## 7. Origin sertifikat (Cloudflare → server)

Cloudflare bilan server orasidagi aloqa ham shifrlangan bo'ladi. Let's Encrypt
(`certbot`) kerak emas.

Cloudflare → SSL/TLS → **Origin Server** → **Create Certificate**: RSA, hostnames
`tpt-service.com` va `*.tpt-service.com`, 15 years. Chiqqan **Origin Certificate** va
**Private Key** ni nusxalang (kalit faqat bir marta ko'rinadi, uni hech kimga
yubormang va GitHub'ga qo'ymang). Serverda:

```
mkdir -p /etc/ssl/cloudflare
nano /etc/ssl/cloudflare/tpt-origin.pem      # Origin Certificate
nano /etc/ssl/cloudflare/tpt-origin.key      # Private Key
chmod 644 /etc/ssl/cloudflare/tpt-origin.pem
chmod 600 /etc/ssl/cloudflare/tpt-origin.key
curl -o /etc/ssl/cloudflare/origin-pull-ca.pem https://developers.cloudflare.com/ssl/static/authenticated_origin_pull_ca.pem
ls -l /etc/ssl/cloudflare/
```

`curl` buyrug'i **bitta qatorda** bo'lsin (URL tushib qolsa "no URL specified" xatosi chiqadi).
`ls` uchta fayl ko'rsatishi kerak.

## 8. Nginx

```
cp /srv/tpt/app/deploy/nginx-tpt.conf /etc/nginx/sites-available/tpt
sed -i "s/SERVER_PUBLIC_IP/$(curl -4 -s ifconfig.me)/g" /etc/nginx/sites-available/tpt
grep -n listen /etc/nginx/sites-available/tpt     # IP:443 ko'rinishida bo'lishi kerak
ln -sf /etc/nginx/sites-available/tpt /etc/nginx/sites-enabled/tpt
rm -f /etc/nginx/sites-enabled/default
bash /srv/tpt/app/deploy/update-cloudflare-ips.sh
# Cloudflare hali ulanmaguncha tekshiruvni vaqtincha o'chiramiz (10-qadamda yoqiladi):
sed -i 's/ssl_verify_client on;/ssl_verify_client off;/' /etc/nginx/sites-available/tpt
nginx -t && systemctl enable --now nginx && systemctl restart nginx
```

`update-cloudflare-ips.sh` nginx uchun Cloudflare IP ro'yxatini yaratadi (haqiqiy
tashrifchi IP'si shu orqali tiklanadi). ufw hali faol bo'lmasa, firewall qismini
o'tkazib yuboradi, 9-qadamdan keyin yana ishga tushiring.

**Nima uchun `restart`, `reload` emas, va nima uchun `IP:443`:** serverda boshqa xizmat
(masalan Tailscale) 443-portni o'z manzilida band qilgan bo'lsa, nginx `0.0.0.0:443` da
bog'lana olmaydi. `nginx -t` buni ko'rmaydi, `reload` esa jim muvaffaqiyatsiz bo'ladi.
Shuning uchun konfigda ommaviy IP ko'rsatiladi.

Server ichidan tekshirish (`<IP>` o'rniga server IP'si):

```
curl -skI --resolve tpt-service.com:443:<IP> https://tpt-service.com | head -3     # HTTP/2 200
curl -skI --resolve www.tpt-service.com:443:<IP> https://www.tpt-service.com | grep -iE "^HTTP|^location"
curl -sI --resolve tpt-service.com:80:<IP> http://tpt-service.com | grep -iE "^HTTP|^location"
```

## 9. Firewall

SSH'ni **avval** ruxsat bering, aks holda serverdan chiqib qolasiz:

```
ufw allow OpenSSH
ufw default deny incoming
ufw default allow outgoing
ufw enable
bash /srv/tpt/app/deploy/update-cloudflare-ips.sh
ufw status
```

80 va 443 faqat Cloudflare IP'lariga ochiladi (`# Cloudflare` izohli 15 ta qoida).
Bazaga tashqaridan kirish (5432 faqat Render IP'lariga) Render o'chirilganda yopiladi
(12-qadam). `ufw allow 'Nginx Full'` ni **ishlatmang**: u 80/443 ni hammaga ochadi.

## 10. Cloudflare'ni yoqish (tartib muhim)

1. SSL/TLS → Overview → **Full (strict)**.
2. SSL/TLS → Origin Server → **Authenticated Origin Pulls → Global → ON**.
3. DNS → `@` va `www` A yozuvlarini **Proxied** (to'q sariq bulut) qiling.
4. Sayt brauzerda ochilishini tekshiring (1–2 daqiqa kuting).
5. Shundan keyin nginx'da tekshiruvni yoqing:

```
sed -i 's/ssl_verify_client off;/ssl_verify_client on;/' /etc/nginx/sites-available/tpt
nginx -t && systemctl reload nginx
```

6. Tekshirish:

```
curl -sI https://tpt-service.com | head -4        # HTTP/2 200, server: cloudflare
curl -skI --resolve tpt-service.com:443:<IP> https://tpt-service.com | head -1   # HTTP/2 400 (to'g'ridan-to'g'ri kirish rad etiladi)
tail -n 3 /var/log/nginx/access.log                # boshida tashrifchining haqiqiy IP'si, Cloudflare'niki emas
```

Xatolar: **521** server yoki firewall javob bermayapti (ufw 80/443 ni, nginx ishlayotganini
tekshiring; qayta ishga tushirishdan keyin bir necha daqiqa normal); **522** Cloudflare
serverga yeta olmayapti (odatda ufw); **525/526** sertifikat yoki rejim; **redirect loop**
rejim Flexible'da qolgan. Nginx sabab bo'lsa, tekshiruvni vaqtincha qaytaring:
`sed -i 's/ssl_verify_client on;/ssl_verify_client off;/' /etc/nginx/sites-available/tpt && nginx -t && systemctl reload nginx`.

Qo'shimcha himoya (Cloudflare panelida):

- **Bot Fight Mode** yoqing (Security → Settings, qidiruvga `Bot` yozing). "Security
  level" endi avtomatik, uni o'zgartirish shart emas.
- **Rate limiting**: Security → WAF → Rate limiting rules → shart: URI Path contains
  `<DJANGO_ADMIN_URL>` va `login`, harakat Block (Free planda 1 ta qoida).
  Qoidani butun admin yo'liga emas, login sahifasiga qo'ying, aks holda panel ichida
  tez ishlaganingizda o'zingiz bloklanasiz.
- **HSTS**: Cloudflare'da **yoqmang**. Ilovaning o'zi HSTS sarlavhasini yuboradi
  (`SECURE_HSTS_SECONDS`, standart 1 yil, subdomenlarsiz, preload'siz). Ikki manbadan
  yuborish muddatni qisqartirib yuborishi mumkin. Tekshirish:
  `curl -sI https://tpt-service.com | grep -i strict-transport` (`max-age=31536000`).
  `DJANGO_HSTS_SUBDOMAINS` va `DJANGO_HSTS_PRELOAD` ni faqat hamma subdomen
  HTTPS bo'lganda yoqing, preload'dan qaytish qiyin.
- Admin panelni **Cloudflare Access** (Zero Trust) bilan qo'shimcha qulflash mumkin.
- Kuchliroq variant: Authenticated Origin Pulls **Zone-level** (o'zingizning
  sertifikatingiz). "Global" sertifikat barcha Cloudflare mijozlari uchun umumiy.

## 11. SSH ni himoyalash

Faqat kalit bilan kirish. **Avval** kalit bilan kirishni sinab ko'ring, joriy sessiyani
yopmang.

Kompyuteringizda (Windows PowerShell): kalit yarating va ochiq qismini serverga yuboring:

```
ssh-keygen -t ed25519
type $env:USERPROFILE\.ssh\id_ed25519.pub
```

Chiqqan qatorni serverda `/root/.ssh/authorized_keys` ga qo'shing:

```
mkdir -p /root/.ssh && chmod 700 /root/.ssh
nano /root/.ssh/authorized_keys
chmod 600 /root/.ssh/authorized_keys
```

Yangi PowerShell oynasida `ssh root@<IP>` kalit parolini so'rab kirishi kerak.
Tasdiq: `grep Accepted /var/log/auth.log | tail -3` da `Accepted publickey` ko'rinadi.
Shundan keyingina:

```
cp /srv/tpt/app/deploy/sshd-hardening.conf /etc/ssh/sshd_config.d/00-hardening.conf
sshd -t && systemctl reload ssh
sshd -T | grep -E "^(permitrootlogin|passwordauthentication|kbdinteractiveauthentication)"
```

Yangi oynada parol bilan kirish rad etilishi kerak:
`ssh -o PubkeyAuthentication=no root@<IP>` → `Permission denied (publickey)`.

**Maxfiy kalit** (`id_ed25519`, `.pub`siz) ni zaxiralab qo'ying va hech kimga
yubormang. Yo'qotsangiz, serverga faqat Contabo paneldagi **VNC console** orqali
kirasiz. Fail2ban (1-qadamda o'rnatilgan) noto'g'ri urinishlarni bloklaydi:
`fail2ban-client status sshd`.

## 12. Render'ni o'chirish (sayt yangi serverda ishlagandan keyin)

1. Render → Environment → `CANONICAL_HOST=tpt-service.com` qo'shing. Endi
   eski `onrender.com` manzilga kirganlar (va Google) yangi domenga 301 bilan
   o'tadi.
2. Google Search Console'ga `tpt-service.com` ni qo'shing va
   `https://tpt-service.com/sitemap.xml` ni yuboring.
3. 2–4 hafta o'tib (Google yangi domenni indekslagach) Render xizmatini
   o'chiring va bazaga tashqaridan kirishni yoping:

```
ufw delete allow from 74.220.48.0/24 to any port 5432 proto tcp
ufw status
```

4. Hammasi HTTPS bo'lgach (email subdomenlari ham), `.env` ga
   `DJANGO_HSTS_SUBDOMAINS=True` qo'shib `systemctl restart tpt` qiling.

## Keyinchalik: kodni yangilash

GitHub'ga yangi kod push qilingandan keyin serverda bitta buyruq:

```
bash /srv/tpt/app/deploy/deploy.sh
```

U kodni tortadi, paketlarni o'rnatadi, migratsiyalarni ishlatadi, static
fayllarni yig'adi va saytni qayta ishga tushiradi.

## Xabarnomalar: kimdir ma'lumot qoldirsa darrov bilish

Pop-up ("Get in touch") yoki Aloqa sahifasi orqali yangi so'rov kelsa, sayt avtomatik
xabar yuboradi. Ikkala yo'l ixtiyoriy va `.env` da sozlanadi. Sozlanmasa hech narsa
yuborilmaydi (so'rovlar baribir bazaga va admin panelga tushadi).

**Telegram (tavsiya, telefonga bir zumda keladi):**

1. Telegram'da `@BotFather` ga yozing → `/newbot` → nom va `...bot` bilan tugaydigan
   foydalanuvchi nomi bering. U **token** beradi (`123456:ABC...`). Token maxfiy:
   uni chatga, GitHub'ga yoki skrinshotga qo'ymang.
2. Yangi botingizni toping va unga biror xabar yozing (`/start`). Bir necha kishi
   olishi uchun guruh yarating, botni guruhga qo'shing va guruhda xabar yozing.
3. `chat_id` ni bilish uchun brauzerda oching (`<TOKEN>` o'rniga o'z tokeningiz):
   `https://api.telegram.org/bot<TOKEN>/getUpdates`
   Javobda `"chat":{"id": 123456789,...}` ni toping. Guruhniki minus bilan boshlanadi
   (`-100...`).
4. Serverda `/srv/tpt/.env` ga qo'shing:

```
TELEGRAM_BOT_TOKEN=123456:ABC...
TELEGRAM_CHAT_ID=123456789
```

**Email (ixtiyoriy, Telegram bilan birga ishlaydi).** Zoho Mail misoli:

```
EMAIL_HOST=smtp.zoho.com
EMAIL_PORT=587
EMAIL_HOST_USER=info@tpt-service.com
EMAIL_HOST_PASSWORD=<Zoho "application-specific password">
NOTIFY_EMAIL_TO=sizning@emailingiz.com,hamkor@emailingiz.com
```

Asosiy parol emas, Zoho'dagi **ilova paroli** (Security → App Passwords) ishlating.

Keyin xizmatni qayta ishga tushiring va sinab ko'ring:

```
systemctl restart tpt
cd /srv/tpt/app && sudo -u tpt bash -c 'set -a; . /srv/tpt/.env; set +a
  /srv/tpt/venv/bin/python manage.py shell -c "from django.conf import settings; settings.NOTIFY_ASYNC = False; from core.models import ContactMessage as C; C.objects.create(name=\"Sinov\", phone=\"+998000000000\", source=\"popup\", page=\"/test\")"'
```

Telegram'ga "Yangi so'rov: Sinov" xabari kelishi kerak (buyruq xabar yuborilguncha kutadi,
shuning uchun jarayon darrov tugab qolmaydi). Sinov yozuvini keyin admin
paneldan o'chiring. Kelmasa: `journalctl -u tpt -n 30 --no-pager | grep -i notification`
(token logga yozilmaydi, faqat xato turi). Server tashqariga `api.telegram.org` (443) va
SMTP (587) portlariga chiqa olishi kerak: `ufw` da chiquvchi trafik ruxsat etilgan
(`default allow outgoing`), qo'shimcha qoida kerak emas.

Xabar yuborilishi sayt javobini kechiktirmaydi (fon oqimida), xabar yetmasa ham
so'rov bazada saqlanadi.

## Muntazam ishlar

- **Oyda bir marta**: Cloudflare IP ro'yxatini yangilang (nginx va firewall):
  `bash /srv/tpt/app/deploy/update-cloudflare-ips.sh`
- **Server yangilanishlari**: `apt update && apt upgrade -y`. Terminalda
  `*** System restart required ***` chiqsa, kam tashrifchi vaqtida `reboot` qiling
  (sayt 1–2 daqiqa uziladi), keyin
  `systemctl is-active nginx tpt postgresql fail2ban` hammasi `active` ekanini tekshiring.
- **Qayta ishga tushirgandan keyin** Cloudflare 521 ko'rsatsa, bir-ikki daqiqa kuting.
- **Admin foydalanuvchilar** ro'yxati: `sudo -u postgres psql tpt_db -c "select username, is_superuser, is_active, last_login from auth_user order by id;"`

## Backup

- Baza: har kuni 03:30 da `/var/backups/tpt/` ga (allaqachon sozlangan).
- Rasmlar Cloudinary'da (ularning o'z zaxirasi bor). Agar keyin serverga
  o'tkazilsa, `/srv/tpt/app/media/` papkasini ham vaqti-vaqti
  bilan boshqa joyga nusxalab turing.
