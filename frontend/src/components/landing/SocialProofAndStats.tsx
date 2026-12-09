'use client';

const STATS = [
  { value: 'BMB & Sertifikat', label: 'Rasmiy format', sub: 'Standart mezonlar asosida' },
  { value: 'DTM · MS · CEFR', label: 'Uch imtihon formati', sub: 'Bitta platformada' },
  { value: '24/7', label: 'AI Mentor yordami', sub: 'Darslik iqtiboslari bilan' },
  { value: '15 daqiqa', label: 'Kunlik mashq uchun yetarli', sub: 'Qisqa, lekin har kuni' },
];

/* Bu yerda ilgari qo'lda yozilgan "o'quvchi sharhlari" (ism, OTM, ball) turardi. Ular
   haqiqiy ma'lumotga bog'lanmagan edi; haqiqiy, admin tanlagan sharhlar
   WeeklyLeaderboardSection'da /api/dashboard/landing-reviews/ dan keladi. */
export default function SocialProofAndStats() {
  return (
    <section className="relative mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      {/* 1. Ko'rsatkichlar — rangli plitkalar */}
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {STATS.map((stat, idx) => {
          const tone = [
            'bg-[var(--ps-purple)] text-white',
            'bg-[var(--ps-orange)] text-[var(--ps-ink)]',
            'bg-[var(--ps-green)] text-white',
            'bg-[var(--ps-blue)] text-[var(--ps-ink)]',
          ][idx % 4];
          return (
            <div key={stat.label} className={`relative flex min-h-[170px] flex-col justify-between overflow-hidden rounded-card p-5 sm:p-6 ${tone}`}>
              <span aria-hidden className="absolute -right-8 -top-8 size-28 rounded-full bg-white/20" />
              <span className="relative font-[family-name:var(--font-grotesk)] text-[28px] font-bold leading-[1.05] tracking-[-0.03em] sm:text-[36px]">
                {stat.value}
              </span>
              <div className="relative mt-4">
                <p className="text-[14px] font-bold">{stat.label}</p>
                <p className="mt-0.5 text-[12px] font-semibold opacity-75">{stat.sub}</p>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
