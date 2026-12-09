'use client';

/* Statistika sahifasi bloklari (ilgari Profil sahifasida edi). Ma'lumot: /api/analytics/. */
import Link from 'next/link';
import { AlertTriangle, ArrowRight, ArrowUpRight, BookOpen, Check, CheckCircle2, Clock, ThumbsUp, Zap } from 'lucide-react';
import { cn } from '@/lib/utils';
import { soundFX } from '@/lib/soundFX';
import { tgHaptic } from '@/lib/telegram';

export type MasteryData = {
  accuracy_breakdown?: { correct: number; wrong: number; skipped: number };
  mastery?: {
    subjects?: { id?: number; name: string; mastery: number; color: string; answered?: number }[];
    weak?: string[];
    strong?: string[];
  };
};

function getGradeLetter(pct: number) {
  if (pct >= 90) return 'A+';
  if (pct >= 80) return 'A';
  if (pct >= 70) return 'B+';
  if (pct >= 60) return 'B';
  return 'C';
}

export function StrongWeakCards({ data }: { data: MasteryData }) {
  return (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {/* A. Kuchli mavzular */}
                <section className="ps-card relative overflow-hidden !rounded-hero p-6">
                  <div aria-hidden className="pointer-events-none absolute -right-12 -top-12 size-36 rounded-full bg-[var(--ps-green)] opacity-15" />
                  <div className="relative flex items-start justify-between gap-4">
                    <div className="flex items-center gap-3">
                      <span className="inline-flex size-12 shrink-0 items-center justify-center rounded-full bg-[var(--ps-green)] text-white">
                        <ThumbsUp className="size-5" />
                      </span>
                      <div>
                        <h3 className="ps-display text-[22px]">Kuchli mavzular</h3>
                        <p className="mt-0.5 text-[12px] text-[var(--text-muted)]">80%+ aniqlik bilan o&apos;zlashtirilgan</p>
                      </div>
                    </div>
                    <p className="ps-num text-[40px] leading-none text-[var(--ps-green)]">{data?.mastery?.strong?.length || 0}</p>
                  </div>

                  <div className="relative mt-5 flex flex-wrap gap-2">
                    {data?.mastery?.strong && data.mastery.strong.length > 0 ? (
                      data.mastery.strong.map((topicName, idx) => (
                        <span
                          key={`strong-${idx}`}
                          className="inline-flex items-center gap-1.5 rounded-full bg-[var(--ps-green)] py-1.5 pl-1.5 pr-3.5 text-[12.5px] font-bold text-white"
                        >
                          <span className="inline-flex size-6 items-center justify-center rounded-full bg-white/25">
                            <Check className="size-3.5 stroke-[3]" />
                          </span>
                          {topicName}
                        </span>
                      ))
                    ) : (
                      <p className="w-full rounded-tile bg-[var(--ps-neutral)] px-4 py-5 text-center text-[13px] text-[var(--text-muted)]">
                        Hozircha aniqlanmagan. Testlar yechib, kuchli mavzularingizni shakllantiring!
                      </p>
                    )}
                  </div>
                </section>

                {/* B. Qiynalgan mavzular */}
                <section className="ps-card relative overflow-hidden !rounded-hero p-6">
                  <div aria-hidden className="pointer-events-none absolute -right-12 -top-12 size-36 rounded-full bg-[var(--ps-coral)] opacity-15" />
                  <div className="relative flex items-start justify-between gap-4">
                    <div className="flex items-center gap-3">
                      <span className="inline-flex size-12 shrink-0 items-center justify-center rounded-full bg-[var(--ps-coral)] text-white">
                        <AlertTriangle className="size-5" />
                      </span>
                      <div>
                        <h3 className="ps-display text-[22px]">Qiynalgan mavzular</h3>
                        <p className="mt-0.5 text-[12px] text-[var(--text-muted)]">Ko&apos;p xato qilingan, takrorlash zarur</p>
                      </div>
                    </div>
                    <p className="ps-num text-[40px] leading-none text-[var(--ps-coral)]">{data?.mastery?.weak?.length || 0}</p>
                  </div>

                  <div className="relative mt-5 flex flex-wrap gap-2">
                    {data?.mastery?.weak && data.mastery.weak.length > 0 ? (
                      data.mastery.weak.map((topicName, idx) => (
                        <Link
                          key={`weak-${idx}`}
                          href="/sprint"
                          onClick={() => { soundFX.click(); tgHaptic('medium'); }}
                          className="group inline-flex cursor-pointer items-center gap-2 rounded-full bg-[var(--ps-neutral)] py-1.5 pl-3.5 pr-1.5 text-[12.5px] font-bold text-[var(--text-primary)] transition-transform hover:-translate-y-0.5"
                        >
                          {topicName}
                          <span className="inline-flex items-center gap-1 rounded-full bg-[var(--ps-coral)] px-2.5 py-1 text-[11px] text-white">
                            Qasos <ArrowRight className="size-3 transition-transform group-hover:translate-x-0.5" />
                          </span>
                        </Link>
                      ))
                    ) : (
                      <p className="w-full rounded-tile bg-[var(--ps-neutral)] px-4 py-5 text-center text-[13px] text-[var(--text-muted)]">
                        Ajoyib natija! Hozircha jiddiy oqsayotgan zaif mavzular aniqlanmadi.
                      </p>
                    )}
                  </div>
                </section>
              </div>
  );
}

