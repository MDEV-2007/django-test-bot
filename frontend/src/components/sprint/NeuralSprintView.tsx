'use client';

import React from 'react';
import Link from 'next/link';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Zap, Flame, Trophy, Sparkles, X, ChevronRight,
  RotateCcw, AlertTriangle, Lightbulb,
  CheckCircle2, XCircle, ShieldAlert, Award, ArrowRight,
  Hourglass, Brain, Coins
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { apiFetch } from '@/lib/api-client';
import { toast } from 'sonner';
import SosAskButton from '@/components/common/SosAskButton';
import SafeHtml from '@/components/SafeHtml';
import { soundFX } from '@/lib/soundFX';
import { HelpCircle, Loader2 } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { cn, formatRichText } from '@/lib/utils';
import type { QuestionItem, QuestionOption, SprintSessionSummary } from '@/types/sprint';
import { useNeuralSprint } from '@/hooks/useNeuralSprint';
import AiExplanationNote from '@/components/AiExplanationNote';

interface NeuralSprintViewProps {
  questions: QuestionItem[];
  /** Server sprint sessiyasi; null bo'lsa oflayn zaxira rejimi. */
  sessionId?: number | null;
  initialDtmScore?: number | null;
  initialTopicMastery?: number;
  topicTitle?: string;
  onExit?: () => void;
  onFinish?: (summary: SprintSessionSummary) => void;
}

const OPTION_LABELS = ['A', 'B', 'C', 'D', 'E', 'F'];

