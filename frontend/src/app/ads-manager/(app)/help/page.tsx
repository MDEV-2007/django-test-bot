import { PageTitle, Panel, PanelHeader } from '@/components/ads/ui';

/* bizness.md 8.13 / 8.14: advertiser uchun support va reklama qoidalari. Bu yerdagi har bir
   qoida backendda haqiqatan bajariladi (moderatsiya, rozilik, billing, e'tiroz muddati).
   Yuridik shartnoma (oferta) va maxfiylik siyosati matni yuridik tasdiqdan keyin qo'shiladi. */

const SUPPORT_BOT = 'https://t.me/ilmildiziuz_bot';

const POLICY: { title: string; items: string[] }[] = [
  {
    title: 'Moderatsiya',
    items: [
      "Har bir kampaniya admin tasdig'idan keyin ko'rsatiladi. Rad etilsa, sabab kampaniya sahifasida ko'rinadi — tahrirlab qayta yuborishingiz mumkin.",
      "Taqiqlanadi: yolg'on yoki chalg'ituvchi va'dalar, imtihon natijasiga kafolat berish, yoshga mos bo'lmagan mahsulotlar, zararli yoki phishing havolalar.",
      "Reklama o'quvchilarga doim \"Reklama\" belgisi bilan ko'rsatiladi.",
    ],
  },
  {
    title: "Lidlar va shaxsiy ma'lumot",
    items: [
      "Ism va telefon faqat o'quvchi aniq rozilik bergan va 18+ (yoki ota-ona roziligi) ni tasdiqlagan bo'lsa ko'rinadi.",
      "Lid ma'lumotini faqat o'quvchi so'ragan xizmat bo'yicha bog'lanish uchun ishlating.",
      "Eski lidlarning shaxsiy maydonlari saqlash muddati tugagach avtomatik anonimlashtiriladi.",
    ],
  },
  {
    title: "Billing",
    items: [
      "Kampaniyada bitta to'lov modeli (CPM, CPC yoki CPL). Narx kampaniya yuborilgan paytdagi versiyada qotadi.",
      "Pul faqat valid hodisa uchun yechiladi: takroriy ko'rsatish/bosish, ko'rsatilmagan reklamaga bosish, takroriy telefonli lid va markazingiz xodimlarining o'z trafigi hisoblanmaydi.",
      "Budjet, kunlik limit yoki balans tugasa, kampaniya avtomatik to'xtaydi.",
      "Noto'g'ri lid uchun 14 kun ichida lid oynasidan e'tiroz bildiring — admin ko'rib chiqib pulni qaytaradi.",
    ],
  },
];

export default function HelpPage() {
  return (
    <>
      <PageTitle title="Yordam va qoidalar" description="Reklama qoidalari va qo'llab-quvvatlash." />
      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="space-y-6">
          {POLICY.map((s) => (
            <Panel key={s.title}>
              <PanelHeader title={s.title} />
              <ul className="list-disc space-y-2 px-9 py-4 text-[14px] text-[var(--text-secondary)]">
                {s.items.map((t) => <li key={t}>{t}</li>)}
              </ul>
            </Panel>
          ))}
        </div>
        <div className="space-y-6">
          <Panel>
            <PanelHeader title="Qo'llab-quvvatlash" />
            <div className="space-y-3 px-5 py-4 text-[14px] text-[var(--text-secondary)]">
              <p>Savol, to&apos;lov yoki moderatsiya bo&apos;yicha IlmIldizi Telegram botiga yozing.</p>
              <a href={SUPPORT_BOT} target="_blank" rel="noopener noreferrer" className="font-semibold text-[var(--brand-text)] underline">@ilmildiziuz_bot</a>
            </div>
          </Panel>
          <Panel>
            <PanelHeader title="Shartnoma va maxfiylik" />
            <p className="px-5 py-4 text-[13px] text-[var(--text-muted)]">
              Reklama shartnomasi (oferta) va maxfiylik siyosati matni yuridik tasdiqdan keyin shu yerda e&apos;lon qilinadi.
            </p>
          </Panel>
        </div>
      </div>
    </>
  );
}
