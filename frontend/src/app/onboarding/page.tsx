'use client';

import { useState, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Check, ArrowRight, ArrowLeft } from 'lucide-react';
import { motion } from 'motion/react';
import { apiFetch } from '@/lib/api-client';
import { REGIONS, REGION_REWARD_COINS } from '@/lib/regions';
import type { SprintSubject } from '@/types/sprint';
import { cn } from '@/lib/utils';
import DopamineOnboarding from '@/components/growth/DopamineOnboarding';
import Ildizbek from '@/components/ildizbek/Ildizbek';
import type { IldizbekMood } from '@/lib/ildizbek';

const STEPS: { badge: string; chip: string; mood: IldizbekMood; title: string; mark: string; description: string; points: string[] }[] = [
  {
    badge: 'ILMIY GAMIFIKATSIYA',
    chip: 'DTM · Milliy sertifikat',
    mood: 'hero',
    title: "Har bir to'g'ri javob — bilim ildizingizni mustahkamlaydi",
    mark: 'bilim ildizingizni',
    description:
      "Tarix, Milliy Sertifikat va BBA imtihonlariga tayyorlanishda XP to'plang, darajalarni oching, streak (ketma-ketlik) saqlang va do'stlar bilan bellashing.",
    points: [
      'Haqiqiy Milliy Sertifikat formatidagi savollar',
      "AI xatolar tahlili va shaxsiy o'rganish yo'l xaritasi",
    ],
  },
  {
    badge: 'BATTLE ARENA & MENTOR',
    chip: '1v1 Arena',
    mood: 'proud',
    title: 'Jonli duellar va 24/7 shaxsiy AI Mentor',
    mark: 'AI Mentor',
    description:
      "Boshqa abituriyentlar bilan 1v1 intellektual janglarda kuch sinashing, tangalar yuting va avatar ramkalarini kolleksiya qiling.",
    points: [
      "Mini-o'yinlar: Xronologiya, Xarita va Tarixiy Shaxsni topish",
      'Imtihon topshirish uchun eng aniq prognoz sertifikat balli',
    ],
  },
  {
    badge: '3 DAQIQALIK ILK SINOV',
    chip: '7 ta savol',
    mood: 'reading',
    title: 'Fanni tanlang va darajangizni aniqlang',
    mark: 'darajangizni',
    description:
      "Qaysi fandan imtihon topshirasiz? Tanlang — o'sha fan bo'yicha 7 ta savollik ekspress diagnostikadan o'tib, qaysi mavzularni takrorlash kerakligini bilib oling.",
    points: [
      "7 ta adaptiv savol (Oson -> O'rtacha -> Qiyin)",
      "Natija darhol: to'g'ri javoblar soni va daraja",
      'Kuchli va zaif mavzularingizning lahzalik tahlili',
    ],
  },
];

