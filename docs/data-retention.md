# Ma'lumot saqlash va o'chirish siyosati

Manba: `bizness.md` 14.2. Bu hujjat kodda nima qilinishini yozadi — yuridik matn emas
(yuridik tasdiq alohida, bizness.md 20.12).

| Ma'lumot | Qancha saqlanadi | Keyin nima bo'ladi | Qayerda |
|---|---|---|---|
| Reklama lidi (ism, telefon, Telegram, zaif mavzular, prognoz ball, izoh) | `LEAD_RETENTION_DAYS` (default 365 kun) | Shaxsiy maydonlar anonimlashtiriladi; qator statistika va billing uchun qoladi. Ochiq e'tirozli lidga tegilmaydi. | `purge_ad_personal_data` (cron, har kuni 03:30) |
| Reklama hodisalari (`AdEvent`: foydalanuvchi + kampaniya + kun) | `AD_EVENT_RETENTION_DAYS` (default 400 kun) | O'chiriladi. Kampaniyaning umrbod hisoblagichlari qoladi. | o'sha buyruq |
| Pul ledgerlari (hamyon, Mock, hamkor komissiyasi, Mock kreditlari) | Muddatsiz | O'chirilmaydi — moliyaviy hisobot va audit uchun. Shaxsiy matn saqlamaydi. | — |
| To'lov chek skrinshotlari va chek raqami | Muddatsiz (2026-11-15 qarori) | Moliyaviy hujjat sifatida saqlanadi; faqat admin ko'radi. | `media/payment_screenshots`, `media/ads/deposits` |
| Audit log | Muddatsiz | Admin harakatlari tarixi (14.2 "admin access audit"). | `panel.AuditLog` |
| Baza zaxiralari | `KEEP_DAYS` (default 14 kun) | Eskilari lokal va off-site'dan o'chiriladi. | `deploy/scripts/backup.sh` |

## Qoidalar

- Lid advertiserga faqat o'quvchi aniq rozilik bergan va 18+ / ota-ona roziligini tasdiqlagan
  bo'lsa ko'rinadi (`b2b_ads.advertiser.lead_pii_allowed`); aks holda ism va telefon niqoblanadi.
- Anonim analitika (`/api/v1/advertiser/insights/`) faqat yaxlitlangan agregat qaytaradi;
  `AUDIENCE_MIN_BUCKET` dan kichik guruh ko'rsatilmaydi.
- Targeting faqat fan, hudud va test natijasi chegarasi bo'yicha — yosh, jins va boshqa sezgir
  belgilar bo'yicha nishonlash yo'q.

## Ishga tushirish

```bash
docker compose exec web python manage.py purge_ad_personal_data            # dry-run: nechta yozuv
docker compose exec web python manage.py purge_ad_personal_data --apply    # yozish
```

Cron qatori `deploy/scripts/crontab.example` da. Serverda `crontab deploy/scripts/crontab.example`
butun root crontab'ni almashtiradi — avval `crontab -l` bilan joriy holatni solishtiring.

## Akkauntni o'chirish

O'quvchi profil sahifasidan o'zi o'chiradi (`POST /api/auth/delete-account/`, parol + "O'CHIRISH").
Ism, email, Telegram, Google ID, hudud, maktab, lidlar va Mock ro'yxatidagi ism/telefon
tozalanadi; akkaunt bloklanadi va barcha tokenlar bekor qilinadi. To'lovlar, ledgerlar va test
natijalari anonim qator sifatida qoladi. Admin, o'qituvchi va markaz egasi akkauntlari faqat
admin orqali o'chiriladi.

## Ochiq savollar

- Telegram'dan kelgan ma'lumotlar uchun alohida muddat belgilanmagan.
