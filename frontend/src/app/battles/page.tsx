'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import {
  Swords, Bot, Trophy, Shield, Users, Target, Flame, Zap, Play, Loader2, RotateCcw, Radio, Share2, Copy, MapPin, UserCheck, History, Sparkles, ArrowRight, Clock, CheckCircle2, XCircle, Coins,
} from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import { openSocket } from '@/lib/ws-client';
import { watchLiveSearch } from '@/lib/live-search';
import { tgHaptic } from '@/lib/telegram';
import { celebrate } from '@/lib/confetti';
import { soundFX } from '@/lib/soundFX';
import StatNumber from '@/components/motion/StatNumber';
import SafeHtml from '@/components/SafeHtml';
import { arenaRankTitle, getRankInfo } from '@/lib/rank';
import AppShell from '@/components/AppShell';
import ComingSoonFeature from '@/components/ui/coming-soon-feature';
import { useFeatureFlags } from '@/lib/features';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import PremiumIcon from '@/components/ui/premium-icon';
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog';
import { cn, formatRichText } from '@/lib/utils';
import GhostBattleArena from '@/components/arena/GhostBattleArena';
import ArenaStage from '@/components/arena/ArenaStage';
import ViralDuelModal from '@/components/growth/ViralDuelModal';
import ClassBattleStudentModal from '@/components/arena/ClassBattleStudentModal';
import Ildizbek from '@/components/ildizbek/Ildizbek';
import CommunityTabs from '@/components/feed/CommunityTabs';
import GuidedTour, { startTour, type TourStep } from '@/components/tour/GuidedTour';

const ARENA_TOUR: TourStep[] = [
  { target: 'arena-hero', title: 'Arenaga xush kelibsiz!', body: "Bu yerda boshqa o'quvchilar bilan bilim bellashuvida qatnashasiz. G'alaba qozonsangiz ELO ball va tanga olasiz." },
  { target: 'arena-live', title: 'Jonli raqib topish', body: "Bosing — tizim sizga yaqin darajadagi tirik raqib topadi va 1v1 duel boshlanadi." },
  { target: 'arena-elo', title: "ELO va unvoningiz", body: "ELO — sizning kuchingiz ko'rsatkichi. G'alaba bilan oshadi, mag'lubiyatda kamayadi. Unvon ELO ga qarab beriladi." },
  { target: 'arena-subjects', title: 'Fanni tanlang', body: "Duel qaysi fan bo'yicha o'tishini shu yerdan belgilang." },
  { target: 'arena-modes', title: 'Duel turlari', body: "Jonli raqib, tezkor (Ghost) duel, AI bilan mashq yoki do'stni chorlash — birini tanlang." },
  { target: 'arena-stake', title: 'Tanga tikish', body: "Xohlasangiz duelga tanga tikishingiz mumkin: g'olib tikilgan tangani 2 baravar oladi. Bepul ham o'ynash mumkin." },
  { target: 'arena-class', title: 'Sinf jangi', body: "O'qituvchingiz bergan PIN-kod bilan sinf jangiga qo'shiling." },
  { target: 'arena-games', title: "Mini-o'yinlar", body: "Duelsiz mashq: xarita, tarixiy shaxslar va vaqt o'qi o'yinlari. Ular ham XP va tanga beradi." },
];

type ArenaData = {
  total_battles: number; wins: number; losses: number; draws: number; elo_rating: number;
  subjects: { id: number; name: string; slug: string }[]; selected_subject: string | null;
};

type Question = { round_number: number; question_id: number; text: string; choices: { id: number; text: string }[] };

type Mode = 'idle' | 'ai' | 'live-searching' | 'live' | 'result' | 'ghost';

type OnlineUser = { id: number; name: string; avatar: string; elo: number };
type IncomingChallenge = { battle_id: number; from: { name: string; id?: number } };

const chip = (active: boolean) =>
  cn(
    'shrink-0 cursor-pointer rounded-full px-4 py-2 text-[13px] font-bold transition-colors',
    active ? 'bg-ink text-white' : 'bg-[var(--surface-card)] text-[var(--text-primary)]',
  );

