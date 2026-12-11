# Marshrutlar — HTTP va HTTPS bloklari uchun bir xil, shuning uchun alohida faylda
# (nginx.conf ikkala joyda `include` qiladi; nusxa ko'chirilgan qoidalar vaqt o'tib
# bir-biridan farq qila boshlaydi).

# 12M to'lov cheki skrinshoti uchun yetarli edi, lekin CEFR Listening parti audiosi
# (o'qituvchi panelidan yuklanadi) undan kattaroq bo'ladi — bir part odatda 3-10 MB,
# to'liq CEFR listening audio esa 20-80 MB gacha boradi.
# Uploads go through /api and /admin only (150M is set there); everything else stays small (audit SE-04).
client_max_body_size 10M;

# Xavfsizlik sarlavhalari (Security Headers)
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
# HSTS: brauzer saytni faqat HTTPS orqali ochadi. HTTP javobida brauzerlar buni e'tiborsiz
# qoldiradi, shuning uchun ikkala blokda ham xavfsiz. includeSubDomains/preload ataylab yo'q.
add_header Strict-Transport-Security "max-age=31536000" always;
# CSP faqat kuzatish rejimida (audit SE-01): hech narsa bloklanmaydi, buzilishlar
# /api/csp-report/ ga yoziladi (web log, "csp violation"). Loglar toza bo'lgach
# 'unsafe-inline' olib tashlanadi va sarlavha Content-Security-Policy ga almashtiriladi.
add_header Content-Security-Policy-Report-Only "default-src 'self'; script-src 'self' 'unsafe-inline' https://telegram.org https://accounts.google.com; style-src 'self' 'unsafe-inline' https://accounts.google.com; img-src 'self' data: blob: https:; font-src 'self' data:; media-src 'self' blob: https:; connect-src 'self' wss: https://accounts.google.com; frame-src https://accounts.google.com https://www.youtube.com https://youtube.com; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'self' https://web.telegram.org https://*.telegram.org; report-uri /api/csp-report/" always;

# www.<domen> → <domen> (SEO: bitta asosiy manzil). Domen nomi yozilmagan, shuning uchun
# SERVER_NAME qanday bo'lishidan qat'i nazar ishlaydi. Let's Encrypt tekshiruvi
# (/.well-known/acme-challenge/) bu yo'naltirishdan istisno: aks holda www sertifikati
# yangilanmaydi.
set $redirect_www_to "";
if ($host ~* ^www\.(.+)$) {
    set $redirect_www_to $1;
}
if ($request_uri ~ ^/\.well-known/acme-challenge/) {
    set $redirect_www_to "";
}
if ($redirect_www_to != "") {
    return 301 https://$redirect_www_to$request_uri;
}

# Let's Encrypt HTTP-01 tekshiruvi. HTTP blokidagi server darajasidagi `return 301`
# har qanday location'dan OLDIN bajariladi, shuning uchun tekshiruv so'rovi HTTPS'ga
# yo'naltirilib shu yerga keladi. Bu location bo'lmasa, u Next.js'ga tushib 404 qaytarardi
# va `certbot renew` "Some challenges have failed" bilan yiqilardi.
location ^~ /.well-known/acme-challenge/ {
    root /var/www/certbot;
    default_type text/plain;
}

# To'lov skrinshotlari (shaxsiy cheklar) ommaviy media ichidan to'siladi — ularni faqat
# /api/premium/payments/<id>/screenshot/?token=... orqali autentifikatsiyadan o'tgan holda ko'rish mumkin.
location ^~ /media/payment_screenshots/ {
    return 404;
}

# Sinf to'lov cheklari (karta o'tkazmasi skrinshoti — shaxsiy moliyaviy ma'lumot) ommaviy
# emas: faqat Django admin ichidagi /admin/classroom/payment/<id>/receipt/ orqali (sinf
# bo'yicha ruxsat tekshiriladi).
location ^~ /media/classroom/receipts/ {
    return 404;
}

# Ma'lumotlar bazasi zaxiralari (to'liq dump: parol hashlari, telefonlar) — hech qachon
# ommaviy berilmaydi. Faqat /api/panel/system/backups/download/<fayl>/ (superadmin) orqali.
location ^~ /media/backups/ {
    return 404;
}

# Yuklangan fayllar — Django emas, nginx beradi (tezroq va ASGI ishchisini band qilmaydi).
location /media/ {
    alias /srv/media/;
    access_log off;
    expires 30d;
}

# Django'ning o'z statik fayllari (admin paneli, DRF). Manzil `/static/` — bu
# Django'ning STATIC_URL sozlamasi bilan bir xil bo'lishi SHART, aks holda admin
# sahifasi CSS'siz ochiladi. Next.js o'z fayllarini `/_next/static/` ostida beradi,
# ya'ni to'qnashuv yo'q.
location /static/ {
    alias /srv/static/;
    access_log off;
    expires 30d;
}

# Battle Arena WebSocket'lari.
location /ws/ {
    proxy_pass http://backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 3600s;   # jang davomida ulanish uzilmasin
    # Ulanish URL'ida `?token=<JWT>` bor — access log'ga yozilsa, logni o'qigan har kim
    # tokenni qayta ishlata oladi (audit AUTH-011).
    access_log off;
}

# Django admin login — parol terib ko'rishni sekinlashtirish (audit PROD-009).
location = /admin/login/ {
    limit_req zone=admin_login burst=5 nodelay;
    limit_req_status 429;
    proxy_pass http://backend;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

# API, Telegram webhook va Django admin.
location ~ ^/(api|telegram|admin)/ {
    client_max_body_size 150M;
    proxy_pass http://backend;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    # 502 / 504 xatolarini to'sish uchun chidamli timeout va qayta urinish
    proxy_connect_timeout 20s;
    proxy_send_timeout 120s;
    proxy_read_timeout 120s;
    proxy_buffer_size 128k;
    proxy_buffers 4 256k;
    proxy_busy_buffers_size 256k;
    proxy_next_upstream error timeout invalid_header http_502 http_503;
    proxy_next_upstream_tries 3;
    proxy_next_upstream_timeout 15s;
}

# Next.js statik fayllari (JS/CSS bundle) — brauzerda 1 yil keshlanadi, sahifa ochilishi bir zumda bo'ladi
location /_next/static/ {
    proxy_pass http://frontend;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    expires 365d;
    access_log off;
    add_header Cache-Control "public, max-age=31536000, immutable";
}

# Qolgan hamma narsa — Next.js.
location / {
    proxy_pass http://frontend;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_connect_timeout 20s;
    proxy_read_timeout 120s;
    proxy_buffer_size 128k;
    proxy_buffers 4 256k;
    proxy_busy_buffers_size 256k;
    proxy_next_upstream error timeout invalid_header http_502 http_503;
    proxy_next_upstream_tries 3;
}
