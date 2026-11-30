# Ona tili, Matematika, Biologiya, Rus tili — topic list DRAFT (for approval)

Status: **approved 2026-12-01 as drafted** (owner: "do what you recommend"); files `backend/intelligence/data/taxonomy_{ona_tili,matematika,biologiya,rus_tili}.json`. Source: prod sample 2026-12-01 (real test-set titles + up to 35 random untagged questions per subject). Granularity: chapter level, like Tarix. Evidence: **Q** = seen in sampled questions (ids), **C** = added from the school / Milliy Sertifikat curriculum to close a gap (not seen in the sample — confirm or drop).

Facts from the sample that matter:
- Each subject has only 1–2 real test sets (mostly one Milliy Sertifikat mock), so set titles give no topic hints; tagging relies on the question text.
- The bank holds **duplicate copies** of the same question (e.g. Ona tili 753/798/843, Matematika 917/962, 883/928). Each copy is tagged separately.
- Many questions are `open_written` (AI-graded). They are excluded from the Twin and from AI suggestions, so tagging helps only the single-answer types for now.

## Ona tili va adabiyot (9; no existing topics)

| # | Topic | Covers | Evidence |
|---|---|---|---|
| O1 | Fonetika va imlo | Talaffuz, imloviy qoidalar | Q 790 |
| O2 | Leksikologiya | So'z ma'nosi, ma'nodosh, ko'p ma'noli so'zlar | Q 794, 837 |
| O3 | So'z yasalishi va morfologiya | So'z turkumlari, qo'shimchalar, ko'makchilar | Q 842/797 |
| O4 | Sintaksis | Gap bo'laklari, uyushiq bo'laklar, sintaktik aloqa, gap turlari | Q 866, 782, 873, 799, 798 |
| O5 | Punktuatsiya | Tinish belgilari | Q 800, 870 |
| O6 | Matn bilan ishlash | Matnli topshiriqlar, o'qib tushunish | Q 854 |
| O7 | Badiiy asar tahlili | Nasriy asarlar, obrazlar, mualliflar | Q 815, 759, 758 |
| O8 | Mumtoz adabiyot va she'riyat | G'azal, aruz, she'riy san'atlar | Q 863, 786, 801 |
| O9 | Nutq madaniyati va uslubiyat | Uslublar, nutq odobi | C |

## Matematika (10; no existing topics)

| # | Topic | Covers | Evidence |
|---|---|---|---|
| M1 | Sonlar, hisoblash va matnli masalalar | Natural sonlar, kasrlar, davriy kasr, proporsiya | Q 880, 879, 927 |
| M2 | Algebraik ifodalar | Ildiz, daraja, ifodalarni soddalashtirish | Q 928, 934, 888 |
| M3 | Tenglamalar va tengsizliklar | Ratsional, irratsional, ko'rsatkichli, logarifmik | Q 895, 941, 937 |
| M4 | Progressiyalar | Arifmetik, geometrik | Q 932 |
| M5 | Trigonometriya | Formulalar, tenglamalar | Q 890, 915, 936 |
| M6 | Funksiya, hosila va integral | Ekstremum, optimallashtirish, yuz | Q 917, 918, 923 |
| M7 | Planimetriya | Uchburchak, to'rtburchak, aylana | Q 950, 949, 964, 965 |
| M8 | Stereometriya | Fazodagi figuralar, jismlar | Q 952, 911 |
| M9 | Vektorlar va koordinatalar | Vektor uzunligi, aylana tenglamasi | Q 908, 921 |
| M10 | To'plamlar, kombinatorika va ehtimollik | | Q 909, 955 |

## Biologiya (10; 3 existing topics reused)

| # | Topic | Covers | Evidence |
|---|---|---|---|
| B1 | Hujayra biologiyasi va Sitologiya | **existing — reuse**; hujayra tuzilishi, organoidlar | Q 975, 981 |
| B2 | Moddalar va energiya almashinuvi | Glukoza parchalanishi, ATF, fotosintez | Q 1005, 1007, 1008, 1009, 1011, 982 |
| B3 | Molekulyar biologiya | DNK, RNK, oqsil, monomerlar | Q 1004, 1006, 1010, 973 |
| B4 | Genetika va Irsiyat qonuniyatlari | **existing — reuse**; qon guruhlari | Q 998 |
| B5 | Botanika | O'simliklar tuzilishi va sistematikasi | Q 970, 971, 985, 996, 999 |
| B6 | Viruslar, bakteriyalar va zamburug'lar | | Q 973 |
| B7 | Zoologiya: umurtqasizlar | Hasharotlar, chuvalchanglar | Q 989, 984 |
| B8 | Zoologiya: umurtqalilar | Baliqlar, sudralib yuruvchilar, sistematika | Q 1000, 991, 994, 1003, 977, 993, 990, 974, 986 |
| B9 | Odam anatomiyasi va Fiziologiyasi | **existing — reuse** | Q 969, 992, 978 |
| B10 | Ekologiya va evolyutsiya | Biotik munosabatlar, evolyutsiya | Q 988, C (evolyutsiya) |

## Rus tili (6; no existing topics)

| # | Topic | Covers | Evidence |
|---|---|---|---|
| R1 | Leksika: so'z ma'nosi, sinonim va antonim | | Q 1099, 1096 |
| R2 | So'z turkumlari | | Q 1100 |
| R3 | Kelishiklar va predloglar | Ot va sifat qo'shimchalari | Q 1101, 1095, 1103, 1102 |
| R4 | Fe'l: tur, zamon va boshqaruv | | Q 1110, 1098, 1108, 1097, 1093, 1111, 1112 |
| R5 | Imlo (orfografiya) | | Q 1094 |
| R6 | Kundalik mavzular va tushunish | Umumiy bilim savollari | Q 1104–1107, 1109 |

## Not included

- **Ingliz tili**: 75 untagged questions are CEFR exam items measured by section skill (Reading/Listening/Writing); a skill-based mapping, not a topic list, is the right fit — separate decision.