export default function BattlesPage() {
  const { user, access } = useAuthStore();
  const { isEnabled } = useFeatureFlags();
  const [arena, setArena] = useState<ArenaData | null>(null);
  const [selectedSubject, setSelectedSubject] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode>('idle');
  const [battleId, setBattleId] = useState<number | null>(null);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [roundIdx, setRoundIdx] = useState(0);
  const [myScore, setMyScore] = useState(0);
  const [oppScore, setOppScore] = useState(0);
  const [opponentName, setOpponentName] = useState('');
  const [selectedChoice, setSelectedChoice] = useState<number | null>(null);
  const [correctChoiceId, setCorrectChoiceId] = useState<number | null>(null);
  const [resultMsg, setResultMsg] = useState('');
  const [waitingOpponent, setWaitingOpponent] = useState(false);
  const [showViralDuel, setShowViralDuel] = useState(false);
  const [showClassBattle, setShowClassBattle] = useState(false);
  const [classBattlePin, setClassBattlePin] = useState<string | null>(null);
  const [isChallengerMode, setIsChallengerMode] = useState(false);
  const [duelToken, setDuelToken] = useState<string | null>(null);
  const [duelUserScore, setDuelUserScore] = useState(80);
  /* Jangdan OLDINGI ELO — natija ekranida o'zgarishni ko'rsatish uchun. Server yangi
     qiymatni qaytargach, raqam eskidan yangisiga "aylanib" o'tadi. */
  const [prevElo, setPrevElo] = useState<number | null>(null);
  const [onlineUsers, setOnlineUsers] = useState<OnlineUser[]>([]);
  const [incomingChallenge, setIncomingChallenge] = useState<IncomingChallenge | null>(null);
  const [sentChallengeTo, setSentChallengeTo] = useState<number | null>(null);
  const [selectedStake, setSelectedStake] = useState<number>(0);
  const [lastBattleData, setLastBattleData] = useState<{
    result?: string;
    msg?: string;
    stake_coins?: number;
    net_stake_delta?: number;
    can_rematch?: boolean;
    rematch_cta?: string;
  } | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const mmRef = useRef<WebSocket | null>(null);
  const lobbyRef = useRef<WebSocket | null>(null);
  const cancelSearchRef = useRef<(() => void) | null>(null);
  const roundTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const loadArena = () => apiFetch<ArenaData>('/api/battles/').then((d) => {
    setArena(d);
    setSelectedSubject((prev) => prev ?? d.selected_subject);
  }).catch((e) => toast.error(e instanceof Error ? e.message : "Yuklashda xatolik yuz berdi"));

  useEffect(() => {
    if (!access) return;
    loadArena();
  }, [access]);
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const urlParams = new URLSearchParams(window.location.search);
    const token =
      urlParams.get('duel') ||
      (window as unknown as { Telegram?: { WebApp?: { initDataUnsafe?: { start_param?: string } } } })?.Telegram?.WebApp?.initDataUnsafe?.start_param?.replace('duel_', '') ||
      null;
    if (token) {
      setDuelToken(token);
      setIsChallengerMode(true);
      setShowViralDuel(true);
    }
    const pinParam = urlParams.get('pin');
    if (pinParam) {
      setClassBattlePin(pinParam);
      setShowClassBattle(true);
    }
  }, []);
 // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => () => { wsRef.current?.close(); mmRef.current?.close(); lobbyRef.current?.close(); }, []);

  const loadOnlineUsers = useCallback(() => {
    apiFetch<{ users: OnlineUser[] }>('/api/battles/online/').then((d) => setOnlineUsers(d.users)).catch(() => {});
  }, []);

  /* Lobby socket — butun sahifa hayoti davomida ulanib turadi, chunki qarshi tomon
     har qanday holatda (idle, jang o'rtasida) chaqiruv yuborishi mumkin. */
  useEffect(() => {
    if (!access) return;
    const ws = openSocket('/ws/battles/lobby/');
    lobbyRef.current = ws;
    // Ommaviy profildagi "Duelga chaqirish": ulanish ochilishi bilan bir marta yuboriladi.
    ws.onopen = () => {
      const target = Number(new URLSearchParams(window.location.search).get('challenge'));
      if (!target) return;
      window.history.replaceState(null, '', '/battles');
      sendChallenge(target);
    };
    ws.onmessage = (e) => {
      const data = JSON.parse(e.data);
      if (data.event === 'challenge_received') {
        setIncomingChallenge({ battle_id: data.battle_id, from: data.from });
        soundFX.correct?.();
      } else if (data.event === 'challenge_sent') {
        toast.success("Chaqiruv yuborildi, javob kutilmoqda...");
      } else if (data.event === 'challenge_failed') {
        setSentChallengeTo(null);
        toast.error(data.reason || "Chaqiruvni yuborib bo'lmadi");
      } else if (data.event === 'challenge_declined') {
        setSentChallengeTo(null);
        toast.info("Raqib chaqiruvni rad etdi");
      } else if (data.event === 'challenge_accepted') {
        setSentChallengeTo(null);
        setIncomingChallenge(null);
        if (!ensurePlayable(data.questions)) return;
        setBattleId(data.battle_id);
        setQuestions(data.questions);
        setRoundIdx(0); setMyScore(0); setOppScore(0); setSelectedChoice(null); setCorrectChoiceId(null);
        const opponent = data.player1.id === useAuthStore.getState().user?.id ? data.player2 : data.player1;
        setOpponentName(opponent?.name || 'Raqib');
        openLiveBattle(data.battle_id);
      }
    };
    return () => ws.close();
  }, [access]); // eslint-disable-line react-hooks/exhaustive-deps

  /* Faqat "idle" holatda ro'yxatni yangilab turamiz — jang jarayonida keraksiz. */
  useEffect(() => {
    if (!access || mode !== 'idle') return;
    loadOnlineUsers();
    const t = setInterval(loadOnlineUsers, 15000);
    return () => clearInterval(t);
  }, [access, mode, loadOnlineUsers]);

  function sendChallenge(targetId: number) {
    if (!lobbyRef.current || lobbyRef.current.readyState !== WebSocket.OPEN) {
      toast.error("Ulanish yo'q, sahifani yangilang");
      return;
    }
    setSentChallengeTo(targetId);
    lobbyRef.current.send(JSON.stringify({
      action: 'challenge', target_id: targetId, subject: selectedSubject || undefined,
    }));
  }

  function respondChallenge(accept: boolean) {
    if (!incomingChallenge || !lobbyRef.current) return;
    lobbyRef.current.send(JSON.stringify({ action: 'respond', battle_id: incomingChallenge.battle_id, accept }));
    setIncomingChallenge(null);
  }

  function selectSubject(slug: string) {
    setSelectedSubject(slug);
    apiFetch<ArenaData>(`/api/battles/?subject=${slug}`).then(setArena)
      .catch((e) => toast.error(e instanceof Error ? e.message : "Yuklashda xatolik yuz berdi"));
  }

  async function startAiBattle(stakeOverride?: number | unknown, rematchId?: number | null) {
    const stake = typeof stakeOverride === 'number' ? stakeOverride : selectedStake;
    const qs = selectedSubject ? `?subject=${selectedSubject}` : '';
    let data;
    try {
      data = await apiFetch<{ battle_id: number; questions: Question[]; opponent: { name: string } }>(
        `/api/battles/start-quiz/${qs}`, {
          method: 'POST',
          body: JSON.stringify({
            stake_coins: stake,
            rematch_battle_id: rematchId || undefined,
          }),
        },
      );
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Jangni boshlab bo'lmadi");
      return;
    }
    if (!ensurePlayable(data.questions)) return;
    setBattleId(data.battle_id);
    setQuestions(data.questions);
    setOpponentName(data.opponent?.name || 'Raqib');
    setRoundIdx(0); setMyScore(0); setOppScore(0); setSelectedChoice(null); setCorrectChoiceId(null);
    setLastBattleData(null);
    setMode('ai');
  }

  async function answerAi(choiceId: number) {
    if (!battleId || selectedChoice !== null) return;
    setSelectedChoice(choiceId);
    const q = questions[roundIdx];
    const res = await apiFetch<{ player_score: number; opponent_score: number; correct_choice_id: number }>('/api/battles/submit-round/', {
      method: 'POST',
      body: JSON.stringify({ battle_id: battleId, round_number: q.round_number, choice_id: choiceId }),
    });
    setMyScore(res.player_score);
    setOppScore(res.opponent_score);
    setCorrectChoiceId(res.correct_choice_id ?? null);
    (choiceId === res.correct_choice_id ? soundFX.correct : soundFX.incorrect)();
    setTimeout(async () => {
      if (roundIdx + 1 < questions.length) {
        setRoundIdx(roundIdx + 1); setSelectedChoice(null); setCorrectChoiceId(null);
      } else {
        const fin = await apiFetch<{
          result: string;
          msg: string;
          stake_coins?: number;
          net_stake_delta?: number;
          can_rematch?: boolean;
          rematch_cta?: string;
        }>('/api/battles/finish/', {
          method: 'POST', body: JSON.stringify({ battle_id: battleId }),
        });
        setResultMsg(fin.msg);
        setLastBattleData(fin);
        setMode('result');
        if (fin.result === 'win') {
          soundFX.fanfare();
          try { celebrate({ particleCount: 110, spread: 75, origin: { y: 0.4 } }); } catch { /* noop */ }
        }
        // ELO o'zgarishini ko'rsatish uchun: eski qiymat saqlanadi, yangisi serverdan olinadi.
        setPrevElo(arena?.elo_rating ?? null);
        loadArena();
      }
    }, 900);
  }

  function startLiveMatch() {
    cancelSearchRef.current?.();
    setMode('live-searching');
    const subject = selectedSubject || '';
    const mm = openSocket('/ws/battles/matchmaking/', subject ? { subject } : {});
    mmRef.current = mm;
    // Jonli raqib bir necha soniyada topilmasa (yoki socket uzilsa) — Ghost Replay jangi.
    cancelSearchRef.current = watchLiveSearch(mm, (data) => {
      if (data.event === 'search_failed') {
        setMode('idle');
        toast.error((data.reason as string) || "Bu fanda jang boshlab bo'lmadi");
        return;
      }
      if (!ensurePlayable(data.questions as Question[] | undefined)) return;
      const player1 = data.player1 as { id: number; name?: string } | undefined;
      const player2 = data.player2 as { id: number; name?: string } | undefined;
      setBattleId(data.battle_id as number);
      setQuestions(data.questions as Question[]);
      setRoundIdx(0); setMyScore(0); setOppScore(0); setSelectedChoice(null); setCorrectChoiceId(null);
      const opponent = player1?.id === useAuthStore.getState().user?.id ? player2 : player1;
      setOpponentName(opponent?.name || 'Raqib');
      openLiveBattle(data.battle_id as number);
    }, () => setMode('ghost'));
  }

  /* Savolsiz jangga KIRMAYMIZ. Ilgari bo'sh ro'yxat kelsa ham rejim 'live'ga o'tar,
     lekin ko'rsatadigan savol bo'lmagani uchun ekran butunlay bo'sh (qora) qolardi —
     ikkala o'yinchida ham. Server endi bunday jangni yaratmaydi; bu esa eski
     serverga qarshi ham himoya. */
  function ensurePlayable(qs: Question[] | undefined): qs is Question[] {
    if (qs && qs.length > 0) return true;
    setMode('idle');
    toast.error("Bu fanda jang uchun savollar yetarli emas. Boshqa fanni tanlang.");
    return false;
  }

  function openLiveBattle(id: number) {
    const ws = openSocket(`/ws/battles/${id}/`);
    wsRef.current = ws;
    ws.onopen = () => setMode('live');
    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      if (msg.event === 'battle_state') {
        if (msg.questions && msg.questions.length > 0) setQuestions(msg.questions);
        const myId = String(useAuthStore.getState().user?.id);
        const scores = (msg.scores || {}) as Record<string, number>;
        const otherId = Object.keys(scores).find((k) => k !== myId);
        setMyScore(scores[myId] ?? 0);
        setOppScore(otherId ? scores[otherId] : 0);
        if (typeof msg.current_round === 'number' && msg.current_round >= 1) {
          setRoundIdx(Math.max(0, msg.current_round - 1));
        }
        setWaitingOpponent(Boolean(msg.waiting_for_opponent));
      } else if (msg.event === 'waiting_for_opponent') {
        setWaitingOpponent(true);
        if (roundTimeoutRef.current) clearTimeout(roundTimeoutRef.current);
        roundTimeoutRef.current = setTimeout(() => {
          ws.send(JSON.stringify({ action: 'claim_timeout', round_number: msg.round_number }));
        }, 30000);
      } else if (msg.event === 'round_result') {
        if (roundTimeoutRef.current) clearTimeout(roundTimeoutRef.current);
        setWaitingOpponent(false);
        const myId = String(useAuthStore.getState().user?.id);
        const scores = msg.scores as Record<string, number>;
        const otherId = Object.keys(scores).find((k) => k !== myId);
        setMyScore(scores[myId] ?? 0);
        setOppScore(otherId ? scores[otherId] : 0);
        if (typeof msg.correct_choice_id === 'number') {
          setCorrectChoiceId(msg.correct_choice_id);
        }
        setTimeout(() => { setRoundIdx((i) => i + 1); setSelectedChoice(null); setCorrectChoiceId(null); }, 600);
      } else if (msg.event === 'battle_finished') {
        if (roundTimeoutRef.current) clearTimeout(roundTimeoutRef.current);
        setWaitingOpponent(false);
        const myId = String(useAuthStore.getState().user?.id);
        const result = msg.results[myId];
        setResultMsg(`Natija: ${result.result} · +${result.xp_gained} XP, +${result.coins_gained} tanga`);
        setMode('result');
        if (String(result.result).toLowerCase().includes('win')) {
          soundFX.fanfare();
          try { celebrate({ particleCount: 110, spread: 75, origin: { y: 0.4 } }); } catch { /* noop */ }
        }
        setPrevElo(arena?.elo_rating ?? null);
        loadArena();
      }
    };
  }

  function answerLive(choiceId: number) {
    if (selectedChoice !== null) return;
    setSelectedChoice(choiceId);
    const q = questions[roundIdx];
    wsRef.current?.send(JSON.stringify({ action: 'answer', round_number: q.round_number, choice_id: choiceId }));
  }

  function reset() {
    cancelSearchRef.current?.();
    if (roundTimeoutRef.current) clearTimeout(roundTimeoutRef.current);
    wsRef.current?.close();
    mmRef.current?.close();
    setWaitingOpponent(false);
    setMode('idle');
  }

  function inviteFriend() {
    soundFX.click();
    setShowViralDuel(true);
  }

  function copyInviteLink(e: React.MouseEvent) {
    e.stopPropagation();
    soundFX.click();
    setShowViralDuel(true);
  }

  const currentQ = questions[roundIdx];
  const isWin = resultMsg.toLowerCase().includes('win') || resultMsg.toLowerCase().includes("g'alaba") || myScore > oppScore;

  if (!isEnabled('battles')) {
    return (
      <ComingSoonFeature
        title="1v1 Battle Arena"
        badge="Live Duel"
        description="O'quvchilar o'rtasida 5 ta tezkor savoldan iborat jonli intellektual jang va ELO ligalari IlmIldizi 2.0 relizida ishga tushiriladi."
      />
    );
  }

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 space-y-8 p-4 pb-12 sm:p-6 overflow-x-clip">
        {mode === 'idle' && <CommunityTabs active="battles" className="w-full sm:w-auto" />}
                {mode === 'ghost' && (
          <GhostBattleArena
            subjectSlug={selectedSubject || 'tarix'}
            incomingDuelToken={duelToken}
            onExit={() => {
              setMode('idle');
              setDuelToken(null);
            }}
            onOpenViralDuel={(score) => {
              setDuelUserScore(score);
              setShowViralDuel(true);
            }}
          />
        )}

        {mode === 'idle' && (
          <div className="space-y-6">
            <GuidedTour id="arena" steps={ARENA_TOUR} />
            <div data-tour="arena-hero" className="flex flex-wrap items-center justify-between gap-2">
              <h1 className="ps-display">Arena</h1>
              <button type="button" onClick={() => startTour('arena')} className="ps-chip cursor-pointer">
                ? Qo&apos;llanma
              </button>
            </div>

            <div className="grid items-start gap-5 xl:grid-cols-2">
            <div className="min-w-0 space-y-4">
            <div data-tour="arena-elo" className="rounded-[32px] bg-ink p-5 text-white">
              {arena && (() => {
                const rk = getRankInfo(arena.elo_rating);
                const decided = arena.wins + arena.losses + arena.draws;
                const winRate = decided ? Math.round((arena.wins / decided) * 100) : 0;
                return (
                  <>
                    <div className="flex items-end justify-between gap-3">
                      <div>
                        <p className="text-[11px] font-bold uppercase text-butter">Joriy unvon</p>
                        <p className="ps-display text-[28px] text-white">{rk.title}</p>
                      </div>
                      <p className="ps-num text-xl text-lilac">{arena.elo_rating} ELO</p>
                    </div>
                    <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-white/15">
                      <div className="h-full rounded-full bg-lilac" style={{ width: `${rk.progressPercent}%` }} />
                    </div>
                    <p className="mt-2 text-xs text-white/70">
                      {rk.nextTitle
                        ? `${rk.nextTitle} unvonigacha ${rk.pointsNeeded} ELO qoldi`
                        : "Siz eng yuqori unvondasiz — o'rningizni himoya qiling!"}
                    </p>
                    <div className="mt-3 grid grid-cols-3 gap-2">
                      {[
                        { value: arena.wins, label: "g'alaba" },
                        { value: `${winRate}%`, label: 'ulush' },
                        { value: arena.total_battles, label: 'jang' },
                      ].map((x) => (
                        <div key={x.label} className="rounded-3xl bg-white/10 px-1 py-2.5 text-center">
                          <p className="ps-num text-xl">{x.value}</p>
                          <p className="text-xs text-white/70">{x.label}</p>
                        </div>
                      ))}
                    </div>
                  </>
                );
              })()}
              <button
                type="button"
                data-tour="arena-live"
                onClick={() => {
                  soundFX.click();
                  tgHaptic('medium');
                  startLiveMatch();
                }}
                className="mt-3 flex w-full cursor-pointer items-center justify-center gap-2 rounded-full bg-lilac py-3.5 text-sm font-bold text-[var(--text-primary)] transition-transform hover:-translate-y-0.5"
              >
                <Swords className="size-4" /> Jonli raqib topish
              </button>
            </div>

            {arena && (arena.subjects || []).length > 0 && (
              <div data-tour="arena-subjects" className="no-scrollbar flex gap-2 overflow-x-auto">
                {(arena.subjects || []).map((x) => (
                  <button key={x.id} type="button" onClick={() => selectSubject(x.slug)} className={chip(selectedSubject === x.slug)}>
                    {x.name}
                  </button>
                ))}
              </div>
            )}

            <div data-tour="arena-stake" className="flex flex-wrap items-center gap-2">
              <span className="flex items-center gap-1.5 text-[13px] font-bold">
                <Coins className="size-4 text-gold-ink" /> Tikish:
              </span>
              {[0, 25, 50, 100].map((st) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => {
                    soundFX.click();
                    setSelectedStake(st);
                  }}
                  title="G'olib tikilgan tangani 2 baravar oladi"
                  className={chip(selectedStake === st)}
                >
                  {st === 0 ? 'Bepul' : `${st} tanga`}
                </button>
              ))}
            </div>
            </div>

            <div className="min-w-0 space-y-3">
            <section data-tour="arena-modes" className="grid grid-cols-2 gap-2.5">
              {[
                { onClick: startLiveMatch, icon: Swords, title: 'Jonli raqib', desc: "Onlayn o'quvchi bilan real vaqtda", tone: 'bg-lilac', tour: undefined },
                { onClick: () => setMode('ghost'), icon: Zap, title: 'Tezkor duel', desc: "Ghost: oldingi o'yin bilan", tone: 'bg-mint', tour: 'arena-ghost' },
                { onClick: () => startAiBattle(), icon: Bot, title: 'AI bilan mashq', desc: 'Xavfsiz, tezkor savollar', tone: 'bg-butter', tour: undefined },
                { onClick: inviteFriend, icon: Share2, title: "Do'stni chorlash", desc: 'Telegram havolasi orqali', tone: 'bg-peach', tour: undefined, copy: true },
              ].map((c) => (
                <div
                  key={c.title}
                  role="button"
                  tabIndex={0}
                  data-tour={c.tour}
                  onClick={() => {
                    soundFX.click();
                    tgHaptic('medium');
                    c.onClick();
                  }}
                  onKeyDown={(e) => { if (e.key === 'Enter') c.onClick(); }}
                  className={cn('flex min-h-36 cursor-pointer flex-col rounded-3xl p-4 transition-transform hover:-translate-y-0.5', c.tone)}
                >
                  <span className="flex items-start justify-between gap-2">
                    <span className="flex size-10 items-center justify-center rounded-full bg-ink text-white">
                      <c.icon className="size-5" />
                    </span>
                    {c.copy && (
                      <button
                        type="button"
                        onClick={copyInviteLink}
                        title="Nusxa olish"
                        aria-label="Havoladan nusxa olish"
                        className="flex size-10 cursor-pointer items-center justify-center rounded-full bg-white/70 dark:bg-white/10"
                      >
                        <Copy className="size-4" />
                      </button>
                    )}
                  </span>
                  <span className="ps-display mt-auto pt-4 text-base leading-tight">{c.title}</span>
                  <span className="mt-1 text-xs text-[var(--text-secondary)]">{c.desc}</span>
                </div>
              ))}
            </section>

            {onlineUsers.length > 0 && (
              <div className="space-y-2.5 pt-2">
                <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-muted-foreground">
                  <Radio className="size-3.5 text-[var(--success-text)]" />
                  Onlayn ({onlineUsers.length})
                </div>
                <div className="space-y-2">
                  {(onlineUsers || []).map((u) => (
                    <Card key={u.id}>
                      <CardContent className="flex items-center justify-between gap-3 py-3">
                        <div className="flex min-w-0 items-center gap-2.5">
                          <div className="relative shrink-0">
                            <Avatar className="size-9">
                              <AvatarImage src={u.avatar} alt="" />
                              <AvatarFallback className="text-xs">{u?.name ? u.name.slice(0, 2).toUpperCase() : 'U'}</AvatarFallback>
                            </Avatar>
                            <span className="absolute -bottom-0.5 -right-0.5 size-2.5 rounded-full border-2 border-[var(--bg-page)] bg-[var(--success)]" />
                          </div>
                          <div className="min-w-0">
                            <p data-no-translit className="truncate text-sm font-bold">{u?.name || "O'quvchi"}</p>
                            <p className="font-mono text-xs text-muted-foreground">{u.elo} ELO</p>
                          </div>
                        </div>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={sentChallengeTo === u.id}
                          onClick={() => sendChallenge(u.id)}
                          className="shrink-0"
                        >
                          {sentChallengeTo === u.id
                            ? <><Loader2 className="size-3.5 animate-spin" /> Kutilmoqda</>
                            : <><Swords className="size-3.5" /> Chaqirish</>}
                        </Button>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </div>
            )}
            {/* Sinf jangi (o'qituvchi PIN-kodi) */}
            <button
              type="button"
              data-tour="arena-class"
              onClick={() => {
                soundFX.click();
                tgHaptic('medium');
                setShowClassBattle(true);
              }}
              className="ps-card flex w-full cursor-pointer items-center gap-3 p-4 text-left"
            >
              <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-soft">
                <Users className="size-5" />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-bold">Sinf jangi</span>
                <span className="block text-xs text-[var(--text-muted)]">Ustoz bergan 6 xonali PIN bilan</span>
              </span>
              <span className="shrink-0 rounded-full bg-ink px-3 py-2 text-xs font-bold text-white">PIN kiritish</span>
            </button>

            <div data-tour="arena-games" className="space-y-3">
              <h2 className="ps-display pt-2 text-xl">Intellektual o&apos;yinlar</h2>
              <div className="ps-card divide-y divide-[var(--border-card)] px-4">
                {[
                  { href: '/games/map', icon: MapPin, title: "Xarita topshirig'i", reward: '+25 XP · +10 tanga', tone: 'bg-mint' },
                  { href: '/games/character', icon: UserCheck, title: 'Tarixiy shaxslar', reward: '+25 XP · +10 tanga', tone: 'bg-lilac' },
                  { href: '/games/timeline', icon: History, title: "Vaqt o'qi", reward: '+30 XP · +15 tanga', tone: 'bg-butter' },
                ].map((g) => (
                  <Link key={g.href} href={g.href} className="flex items-center gap-3 py-3">
                    <span className={cn('flex size-11 shrink-0 items-center justify-center rounded-2xl', g.tone)}>
                      <g.icon className="size-5" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-bold">{g.title}</span>
                      <span className="block text-xs text-[var(--text-muted)]">{g.reward}</span>
                    </span>
                    <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-ink text-white">
                      <ArrowRight className="size-4" />
                    </span>
                  </Link>
                ))}
              </div>
            </div>
            </div>
            </div>
          </div>
        )}

        {mode === 'live-searching' && (
          <ArenaStage>
            <div className="relative my-auto flex flex-col items-center py-8 text-center">
              <span className="ps-chip">
                <Radio className="size-3.5 animate-pulse text-[var(--ps-coral)]" />
                Jonli matchmaking
              </span>
              <h3 className="ps-display mt-5 text-[34px] sm:text-[44px]">
                Raqib <span className="text-[var(--ps-coral)]">qidirilmoqda</span>
                <span className="text-[var(--ps-purple)]">…</span>
              </h3>
              <p className="mt-2 max-w-xs text-[13px] text-[var(--text-muted)]">Sizning darajangizga mos onlayn bilimdon ulanmoqda</p>
              <div className="relative mt-8 flex size-24 items-center justify-center">
                <span className="absolute inset-0 animate-ping rounded-full bg-[var(--ps-coral)] opacity-25" />
                <span className="absolute inset-2 rounded-full border-2 border-dashed border-[var(--ps-coral)] opacity-60" />
                <span className="relative inline-flex size-16 items-center justify-center rounded-full bg-[var(--ps-coral)] text-white">
                  <Swords className="size-7 animate-spin [animation-duration:2.4s]" />
                </span>
              </div>
              <button type="button" onClick={reset} className="ps-btn ps-btn-ghost mt-8">Bekor qilish</button>
            </div>
          </ArenaStage>
        )}

        {(mode === 'ai' || mode === 'live') && currentQ && (() => {
          const meName = user?.first_name || user?.username || 'Siz';
          const total = Math.max(1, questions.length);
          const progress = Math.min(100, ((roundIdx + (selectedChoice !== null ? 1 : 0)) / total) * 100);
          const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];
          return (
            <ArenaStage>
              <div className="relative flex flex-1 flex-col gap-5">
                {/* HUD */}
                <div className="relative overflow-hidden rounded-card bg-[var(--ps-ink-solid)] p-4 text-[var(--ps-on-ink)] dark:bg-[var(--ps-on-ink)] dark:text-[var(--ps-ink-solid)]">
                  <span aria-hidden className="absolute -right-10 -top-10 size-32 rounded-full bg-[var(--ps-purple)] opacity-40" />
                  <div className="relative">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-2">
                        <Avatar className="size-8 border-2 border-[var(--ps-purple)]">
                          <AvatarImage src={user?.avatar_url || undefined} alt="" />
                          <AvatarFallback className="text-[11px] text-[var(--ps-ink-solid)]">{meName.slice(0, 2).toUpperCase()}</AvatarFallback>
                        </Avatar>
                        <span className="truncate text-[13.5px] font-bold">{meName}</span>
                      </div>
                      <span className="ps-num shrink-0 text-[24px] leading-none text-[var(--ps-lilac)]">
                        {myScore}<span className="ml-1 text-[0.45em] opacity-60">ball</span>
                      </span>
                    </div>
                    <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-white/10 dark:bg-black/10">
                      <div className="h-full rounded-full bg-[var(--ps-purple)] transition-all duration-300" style={{ width: `${progress}%` }} />
                    </div>
                  </div>
                  <div className="relative mt-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-2">
                        <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-full border-2 border-[var(--ps-coral)] bg-[var(--ps-coral)] text-white">
                          {mode === 'ai' ? <Bot className="size-4" /> : <Swords className="size-4" />}
                        </span>
                        <span data-no-translit className="truncate text-[13.5px] font-bold">{opponentName}</span>
                        <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-[var(--ps-green)] px-2 py-0.5 text-[10.5px] font-bold text-white">
                          <span className="size-1.5 rounded-full bg-white" /> {mode === 'ai' ? 'AI' : 'Jonli'}
                        </span>
                      </div>
                      <span className="ps-num shrink-0 text-[24px] leading-none text-[var(--ps-coral)]">
                        {oppScore}<span className="ml-1 text-[0.45em] opacity-60">ball</span>
                      </span>
                    </div>
                    <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-white/10 dark:bg-black/10">
                      <div className="h-full rounded-full bg-[var(--ps-coral)] transition-all duration-500" style={{ width: `${progress}%` }} />
                    </div>
                  </div>
                </div>

                {/* Savol */}
                <div>
                  <div className="flex items-center justify-between gap-3">
                    <span className="ps-chip">
                      <Clock className="size-3.5 text-[var(--ps-purple)]" />
                      Raund {roundIdx + 1} / {questions.length}
                    </span>
                    <div className="flex items-center gap-1">
                      {(questions || []).map((_, i) => (
                        <span
                          key={i}
                          className={cn(
                            'h-2 rounded-full transition-all',
                            i < roundIdx ? 'w-2 bg-[var(--ps-purple)]' : i === roundIdx ? 'w-6 bg-[var(--ps-orange)]' : 'w-2 bg-[var(--ds-track)]'
                          )}
                        />
                      ))}
                    </div>
                  </div>
                  <SafeHtml
                    key={roundIdx}
                    as="h2"
                    className="mt-4 font-sans text-[16px] font-semibold leading-relaxed text-[var(--text-primary)] sm:text-[18px] [&_p]:m-0"
                    html={formatRichText(currentQ.text)}
                  />
                </div>

                {/* Variantlar */}
                {waitingOpponent ? (
                  <p className="mt-auto flex items-center justify-center gap-2 rounded-full bg-[var(--ps-neutral)] p-4 text-[13.5px] font-bold text-[var(--text-muted)]">
                    <Loader2 className="size-4 animate-spin text-[var(--ps-purple)]" /> Raqibning javobi kutilmoqda…
                  </p>
                ) : (
                  <div className="mt-auto space-y-2.5">
                    {(currentQ?.choices || []).map((c, i) => {
                      const isSelected = selectedChoice === c.id;
                      const isCorrect = correctChoiceId === c.id;
                      // Variant matni o'z harfi bilan kelsa ("B) 3, 6") — harfni doiraga olamiz.
                      const own = /^\s*([A-Fa-f])\s*[).]\s*([\s\S]*)$/.exec(c.text);
                      const label = own ? own[1].toUpperCase() : LETTERS[i] || String(i + 1);
                      const body = own ? own[2] : c.text;
                      let row = 'bg-[var(--ps-neutral)] text-[var(--text-primary)] hover:-translate-y-0.5 hover:bg-[var(--ps-lilac)] hover:text-[var(--ps-ink-solid)]';
                      let letter = 'bg-[var(--ps-paper)] text-[var(--text-primary)]';
                      if (selectedChoice !== null) {
                        if (isCorrect) { row = 'bg-[var(--ps-green)] text-white'; letter = 'bg-white/25 text-white'; }
                        else if (isSelected) { row = correctChoiceId === null ? 'bg-[var(--ps-purple)] text-white' : 'bg-[var(--ps-coral)] text-white'; letter = 'bg-white/25 text-white'; }
                        else row = 'bg-[var(--ps-neutral)] text-[var(--text-muted)] opacity-50';
                      }
                      return (
                        <button
                          key={c.id}
                          type="button"
                          disabled={selectedChoice !== null}
                          onClick={() => (mode === 'ai' ? answerAi(c.id) : answerLive(c.id))}
                          className={cn(
                            'flex w-full cursor-pointer items-center gap-3 rounded-full p-2 pr-5 text-left text-[14.5px] font-semibold transition-all duration-200 disabled:cursor-default',
                            row
                          )}
                        >
                          <span className={cn('inline-flex size-10 shrink-0 items-center justify-center rounded-full text-[14px] font-black', letter)}>
                            {label}
                          </span>
                          <SafeHtml as="span" className="flex-1" html={formatRichText(body)} />
                          {selectedChoice !== null && isCorrect && <CheckCircle2 className="size-5 shrink-0" />}
                          {selectedChoice !== null && isSelected && correctChoiceId !== null && !isCorrect && <XCircle className="size-5 shrink-0" />}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            </ArenaStage>
          );
        })()}

        {(mode === 'ai' || mode === 'live') && !currentQ && (
          <ArenaStage className="min-h-[420px]">
            <div className="relative my-auto flex flex-col items-center gap-4 text-center">
              <span className="inline-flex size-20 items-center justify-center rounded-full bg-[var(--ps-neutral)] text-[var(--text-muted)]">
                <Shield className="size-9" />
              </span>
              <h2 className="ps-display text-[28px]">Jangni ko&apos;rsatib bo&apos;lmadi</h2>
              <p className="max-w-xs text-[13.5px] text-[var(--text-muted)]">Savollar yuklanmadi. Boshqa fanni tanlab qayta urinib ko&apos;ring.</p>
              <button type="button" onClick={reset} className="ps-btn ps-btn-ink">
                <RotateCcw className="size-4" /> Arenaga qaytish
              </button>
            </div>
          </ArenaStage>
        )}

        {mode === 'result' && (
          <ArenaStage>
            <div className="relative my-auto flex flex-col items-center py-4 text-center">
              <div className="relative">
                <Ildizbek mood={isWin ? 'proud' : 'comeback'} size={128} />
                {isWin && (
                  <span className="absolute -right-3 -top-1 rotate-12 rounded-full bg-[var(--ps-green)] px-2.5 py-1 text-[11px] font-bold uppercase text-white">
                    G&apos;alaba!
                  </span>
                )}
              </div>

              <h2 className="ps-display mt-5 max-w-md text-[26px] sm:text-[32px]">{resultMsg}</h2>

              <div className="mt-5 flex items-center gap-4">
                <div className="text-center">
                  <p className="ps-num text-[44px] leading-none text-[var(--ps-purple)]">{myScore}</p>
                  <p className="mt-1 text-[11.5px] font-semibold text-[var(--text-muted)]">Siz</p>
                </div>
                <span className="inline-flex size-10 items-center justify-center rounded-full bg-[var(--ps-ink-solid)] text-[12px] font-black italic text-[var(--ps-orange)] dark:bg-[var(--ps-on-ink)]">VS</span>
                <div className="text-center">
                  <p className="ps-num text-[44px] leading-none text-[var(--ps-coral)]">{oppScore}</p>
                  <p data-no-translit className="mt-1 max-w-[120px] truncate text-[11.5px] font-semibold text-[var(--text-muted)]">{opponentName || 'Raqib'}</p>
                </div>
              </div>

              {arena && (
                <div className="relative mt-6 w-full max-w-sm overflow-hidden rounded-card bg-[var(--ps-purple)] p-5 text-white">
                  <span aria-hidden className="absolute -right-6 -top-6 size-20 rounded-full bg-white/20" />
                  <p className="relative text-[11px] font-bold uppercase opacity-75">Arena reytingi</p>
                  <div className="relative mt-1 flex items-center justify-center gap-3">
                    <p className="ps-num text-[36px] leading-none">
                      <StatNumber value={arena.elo_rating} />
                    </p>
                    {prevElo !== null && prevElo !== arena.elo_rating && (
                      <span className={cn('rounded-full px-3 py-1 font-mono text-[13px] font-bold', arena.elo_rating > prevElo ? 'bg-[var(--ps-green)]' : 'bg-[var(--ps-coral)]')}>
                        {arena.elo_rating > prevElo ? '+' : ''}{arena.elo_rating - prevElo}
                      </span>
                    )}
                  </div>
                  <p className="relative mt-1.5 text-[12.5px] font-semibold text-white/85">{arenaRankTitle(arena.elo_rating)}</p>
                </div>
              )}

              {lastBattleData?.net_stake_delta != null && lastBattleData.net_stake_delta !== 0 && (
                <div className={cn(
                  'mt-4 inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-xs font-bold',
                  lastBattleData.net_stake_delta > 0
                    ? 'bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30'
                    : 'bg-rose-500/20 text-rose-600 dark:text-rose-400 border border-rose-500/30'
                )}>
                  <Coins className="size-4" />
                  {lastBattleData.net_stake_delta > 0
                    ? `+${lastBattleData.net_stake_delta} tanga yutib oldingiz!`
                    : `${lastBattleData.net_stake_delta} tanga sarflandi`}
                </div>
              )}

              <div className="mt-5 flex flex-col gap-2.5 w-full max-w-sm">
                {battleId && (
                  <button
                    type="button"
                    onClick={() => {
                      soundFX.click();
                      startAiBattle(selectedStake, battleId);
                    }}
                    className="ps-btn ps-btn-ink w-full"
                  >
                    <Swords className="size-4 text-[var(--ps-orange)]" />
                    Yana bir marta kuch sinashamizmi? (Revansh)
                  </button>
                )}
                <button type="button" onClick={reset} className="ps-btn ps-btn-ghost w-full">
                  <RotateCcw className="size-4" /> Arenaga qaytish
                </button>
              </div>
            </div>
          </ArenaStage>
        )}

        <Dialog open={!!incomingChallenge} onOpenChange={(open) => { if (!open) respondChallenge(false); }}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <Swords className="size-5 text-[var(--ps-coral)]" /> Jang chaqiruvi
              </DialogTitle>
              <DialogDescription>
                <strong data-no-translit className="text-foreground">{incomingChallenge?.from?.name || 'Raqib'}</strong> sizni tezkor duelga chaqirmoqda. Jang qilasizmi?
              </DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <Button variant="outline" onClick={() => respondChallenge(false)}>Rad etish</Button>
              <Button onClick={() => respondChallenge(true)}>
                <Swords className="size-4" /> Qabul qilish
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </main>
      {/* O'qituvchi Sinf Jangi (PIN-kod) Modali */}
      <ClassBattleStudentModal
        open={showClassBattle}
        onOpenChange={setShowClassBattle}
        initialPin={classBattlePin}
      />

      <ViralDuelModal
        isOpen={showViralDuel}
        onClose={() => setShowViralDuel(false)}
        userScore={duelUserScore}
        isChallengerMode={isChallengerMode}
        duelToken={duelToken || undefined}
        onAcceptDuel={() => {
          setShowViralDuel(false);
          setMode('ghost');
        }}
      />
    </div>
  );
}