export default function OnboardingPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [currentStep, setCurrentStep] = useState(0);
  const [showBlitz, setShowBlitz] = useState(() => searchParams.get('mode') === 'blitz');
  // Diagnostika qaysi fandan bo'lishi — foydalanuvchi o'zi tanlaydi (hamma ham Tarixdan emas).
  const [subjects, setSubjects] = useState<SprintSubject[]>([]);
  const [chosenSubject, setChosenSubject] = useState<string>(searchParams.get('subject') || '');
  // Ixtiyoriy: viloyat — viloyat reytingi va hududiy takliflar uchun. Server ro'yxatdan tashqari qiymatni rad etadi.
  const [chosenRegion, setChosenRegion] = useState<string>('');

  useEffect(() => {
    apiFetch<{ ok: boolean; subjects: SprintSubject[] }>('/api/v1/sprint/subjects/')
      .then((res) => {
        const list = (res?.subjects || []).filter((s) => s.slug && s.slug !== 'all');
        setSubjects(list);
        setChosenSubject((prev) => prev || list.find((s) => s.is_available)?.slug || list[0]?.slug || '');
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (searchParams.get('mode') === 'blitz') {
      setShowBlitz(true);
    }
  }, [searchParams]);

  async function complete() {
    await apiFetch('/api/auth/onboarding-complete/', {
      method: 'POST',
      body: JSON.stringify({ subject: chosenSubject || searchParams.get('subject') || undefined }),
    }).catch(() => {});
    router.push('/dashboard');
  }

  function handleNext() {
    if (currentStep < STEPS.length - 1) {
      setCurrentStep(currentStep + 1);
    } else {
      if (chosenRegion) {
        apiFetch('/api/auth/profile/', { method: 'PATCH', body: JSON.stringify({ region: chosenRegion }) }).catch(() => {});
      }
      setShowBlitz(true);
    }
  }

  const urlSubject = chosenSubject || searchParams.get('subject') || undefined;

  // 7-Savollik Dofamin Onboarding
  if (showBlitz) {
    return (
      <div className="theme-pastel min-h-screen w-full">
        <main className="page-shell-focus mx-auto w-full space-y-5 p-3 pb-14 sm:p-5 lg:p-6">
        <DopamineOnboarding
          subject={urlSubject}
          onComplete={async () => {
            await apiFetch('/api/auth/onboarding-complete/', {
              method: 'POST',
              body: JSON.stringify({ subject: urlSubject }),
            }).catch(() => {});
            router.push(urlSubject ? `/sprint?subject=${urlSubject}&count=10` : '/sprint?subject=tarix&count=10');
          }}
        />
        </main>
      </div>
    );
  }

  const step = STEPS[currentStep];
  const isLast = currentStep === STEPS.length - 1;
  const [before, after] = step.title.split(step.mark);

  return (
    <div className="theme-pastel flex min-h-[100svh] w-full flex-col overflow-x-clip !bg-lilac p-5">
      <header className="mx-auto flex w-full max-w-md items-center justify-between gap-3 lg:max-w-5xl">
        <div className="flex items-center gap-1.5">
          {STEPS.map((_, idx) => (
            <button
              key={idx}
              type="button"
              aria-label={`${idx + 1}-qadam`}
              onClick={() => setCurrentStep(idx)}
              className={cn('h-1.5 cursor-pointer rounded-full transition-all', idx === currentStep ? 'w-7 bg-ink' : 'w-2.5 bg-black/20 dark:bg-white/25')}
            />
          ))}
        </div>
        <button type="button" onClick={complete} className="cursor-pointer py-2 text-sm font-bold">
          O&apos;tkazib yuborish
        </button>
      </header>

      <div className="mx-auto my-auto grid w-full max-w-md items-center gap-6 py-6 lg:max-w-5xl lg:grid-cols-2 lg:gap-14">
        <div className="relative mx-auto w-full max-w-[300px] lg:max-w-[360px]">
          <div className="flex aspect-[4/5] items-end justify-center overflow-hidden rounded-t-full rounded-b-[40px] border-[20px] border-white/90 bg-white/50 dark:border-white/10 dark:bg-white/5">
            <Ildizbek key={step.mood} mood={step.mood} size={260} className="!size-[92%]" />
          </div>
          <span className="absolute -left-2 top-[18%] -rotate-6 rounded-2xl bg-butter px-3.5 py-2 text-[13px] font-bold">{step.chip}</span>
          <span className="absolute -right-2 bottom-[14%] rotate-3 rounded-2xl bg-mint px-3.5 py-2 text-[13px] font-bold lowercase">{step.badge}</span>
        </div>

        <motion.div key={currentStep} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
          <h1 className="ps-display text-[2.25rem] leading-[1.08]">
            {before}
            <mark className="rounded-xl bg-butter px-1.5 text-inherit">{step.mark}</mark>
            {after}
          </h1>
          <p className="mt-3 text-[15px] leading-relaxed text-[var(--text-secondary)]">{step.description}</p>

          <ul className="mt-4 space-y-2">
            {step.points.map((pt) => (
              <li key={pt} className="flex items-center gap-3 rounded-2xl bg-[var(--surface-card)] p-2.5 pr-4">
                <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-ink text-white">
                  <Check className="size-4 stroke-[3]" />
                </span>
                <span className="text-[13px] font-semibold">{pt}</span>
              </li>
            ))}
          </ul>

          {isLast && (
            <div className="mt-5">
              <p className="text-[13px] font-bold">Qaysi fandan boshlaysiz?</p>
              {subjects.length === 0 ? (
                <p className="mt-2 rounded-2xl bg-[var(--surface-card)] px-4 py-3 text-[13px] text-[var(--text-muted)]">Fanlar yuklanmoqda…</p>
              ) : (
                <div className="mt-2 flex flex-wrap gap-2">
                  {subjects.map((sub) => (
                    <button
                      key={sub.slug}
                      type="button"
                      disabled={!sub.is_available}
                      onClick={() => setChosenSubject(sub.slug)}
                      className={cn(
                        'cursor-pointer rounded-full px-4 py-2 text-[13px] font-bold disabled:cursor-not-allowed disabled:opacity-40',
                        chosenSubject === sub.slug ? 'bg-ink text-white' : 'bg-[var(--surface-card)]'
                      )}
                    >
                      {sub.name} · {sub.questions_count}
                    </button>
                  ))}
                </div>
              )}
              <p className="mt-4 text-[13px] font-bold">
                Qaysi viloyatdansiz? <span className="font-medium">(ixtiyoriy · +{REGION_REWARD_COINS} tanga)</span>
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {REGIONS.map((r) => (
                  <button
                    key={r}
                    type="button"
                    onClick={() => setChosenRegion(chosenRegion === r ? '' : r)}
                    className={cn('cursor-pointer rounded-full px-3.5 py-1.5 text-[13px] font-bold', chosenRegion === r ? 'bg-ink text-white' : 'bg-[var(--surface-card)]')}
                  >
                    {r}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="mt-6 flex items-center gap-3">
            {currentStep > 0 && (
              <button type="button" onClick={() => setCurrentStep(currentStep - 1)} aria-label="Orqaga" className="flex size-14 shrink-0 cursor-pointer items-center justify-center rounded-full bg-[var(--surface-card)]">
                <ArrowLeft className="size-5" />
              </button>
            )}
            <button
              type="button"
              onClick={handleNext}
              disabled={isLast && !chosenSubject}
              className="flex min-h-16 flex-1 cursor-pointer items-center gap-3 rounded-full bg-ink p-2 pr-5 text-left text-[15px] font-bold text-white disabled:opacity-60"
            >
              <span className="flex size-12 shrink-0 items-center justify-center rounded-full bg-lilac text-[var(--text-primary)]">
                <ArrowRight className="size-5" />
              </span>
              {isLast
                ? `${subjects.find((x) => x.slug === chosenSubject)?.name ?? ''} bo'yicha diagnostikani boshlash`.trim()
                : 'Keyingisi'}
            </button>
          </div>
          {isLast && <p className="mt-3 text-center text-xs font-semibold">Taxminan 3 daqiqa · natija darhol chiqadi</p>}
        </motion.div>
      </div>
    </div>
  );
}