export function SubjectsGrowthCard({ data }: { data: MasteryData }) {
  return (
              <section className="ps-card relative overflow-hidden !rounded-hero p-6 sm:p-8">
                <div aria-hidden className="pointer-events-none absolute -right-16 -top-16 size-48 rounded-full bg-[var(--ps-blue)] opacity-20" />
                <div className="relative flex flex-wrap items-end justify-between gap-4">
                  <div>
                    <p className="ps-eyebrow text-[var(--text-muted)]">Fanlar</p>
                    <h3 className="ps-display mt-2 text-[28px] sm:text-[36px]">
                      Fanlar bo&apos;yicha <span className="text-[var(--ps-purple)]">o&apos;sish</span>
                    </h3>
                    <p className="mt-2 text-[13px] text-[var(--text-muted)]">Har bir fan bo&apos;yicha o&apos;zlashtirish foizi va yechilgan savollar.</p>
                  </div>
                  <div className="text-right">
                    <p className="ps-num text-[40px] sm:text-[48px]">{data?.mastery?.subjects?.length || 0}</p>
                    <p className="text-[11px] font-semibold text-[var(--text-muted)]">ta fan faol</p>
                  </div>
                </div>

                <div className="relative mt-6">
                  {(!data?.mastery?.subjects || data.mastery.subjects.length === 0) ? (
                    <div className="flex flex-col items-center gap-3 rounded-card bg-[var(--ps-neutral)] p-8 text-center">
                      <span className="inline-flex size-14 items-center justify-center rounded-full bg-[var(--ps-blue)] text-[var(--ps-ink-solid)]">
                        <BookOpen className="size-6" />
                      </span>
                      <p className="text-[15px] font-bold">Hali fanlar bo&apos;yicha ma&apos;lumot yo&apos;q</p>
                      <p className="max-w-md text-[13px] text-[var(--text-muted)]">
                        Test yoki sprintlarni yechishni boshlang — har bir fanning o&apos;zlashtirilish dinamikasi bu yerda aks etadi.
                      </p>
                      <Link href="/sprint" className="ps-btn ps-btn-ink mt-1">
                        Birinchi mashqni boshlash
                        <span className="ps-btn-arrow"><ArrowUpRight className="size-4" /></span>
                      </Link>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {data.mastery.subjects.map((sub, idx) => {
                        const color = sub.color || 'var(--ps-purple)';
                        const status = sub.mastery >= 75 ? 'Yuqori daraja' : sub.mastery >= 50 ? "O'rtacha" : "E'tibor zarur";
                        const statusTone = sub.mastery >= 75 ? 'bg-[var(--ps-green)] text-white' : sub.mastery >= 50 ? 'bg-[var(--ps-orange)] text-[var(--ps-ink-solid)]' : 'bg-[var(--ps-coral)] text-white';
                        return (
                          <div
                            key={`sub-${idx}`}
                            className="flex items-center gap-4 rounded-card bg-[var(--ps-neutral)] p-4 transition-transform hover:-translate-y-0.5"
                          >
                            <span
                              className="relative inline-flex size-14 shrink-0 items-center justify-center rounded-full text-[20px] font-black text-white"
                              style={{ backgroundColor: color }}
                            >
                              {getGradeLetter(sub.mastery)}
                            </span>
                            <div className="min-w-0 flex-1">
                              <div className="flex items-center justify-between gap-2">
                                <p className="truncate text-[15px] font-bold">{sub.name}</p>
                                <p className="ps-num shrink-0 text-[22px] leading-none">{sub.mastery}<span className="text-[0.55em] text-[var(--text-faint)]">%</span></p>
                              </div>
                              <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-[var(--ds-track)]">
                                <div
                                  className="h-full rounded-full transition-[width] duration-700"
                                  style={{ width: `${Math.max(3, Math.min(100, sub.mastery))}%`, backgroundColor: color }}
                                />
                              </div>
                              <div className="mt-2 flex items-center justify-between gap-2 text-[11.5px]">
                                <span className="font-semibold text-[var(--text-muted)]">{sub.answered || 0} ta savol</span>
                                <span className={cn('rounded-full px-2 py-0.5 font-bold', statusTone)}>{status}</span>
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
                    <p className="text-[12.5px] text-[var(--text-muted)]">Zaif fanlarni tezkor mashq bilan mustahkamlang.</p>
                    <Link href="/sprint" className="ps-btn ps-btn-ink">
                      <Zap className="size-4 text-[var(--ps-orange)]" />
                      Fokus &amp; Qasos mashqi
                      <span className="ps-btn-arrow"><ArrowUpRight className="size-4" /></span>
                    </Link>
                  </div>
                </div>
              </section>
  );
}

export function AnswerBalanceCard({ data }: { data: MasteryData }) {
              
                const correct = data.accuracy_breakdown?.correct || 0;
                const wrong = data.accuracy_breakdown?.wrong || 0;
                const skipped = data.accuracy_breakdown?.skipped || 0;
                const totalAnswers = correct + wrong + skipped || 1;
                const correctPct = Math.round((correct / totalAnswers) * 100);
                const wrongPct = Math.round((wrong / totalAnswers) * 100);
                const skippedPct = Math.max(0, 100 - correctPct - wrongPct);

                return (
                  <section className="ps-card relative overflow-hidden !rounded-hero p-6 sm:p-8">
                    <div aria-hidden className="pointer-events-none absolute -left-12 -bottom-12 size-40 rounded-full bg-[var(--ps-green)] opacity-15" />
                    <div className="relative flex flex-wrap items-end justify-between gap-4">
                      <div>
                        <p className="ps-eyebrow text-[var(--text-muted)]">Javoblar</p>
                        <h3 className="ps-display mt-2 text-[28px] sm:text-[36px]">
                          To&apos;g&apos;rilik <span className="text-[var(--ps-green)]">balansi</span>
                        </h3>
                      </div>
                      <div className="text-right">
                        <p className="ps-num text-[40px] text-[var(--ps-green)] sm:text-[48px]">{correctPct}%</p>
                        <p className="text-[11px] font-semibold text-[var(--text-muted)]">{correct + wrong + skipped} ta javobdan</p>
                      </div>
                    </div>

                    <div className="relative mt-6 flex h-5 w-full gap-1 overflow-hidden rounded-full">
                      {correctPct > 0 && <div style={{ width: `${correctPct}%` }} className="rounded-full bg-[var(--ps-green)] transition-all duration-500" title={`To'g'ri: ${correct} ta (${correctPct}%)`} />}
                      {wrongPct > 0 && <div style={{ width: `${wrongPct}%` }} className="rounded-full bg-[var(--ps-coral)] transition-all duration-500" title={`Xato: ${wrong} ta (${wrongPct}%)`} />}
                      {skippedPct > 0 && <div style={{ width: `${skippedPct}%` }} className="rounded-full bg-[var(--ds-track)] transition-all duration-500" title={`Qoldirilgan: ${skipped} ta`} />}
                    </div>

                    <div className="relative mt-5 grid grid-cols-3 gap-3">
                      {[
                        { label: "To'g'ri", value: correct, pct: correctPct, icon: CheckCircle2, tone: 'bg-[var(--ps-green)] text-white' },
                        { label: 'Xato', value: wrong, pct: wrongPct, icon: AlertTriangle, tone: 'bg-[var(--ps-coral)] text-white' },
                        { label: "O'tkazilgan", value: skipped, pct: skippedPct, icon: Clock, tone: 'bg-[var(--ps-neutral)] text-[var(--text-primary)]' },
                      ].map((r) => {
                        const Icon = r.icon;
                        return (
                          <div key={r.label} className={cn('relative overflow-hidden rounded-card p-4', r.tone)}>
                            <span aria-hidden className="absolute -right-5 -top-5 size-16 rounded-full bg-white/15" />
                            <div className="relative flex items-center justify-between">
                              <span className="text-[12px] font-bold opacity-85">{r.label}</span>
                              <Icon className="size-4 opacity-80" />
                            </div>
                            <p className="ps-num relative mt-2 text-[30px] leading-none sm:text-[34px]">{r.value}</p>
                            <p className="relative mt-1 text-[11.5px] font-semibold opacity-70">{r.pct}% ulush</p>
                          </div>
                        );
                      })}
                    </div>
                  </section>
                );
              
}