export default function NeuralSprintView({
  questions,
  sessionId = null,
  initialDtmScore = null,
  initialTopicMastery = 45,
  topicTitle = "O'zbekiston Tarixi",
  onExit,
  onFinish,
}: NeuralSprintViewProps) {
  const [isSharingSprint, setIsSharingSprint] = React.useState(false);
  const [isSendingSos, setIsSendingSos] = React.useState(false);

  const handleShareSprintAchievement = async () => {
    setIsSharingSprint(true);
    try {
      await apiFetch('/api/learning/feed/create-auto/', {
        method: 'POST',
        body: JSON.stringify({
          post_type: 'achievement',
          title: `⚡ ${topicTitle} Fokus Sprintida ${stats.correct}/${stats.correct + stats.wrong} natija!`,
          caption: `Bugun ${topicTitle} bo'yicha tezkor mashq qildim. Aniqlik: ${scorePredictor.topicMasteryPercentage}%. Kim 1v1 duelga tayyor? 🔥`,
          subject_name: topicTitle,
          subject_slug: topicTitle.toLowerCase().replace(/\s+/g, '-'),
          score: stats.correct,
          correct_count: stats.correct,
          total_questions: stats.correct + stats.wrong,
        }),
      });
      soundFX.fanfare();
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('stories_updated'));
      }
      toast.success("🔥 Natijangiz Hamjamiyat va Story'ga avtomatik joylandi! +15 XP");
    } catch (err: any) {
      toast.error(err.message || "Lentaga joylashda xatolik yuz berdi");
    } finally {
      setIsSharingSprint(false);
    }
  };

  const handleAskCommunitySOS = async () => {
    if (!currentQuestion) return;
    setIsSendingSos(true);
    try {
      // Server savolni o'zi yuklaydi: klient yuborgan matn/to'g'ri javobga tayanmaymiz.
      await apiFetch('/api/learning/feed/sos/', {
        method: 'POST',
        body: JSON.stringify({
          question_id: Number(currentQuestion.originalQuestionId ?? currentQuestion.id),
          source: 'sprint',
        }),
      });
      soundFX.fanfare();
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('stories_updated'));
      }
      toast.success("🙋‍♂️ Savol Hamjamiyat va Story'ga SOS bo'lib tushdi! Bilimdonlar javob berishmoqda.");
      dismissExplanation();
    } catch (err: any) {
      toast.error(err.message || "Lentaga so'rov yuborishda xatolik yuz berdi");
    } finally {
      setIsSendingSos(false);
    }
  };

  const {
    currentQuestion,
    currentIndex,
    totalQuestions,
    selectedOptionId,
    feedbackStatus,
    isVerifying,
    isFinished,

    activeExplanation,
    isExplainingLoading,
    isExplanationOpen,
    dismissExplanation,

    scorePredictor,
    combo,
    stats,

    revengeQueueCount,
    nextRevengeDistance,
    isCurrentRevenge,

    isLossAversionOpen,
    requestQuit,
    confirmQuit,
    cancelQuit,

    selectOption,
  } = useNeuralSprint({
    initialQuestions: questions,
    sessionId,
    initialDtmScore,
    initialTopicMastery,
    topicTitle,
    onFinish,
  });

  const handleSafeExit = () => {
    if (requestQuit()) {
      if (onExit) onExit();
    }
  };

  const handleConfirmedExit = () => {
    confirmQuit();
    if (onExit) onExit();
  };

  // ─────────────────────────────────────────────────────────────
  // 1. SPRINT YAKUNI (Zero Dead-Ends Autoplay Natija Ekrani)
  // ─────────────────────────────────────────────────────────────
  if (isFinished) {
    const hasMistakes = stats.wrong > 0;

    return (
      <div className="relative min-h-[90vh] flex flex-col items-center justify-center p-4 sm:p-6 text-foreground">
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 15 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          transition={{ duration: 0.35, ease: 'easeOut' }}
          className="w-full max-w-xl mx-auto rounded-3xl border border-border/80 bg-card/95 backdrop-blur-xl p-6 sm:p-8 shadow-2xl space-y-6 text-center"
        >
          {/* Yuqori G'alaba nuri va nishoni */}
          <div className="relative mx-auto size-20 rounded-3xl bg-gradient-to-tr from-amber-500/20 via-primary/20 to-emerald-500/20 border border-primary/30 flex items-center justify-center shadow-lg shadow-primary/10">
            <Trophy className="size-10 text-amber-500 animate-bounce" />
            <Sparkles className="absolute -top-1 -right-1 size-5 text-amber-400 animate-pulse" />
          </div>

          <div className="space-y-1.5">
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight bg-gradient-to-r from-foreground via-foreground to-foreground/70 bg-clip-text">
              Fokus Sprinti Yakunlandi!
            </h2>
            <p className="text-xs sm:text-sm text-muted-foreground">
              Miyangiz yangi neyron zanjirlarini muvaffaqiyatli bog&apos;ladi
            </p>
          </div>

          {/* KPI Kartochkalari */}
          <div className={cn('grid grid-cols-2 gap-2.5', scorePredictor.currentScore != null ? 'sm:grid-cols-4' : 'sm:grid-cols-3')}>
            <div className="p-3 rounded-2xl bg-muted/40 border border-border/60">
              <span className="text-[12px] font-bold uppercase tracking-wider text-muted-foreground">To&apos;g&apos;ri</span>
              <p className="text-xl font-bold text-emerald-500 mt-0.5">{stats.correct}</p>
            </div>
            <div className="p-3 rounded-2xl bg-muted/40 border border-border/60">
              <span className="text-[12px] font-bold uppercase tracking-wider text-muted-foreground">Qasos G&apos;alabasi</span>
              <p className="text-xl font-bold text-amber-500 mt-0.5">+{stats.revengeSolved}</p>
            </div>
            {scorePredictor.currentScore != null && (
              <div className="p-3 rounded-2xl bg-muted/40 border border-border/60">
                <span className="text-[12px] font-bold uppercase tracking-wider text-muted-foreground">DTM prognoz</span>
                <p className="text-xl font-bold text-primary mt-0.5">{scorePredictor.currentScore}</p>
              </div>
            )}
            <div className="p-3 rounded-2xl bg-muted/40 border border-border/60">
              <span className="text-[12px] font-bold uppercase tracking-wider text-muted-foreground">Aniqlik</span>
              <p className="text-xl font-bold text-amber-400 mt-0.5">{scorePredictor.topicMasteryPercentage}%</p>
            </div>
          </div>

          {/* ─── ZERO DEAD-ENDS: Keyingi Bosqich Tramplini (CTA) ─── */}
          <div className="pt-2 space-y-3 text-left">
            <span className="inline-flex items-center gap-1.5 text-[12px] font-bold uppercase tracking-wider text-primary">
              <Sparkles className="size-3.5 text-primary" /> Keyingi Qadam (Avtopilot Oqimi)
            </span>

            {/* Kunlik Marafon: 1-Qadam (Sprint) yopildi — keyingi qadamga avtopilot */}
            <div className="flex items-center gap-2 text-[12px] font-bold text-muted-foreground">
              <CheckCircle2 className="size-3.5 text-emerald-500" />
              <span>Kunlik Marafon: 1/3-Qadam yakunlandi</span>
            </div>

            {hasMistakes ? (
              // 1-Qadam -> 2-Qadam: Xatolarni Tozalash
              <Card className="p-4 rounded-2xl border-2 border-primary/40 bg-gradient-to-r from-primary/10 via-primary/5 to-amber-500/10 shadow-lg space-y-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Badge className="bg-rose-500/20 text-rose-600 dark:text-rose-400 border border-rose-500/30 text-[12px] font-bold">
                      {stats.wrong} ta xato
                    </Badge>
                    <span className="text-xs font-bold text-foreground">Xatolarni tozalash vaqti</span>
                  </div>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Xatolaringiz Aqlli Xatolar Daftariga tushdi. Ularni hozir yopsangiz, mavzu mustahkamlanadi.
                  </p>
                </div>
                <Button
                  asChild
                  className="w-full min-h-11 h-auto py-2.5 rounded-xl bg-gradient-to-r from-primary to-amber-500 hover:from-primary/90 hover:to-amber-500/90 text-white font-bold text-xs shadow-md shadow-primary/25 gap-2 cursor-pointer whitespace-normal"
                >
                  <Link href="/tests/revision">
                    <span>🧹 2-Qadamga O&apos;tish: Xatolarni Tozalash (1.5x Combo)</span>
                    <ArrowRight className="size-4 ml-auto shrink-0" />
                  </Link>
                </Button>
              </Card>
            ) : (
              // 0 ta xato: to'g'ridan-to'g'ri 3-Qadam (Arena)
              <Card className="p-4 rounded-2xl border-2 border-amber-500/40 bg-gradient-to-r from-amber-500/15 via-primary/10 to-emerald-500/10 shadow-lg space-y-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Badge className="bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30 text-[12px] font-bold">
                      0 ta xato
                    </Badge>
                    <span className="text-xs font-bold text-foreground">Tozalash shart emas</span>
                  </div>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Bitta ham xato qilmadingiz — 2-Qadamni o&apos;tkazib, to&apos;g&apos;ridan-to&apos;g&apos;ri Arenaga chiqing.
                  </p>
                </div>
                <Button
                  asChild
                  className="w-full min-h-11 h-auto py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-emerald-600 hover:from-amber-600 hover:to-emerald-700 text-white font-bold text-xs shadow-md shadow-amber-500/25 gap-2 cursor-pointer whitespace-normal"
                >
                  <Link href="/battles">
                    <span>⚔️ Ideal natija! 3-Qadam: 1v1 Arena Dueliga Kirish (2.0x Combo)</span>
                    <ArrowRight className="size-4 ml-auto shrink-0" />
                  </Link>
                </Button>
              </Card>
            )}

            {/* Ikkilamchi (xira) tugmalar */}
            <div className="pt-2 flex flex-col sm:flex-row gap-2 justify-center">
              <Button
                variant="ghost"
                size="sm"
                onClick={onExit}
                className="text-xs gap-1.5 rounded-xl cursor-pointer text-muted-foreground hover:text-foreground"
              >
                <RotateCcw className="size-3.5" />
                <span>Yana sprint / boshqa fan</span>
              </Button>
              <Button
                asChild
                variant="ghost"
                size="sm"
                className="text-xs text-muted-foreground hover:text-foreground cursor-pointer rounded-xl"
              >
                <Link href="/dashboard">Bosh sahifaga qaytish</Link>
              </Button>
            </div>
          </div>
        </motion.div>
      </div>
    );
  }

  // ─────────────────────────────────────────────────────────────
  // 2. ASOSIY SPRINT INTERFEYSI
  // ─────────────────────────────────────────────────────────────
  return (
    <div className="relative min-h-[92vh] flex flex-col justify-between max-w-2xl mx-auto px-3.5 py-2.5 sm:py-4">
      {/* ─── A. JONLI BAROMETR HEADER (Top HUD) ─── */}
      <header className="ps-runner-bar sticky top-2 z-30 mb-5 rounded-card p-3 sm:top-3">
        <div className="flex items-center justify-between gap-2.5 mb-2.5">
          {/* Chiqish tugmasi */}
          <button
            type="button"
            onClick={handleSafeExit}
            aria-label="Sprintdan chiqish"
            className="ps-runner-icon flex size-10 shrink-0 cursor-pointer items-center justify-center rounded-full transition-transform hover:rotate-90"
          >
            <X className="size-4" />
          </button>

          {/* Markaziy Barometr Pillslari */}
          <div className="flex items-center gap-2 flex-wrap justify-center">
            {/* 1. DTM Kutilayotgan Ball — faqat server bashoratni ko'rsatsa (hozir yashirin) */}
            {scorePredictor.currentScore != null && (
            <div className="ps-runner-chip relative inline-flex h-9 items-center gap-1.5 rounded-full px-3 text-xs font-bold">
              <Award className="size-3.5 text-primary" />
              <span title="Yakunlangan testlaringiz asosidagi prognoz">Prognoz: <b className="font-mono">{scorePredictor.currentScore ?? '—'}</b> / {scorePredictor.maxScore}</span>
              {scorePredictor.deltaScore !== null && (
                <span className={cn(
                  'text-[12px] font-bold animate-pulse',
                  scorePredictor.deltaScore > 0 ? 'text-emerald-500' : 'text-rose-500'
                )}>
                  {scorePredictor.deltaScore > 0 ? `+${scorePredictor.deltaScore}` : scorePredictor.deltaScore}
                </span>
              )}
            </div>
            )}

            {/* 2. Combo Multiplier */}
            <div className={cn(
              'inline-flex h-9 items-center gap-1 px-3 rounded-full text-xs font-bold transition-all duration-300',
              combo.multiplier >= 2.0
                ? 'bg-[var(--ps-orange)] text-[var(--ps-ink-solid)] scale-105'
                : combo.multiplier >= 1.5
                ? 'bg-amber-500/15 border border-amber-500/40 text-amber-600 dark:text-amber-400'
                : 'ps-runner-chip'
            )}>
              <Flame className={cn('size-3.5', combo.multiplier >= 1.5 && 'fill-current animate-bounce')} />
              <span>{combo.multiplier.toFixed(1)}x Combo</span>
            </div>
          </div>

          {/* Savol sanog'i */}
          <div className="ps-runner-count flex h-10 shrink-0 items-center rounded-full px-3.5 text-sm font-bold tabular-nums">
            {currentIndex + 1}<span className="opacity-50">/{totalQuestions}</span>
          </div>
        </div>

        {/* Mavzu o'zlashtirish Progress Bar */}
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[12px] font-medium text-muted-foreground px-0.5">
            <span className="truncate max-w-[200px]">{scorePredictor.topicName}</span>
            <span className="font-mono font-bold text-primary" title="Shu sprintdagi aniqlik">{scorePredictor.topicMasteryPercentage}% aniqlik</span>
          </div>
          <div className="ps-runner-track h-2 overflow-hidden rounded-full">
            <div className="h-full rounded-full bg-gradient-to-r from-[var(--ps-purple)] to-[var(--ps-coral)] transition-[width] duration-500" style={{ width: `${Math.max(2, scorePredictor.topicMasteryPercentage)}%` }} />
          </div>
        </div>

        {/* Qasos savoli bildirishnomasi (Open Loop) */}
        {revengeQueueCount > 0 && !isCurrentRevenge && (
          <motion.div
            initial={{ opacity: 0, y: -6 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-2 flex items-center justify-center gap-1.5 py-1 px-2.5 rounded-full bg-amber-500/10 border border-amber-500/30 text-[12px] font-bold text-amber-600 dark:text-amber-400"
          >
            <Hourglass className="size-3 text-amber-500 animate-spin" />
            <span>{revengeQueueCount} ta Qasos savoli navbatda ({nextRevengeDistance} qadam qoldi)</span>
          </motion.div>
        )}
      </header>

      {/* ─── B. SAVOL VA VARIANTLAR KARTASI ─── */}
      <main className="flex-1 flex flex-col justify-center my-auto space-y-4">
        {/* Qasos Savoli Olovli Banneri */}
        {isCurrentRevenge && (
          <motion.div
            initial={{ scale: 0.95, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            className="rounded-card p-4 bg-[var(--ps-coral)] text-white text-center space-y-0.5"
          >
            <div className="inline-flex items-center gap-1 text-xs font-bold uppercase tracking-wider text-[var(--ps-orange)]">
              <Flame className="size-4 fill-current animate-bounce" />
              QASOS SAVOLI
            </div>
            <p className="text-[12px] font-semibold text-white/85">
              Boyagi xatoyingizni ildizi bilan yo&apos;q qiling!
            </p>
          </motion.div>
        )}

        {/* Savol Matni */}
        <AnimatePresence mode="wait">
          {currentQuestion && (
            <motion.div
              key={currentQuestion.id}
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              transition={{ duration: 0.25 }}
              className="space-y-4"
            >
              <div className="ps-card relative overflow-hidden !rounded-hero p-6 sm:p-9">
                {!currentQuestion.isOffline && (
                  <div className="mb-3 flex justify-end">
                    <SosAskButton
                      questionId={currentQuestion.originalQuestionId ?? currentQuestion.id}
                      source="sprint"
                    />
                  </div>
                )}
                <SafeHtml
                  className="reading-block font-bold text-foreground max-w-none [&_p]:my-0"
                  html={currentQuestion.body}
                />
              </div>

              {/* Variantlar Ro'yxati (A, B, C, D) */}
              <div className="grid grid-cols-1 gap-2.5">
                {currentQuestion.options.map((opt, idx) => {
                  const isSelected = selectedOptionId === opt.id;
                  const isCorrect = opt.id === currentQuestion.correctOptionId;
                  const showResult = feedbackStatus !== 'idle';

                  const state = !showResult ? undefined : isCorrect ? 'correct' : isSelected ? 'wrong' : 'muted';

                  return (
                    <motion.button
                      key={opt.id}
                      type="button"
                      disabled={isVerifying || feedbackStatus !== 'idle'}
                      whileTap={{ scale: 0.98 }}
                      onClick={() => selectOption(opt.id)}
                      data-state={state}
                      className={cn('ps-choice reading-scale flex w-full cursor-pointer select-none items-center justify-between gap-3.5 p-4 text-left font-medium disabled:cursor-default', state === 'wrong' && 'animate-shake')}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <span className="ps-choice-letter flex shrink-0 items-center justify-center font-bold">
                          {OPTION_LABELS[idx] || (idx + 1)}
                        </span>
                        <SafeHtml
                          as="span"
                          className="leading-snug break-words"
                          html={opt.text}
                        />
                      </div>

                      {/* Icon */}
                      {showResult && isCorrect && (
                        <CheckCircle2 className="size-5 shrink-0" />
                      )}
                      {showResult && isSelected && !isCorrect && (
                        <XCircle className="size-5 shrink-0" />
                      )}
                    </motion.button>
                  );
                })}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </main>

      {/* ─── C. 10s AI MENTOR LAYFXAK KARTASI (Bottom Sheet / Drawer) ─── */}
      <AnimatePresence>
        {isExplanationOpen && (
          <motion.div
            initial={{ opacity: 0, y: 100 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 100 }}
            transition={{ type: 'spring', damping: 25, stiffness: 300 }}
            className="fixed inset-0 z-50 p-3 sm:p-4 bg-black/80 backdrop-blur-md flex items-end sm:items-center justify-center"
          >
            <div className="w-full max-w-lg rounded-card bg-[var(--ps-paper)] p-5 sm:p-6 shadow-2xl space-y-3.5 max-h-[85vh] overflow-y-auto overflow-x-hidden">
              {/* Sarlavha */}
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-rose-500 font-bold text-xs uppercase tracking-wider">
                  <Lightbulb className="size-4 animate-bounce" />
                  <span>AI Mentor Layfxaki (Aha! Moment)</span>
                </div>
                <Badge variant="outline" className="text-[12px] text-muted-foreground font-mono">
                  10s tahlil
                </Badge>
              </div>

              {/* Shimmer / Skeleton yoki Tayyor Layfxak */}
              {isExplainingLoading ? (
                <div className="space-y-2 py-2">
                  <div className="flex items-center gap-2 text-xs font-semibold text-muted-foreground">
                    <Brain className="size-3.5 animate-spin text-primary" />
                    <span>AI Mentor xatoni tahlil qilmoqda...</span>
                  </div>
                  <Skeleton className="h-4 w-full rounded-lg" />
                  <Skeleton className="h-4 w-4/5 rounded-lg" />
                </div>
              ) : activeExplanation ? (
                <div className="space-y-2.5 text-xs sm:text-sm">
                  {/* Nega adashdingiz */}
                  <div className="p-3 rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-700 dark:text-rose-300">
                    <p className="font-bold text-[12px] uppercase tracking-wider mb-0.5">❌ Nega adashdingiz:</p>
                    <SafeHtml
                      className="leading-relaxed [&_p]:m-0"
                      html={formatRichText(activeExplanation.whyWrong)}
                    />
                  </div>

                  {/* Eslab qolish kodi */}
                  <div className="p-3 rounded-2xl bg-amber-500/10 border border-amber-500/20 text-amber-800 dark:text-amber-300">
                    <p className="font-bold text-[12px] uppercase tracking-wider mb-0.5">🧠 Eslab qolish kodi:</p>
                    <SafeHtml
                      className="font-semibold leading-relaxed [&_p]:m-0"
                      html={formatRichText(activeExplanation.memoryHack)}
                    />
                  </div>
                  {activeExplanation.modelName !== 'limit' && <AiExplanationNote />}
                </div>
              ) : (
                <div className="p-3 rounded-2xl bg-amber-500/10 border border-amber-500/20 text-amber-800 dark:text-amber-300 text-xs space-y-1">
                  <p className="font-bold text-[12px] uppercase tracking-wider">💡 Eslatma:</p>
                  <p className="leading-relaxed">Savol javobini yaxshilab eslab qoling va qasos savolida to'g'ri variantni belgilang!</p>
                </div>
              )}

              {/* Tushundim va SOS tugmalari */}
              <div className="flex flex-col gap-2 pt-1.5">
                <Button
                  disabled={isExplainingLoading}
                  onClick={dismissExplanation}
                  className="w-full rounded-2xl bg-gradient-to-r from-rose-600 via-orange-600 to-amber-600 hover:opacity-95 text-white font-bold text-xs sm:text-sm h-11 shadow-lg shadow-rose-600/20 gap-2 cursor-pointer active:scale-[0.99] transition-all"
                >
                  <span>Tushundim, davom etamiz</span>
                  <ChevronRight className="size-4 shrink-0" />
                </Button>

                <Button
                  type="button"
                  variant="ghost"
                  disabled={isSendingSos}
                  onClick={handleAskCommunitySOS}
                  className="w-full rounded-xl text-zinc-400 hover:text-amber-400 hover:bg-amber-500/10 font-semibold text-xs h-9 gap-1.5 cursor-pointer transition-colors"
                >
                  {isSendingSos ? (
                    <Loader2 className="size-3.5 animate-spin mr-1" />
                  ) : (
                    <HelpCircle className="size-3.5 text-amber-500" />
                  )}
                  <span>Savol tushunarsizmi? Hamjamiyatdan yordam so&apos;rash (SOS)</span>
                </Button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ─── D. LOSS AVERSION CHIQISH MODALI (Web & Telegram BackButton) ─── */}
      <AnimatePresence>
        {isLossAversionOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.9, opacity: 0 }}
              className="w-full max-w-md rounded-3xl border border-rose-500/40 bg-card p-6 shadow-2xl text-center space-y-4"
            >
              <div className="mx-auto size-12 rounded-2xl bg-rose-500/15 text-rose-500 flex items-center justify-center">
                <ShieldAlert className="size-6" />
              </div>

              <div className="space-y-1.5">
                <h3 className="text-lg font-bold text-foreground">
                  To&apos;xtang! G&apos;alabangizni saqlab qoling
                </h3>
                <p className="text-xs text-muted-foreground leading-relaxed">
                  Sizda <b className="text-amber-500">{revengeQueueCount} ta yopilmagan Qasos savoli</b> va <b className="text-primary">{combo.multiplier.toFixed(1)}x Combo bonusi</b> bor. Hozir chiqsangiz, +0.4 prognoz balli va tanga mukofotlarini yo&apos;qotasiz.
                </p>
              </div>

              <div className="pt-2 flex flex-col gap-2">
                <Button
                  onClick={cancelQuit}
                  className="w-full rounded-xl bg-primary text-primary-foreground font-bold text-xs h-10 shadow-md cursor-pointer"
                >
                  Davom etish (G&apos;alabani rasmiylashtirish)
                </Button>
                <Button
                  onClick={handleConfirmedExit}
                  variant="ghost"
                  className="w-full rounded-xl text-xs text-rose-500 hover:text-rose-600 hover:bg-rose-500/10 cursor-pointer"
                >
                  Ha, chiqib ketish (Bonuslarni yo&apos;qotish)
                </Button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}

