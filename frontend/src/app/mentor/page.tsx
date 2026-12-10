'use client';

import { useEffect, useRef, useState } from 'react';
import {
  ArrowUp, BarChart3, BookOpen, CalendarCheck, CalendarRange, Check, Copy, GraduationCap, History, ImagePlus, Loader2,
  MessageSquare, Mic, Plus, RefreshCw, Sparkles, Square, Target, Trash2, X,
} from 'lucide-react';
import { toast } from 'sonner';
import { useAuthStore } from '@/lib/auth-store';
import { API_URL, apiFetch, refreshAccessToken } from '@/lib/api-client';
import ModernAppLayout from '@/components/layout/ModernAppLayout';
import Ildizbek from '@/components/ildizbek/Ildizbek';
import { MentorMessage } from '@/components/MentorMessage';
import PlanProposalCard from '@/components/tutor/PlanProposalCard';
import LessonCard from '@/components/tutor/LessonCard';
import ExamPrepCard from '@/components/tutor/ExamPrepCard';
import { ChatAnalyticsCards, type AnalyticsCard } from '@/components/progress/LearningAnalytics';
import { useFeatureFlags } from '@/lib/features';
import {
  TUTOR_FLAG, TUTOR_MODES, askWithImage, invalidateTutor, lessonApi, streamTutor, transcribe, uzDate,
  type Conversation, type Lesson, type PracticeLink, type Plan, type Strategy, type TutorMode, type TutorStatus,
} from '@/lib/tutor';
import Link from 'next/link';
import { cn } from '@/lib/utils';
import { useIlmAlphabetEnabled } from '@/components/IlmAlphabetSync';
import { ilmAlphabetConvert } from '@/lib/ilm-alphabet';
import { useLanguageStore } from '@/lib/transliterate';

type ChatMessage = {
  sender: 'user' | 'ai'; text: string; time: string; plan?: Plan; practice?: PracticeLink[]; cards?: AnalyticsCard[];
  strategy?: Strategy;
};
type HistoryRow = { id: number; role: 'user' | 'assistant'; text: string; created_at: string; plan_id: number | null };
type Subject = { id: number; name: string; slug: string };

const SAMPLE_PROMPTS = [
  'Bu mavzudagi eng muhim qoidalarni qisqacha tushuntiring',
  'Milliy Sertifikat va DTM testlarida eng ko\'p tushadigan savollar',
  'Mavzu bo\'yicha 3 ta amaliy namunaviy savol bering',
  'Formula va atamalarni eslab qolish uchun mnemonika usuli',
];

const TUTOR_PROMPTS = [
  { text: "Bugun nima o'qisam bo'ladi?", hint: 'Natijalaringizga qarab tavsiya', icon: Target, tone: 'var(--ps-green)' },
  { text: 'Bugungi kun uchun reja tuz', hint: 'Vaqtingizga mos kunlik reja', icon: CalendarCheck, tone: 'var(--ps-purple)' },
  { text: "Progressimni ko'rsat", hint: "Ko'rsatkichlar va haftalik o'sish", icon: BarChart3, tone: 'var(--ps-orange)' },
  { text: 'Xatolarimni tahlil qil', hint: 'Ehtimoliy sabablar va zaif mavzular', icon: BookOpen, tone: 'var(--ps-sky)' },
  { text: 'Haftalik reja tuz', hint: '7 kunlik yo\'l xaritasi', icon: CalendarRange, tone: 'var(--ps-coral)' },
];

const INTENT_MESSAGES: Record<string, { text: string; send: boolean }> = {
  plan: { text: 'Bugungi kun uchun reja tuz', send: true },
  discuss: { text: 'Bugungi rejam haqida maslahat ber', send: false },
  tomorrow: { text: 'Ertangi kun uchun reja tuz', send: true },
};

const SUBJECT_KEY = 'ildizbek_subject';

function timeNow() {
  return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

/** Local YYYY-MM-DD ('sv' locale formats dates that way). */
const localDay = (d: Date) => d.toLocaleDateString('sv');

function groupLabel(iso: string) {
  const day = localDay(new Date(iso));
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);
  if (day === localDay(today)) return 'Bugun';
  if (day === localDay(yesterday)) return 'Kecha';
  return uzDate(day, false);
}

function ConversationList({
  conversations, activeId, busy, pendingDelete, onOpen, onNew, onDelete, onAskDelete,
}: {
  conversations: Conversation[];
  activeId: number | null;
  busy: boolean;
  pendingDelete: number | null;
  onOpen: (id: number) => void;
  onNew: () => void;
  onDelete: (id: number) => void;
  onAskDelete: (id: number | null) => void;
}) {
  const groups: { label: string; items: Conversation[] }[] = [];
  for (const c of conversations) {
    const label = groupLabel(c.updated_at);
    const last = groups[groups.length - 1];
    if (last?.label === label) last.items.push(c);
    else groups.push({ label, items: [c] });
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="p-3">
        <button type="button" onClick={onNew} disabled={busy} className="ps-btn-ink flex w-full cursor-pointer items-center justify-center gap-2 rounded-2xl px-4 py-2.5 text-sm font-semibold transition disabled:opacity-50">
          <Plus className="size-4" /> Yangi suhbat
        </button>
      </div>
      <nav aria-label="Suhbatlar tarixi" className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {conversations.length === 0 ? (
          <div className="flex flex-col items-center gap-2 px-4 py-10 text-center text-xs text-[var(--text-muted)]">
            <MessageSquare className="size-6 opacity-60" aria-hidden />
            Hali suhbatlar yo&apos;q. Birinchi savolingiz shu yerda saqlanadi.
          </div>
        ) : (
          groups.map((g) => (
            <div key={g.label} className="mb-3">
              <p className="ps-eyebrow px-2 pb-1.5 pt-1 text-[var(--text-muted)]">{g.label}</p>
              <ul className="space-y-0.5">
                {g.items.map((c) => {
                  const active = c.id === activeId;
                  const confirming = pendingDelete === c.id;
                  return (
                    <li key={c.id} className="group relative">
                      <button
                        type="button"
                        onClick={() => onOpen(c.id)}
                        disabled={busy}
                        aria-current={active ? 'true' : undefined}
                        className={cn(
                          'flex w-full cursor-pointer items-center gap-2 rounded-xl py-2 pl-3 pr-10 text-left text-[13px] transition disabled:cursor-not-allowed',
                          active
                            ? 'bg-[var(--ps-green)]/18 font-semibold text-foreground'
                            : 'text-[var(--text-secondary)] hover:bg-black/[0.04] hover:text-foreground dark:hover:bg-white/[0.06]',
                        )}
                      >
                        <MessageSquare className={cn('size-3.5 shrink-0', active ? 'text-[var(--ps-green-deep)]' : 'opacity-50')} aria-hidden />
                        <span className="truncate">{c.title}</span>
                      </button>
                      {confirming ? (
                        <span className="absolute right-1 top-1/2 flex -translate-y-1/2 items-center gap-0.5 rounded-lg bg-[var(--ps-paper)] p-0.5 shadow-sm">
                          <button type="button" onClick={() => onDelete(c.id)} aria-label={`"${c.title}" suhbatini o'chirish`} className="flex size-7 cursor-pointer items-center justify-center rounded-md bg-[var(--ps-coral)] text-white">
                            <Check className="size-3.5" />
                          </button>
                          <button type="button" onClick={() => onAskDelete(null)} aria-label="Bekor qilish" className="flex size-7 cursor-pointer items-center justify-center rounded-md text-[var(--text-secondary)] hover:bg-black/5 dark:hover:bg-white/10">
                            <X className="size-3.5" />
                          </button>
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => onAskDelete(c.id)}
                          disabled={busy}
                          aria-label={`"${c.title}" suhbatini o'chirish`}
                          className="absolute right-1.5 top-1/2 flex size-7 -translate-y-1/2 cursor-pointer items-center justify-center rounded-lg text-[var(--text-muted)] opacity-100 transition hover:bg-[var(--ps-coral)]/15 hover:text-[var(--ps-coral)] focus-visible:opacity-100 lg:opacity-0 lg:group-hover:opacity-100"
                        >
                          <Trash2 className="size-3.5" />
                        </button>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          ))
        )}
      </nav>
    </div>
  );
}

export default function MentorPage() {
  const { user, access } = useAuthStore();
  // Salomlashuv faqat brauzerda qo'shiladi: ism va vaqt serverda boshqacha chiqib, hydration xatosi berardi.
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [loadingThread, setLoadingThread] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [subject, setSubject] = useState<string | null>(null);
  const [mode, setMode] = useState<TutorMode | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [pendingDelete, setPendingDelete] = useState<number | null>(null);
  const [listOpen, setListOpen] = useState(false);
  const [copied, setCopied] = useState<number | null>(null);
  const [status, setStatus] = useState<TutorStatus | null>(null);
  const [image, setImage] = useState<File | null>(null);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [startingLesson, setStartingLesson] = useState(false);
  const lessonDone = lesson?.state === 'completed' || lesson?.state === 'needs_revision';
  const abortRef = useRef<AbortController | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const { isEnabled } = useFeatureFlags();
  // Flags come from localStorage on the client only; wait for mount so SSR and hydration match.
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const tutor = mounted && isEnabled(TUTOR_FLAG);
  useEffect(() => {
    if (!mounted || tutor) return;
    setMessages((m) => (m.length ? m : [{
      sender: 'ai',
      text: `Assalomu alaykum, ${user?.first_name || user?.username || ''}! Men sizning shaxsiy **AI O'quv Mentoriman**. Qaysi mavzuni tushunishda qiynalayapsiz yoki qanday test yechimini ko'rib chiqamiz?`,
      time: timeNow(),
    }]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mounted, tutor]);
  const intentHandled = useRef(false);
  const ilmEnabled = useIlmAlphabetEnabled();
  const script = useLanguageStore((st) => st.script);
  const ilmScript = ilmEnabled && script === 'latin';

  function loadConversations() {
    return apiFetch<{ conversations: Conversation[] }>('/api/tutor/chat/conversations/')
      .then((d) => setConversations(d.conversations))
      .catch(() => {});
  }

  // Ildizbek: threads list + ?intent= from the dashboard. Opens on a fresh chat.
  useEffect(() => {
    if (!access || !tutor) return;
    setMessages([]);
    loadConversations().then(() => {
      const intent = new URLSearchParams(window.location.search).get('intent');
      const preset = intent ? INTENT_MESSAGES[intent] : undefined;
      if (preset && !intentHandled.current) {
        intentHandled.current = true;
        window.history.replaceState(null, '', '/mentor');
        if (preset.send) send(preset.text);
        else setInput(preset.text);
      }
    });
    // Faqat login holati o'zgarganda: token yangilanishi (401 -> refresh) ochiq suhbatni tozalamasin.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [!!access, tutor]);

  useEffect(() => {
    if (!access || !tutor) return;
    apiFetch<TutorStatus>('/api/tutor/status/').then((st) => {
      setStatus(st);
      // Oxirgi tanlangan fan (shu brauzerda); bo'lmasa — asosiy fan (ro'yxatda birinchi).
      const saved = localStorage.getItem(SUBJECT_KEY);
      const pick = st.subjects?.find((x) => x.slug === saved) ?? st.subjects?.[0];
      if (pick) setSubject(pick.slug);
    }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [!!access, tutor]);

  // Sahifadan chiqilsa ochiq oqim va mikrofon yopilsin.
  useEffect(() => () => {
    abortRef.current?.abort();
    recorderRef.current?.stream.getTracks().forEach((t) => t.stop());
  }, []);

  async function startLesson() {
    setStartingLesson(true);
    try {
      setLesson(await lessonApi.start(subject));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Darsni boshlab bo'lmadi");
    } finally {
      setStartingLesson(false);
    }
  }

  async function toggleRecording() {
    if (recording) {
      recorderRef.current?.stop();
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      toast.error('Mikrofonga ruxsat berilmadi');
      return;
    }
    const rec = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      setRecording(false);
      if (!chunks.length) return;
      setTranscribing(true);
      try {
        const { text } = await transcribe(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }));
        // Matn darhol yuborilmaydi: o'quvchi tekshirib, keyin yuboradi.
        setInput((v) => (v ? `${v} ${text}` : text));
        inputRef.current?.focus();
      } catch (e) {
        toast.error(e instanceof Error ? e.message : "Ovozni o'qib bo'lmadi");
      } finally {
        setTranscribing(false);
      }
    };
    recorderRef.current = rec;
    rec.start();
    setRecording(true);
    setTimeout(() => rec.state === 'recording' && rec.stop(), 60000);
  }

  useEffect(() => {
    if (!access) return;
    apiFetch<{ subjects: Subject[]; selected_subject: string | null }>('/api/tests/')
      .then((d) => {
        setSubjects(d.subjects);
        setSubject((cur) => cur ?? d.selected_subject);
      })
      .catch((e) => toast.error(e instanceof Error ? e.message : 'Yuklashda xatolik yuz berdi'));
  }, [access]);

  useEffect(() => {
    // Faqat chat oynasining o'zi: scrollIntoView karta va sahifani ham surib, inputni tepaga chiqarib yuborardi.
    const el = scrollRef.current;
    el?.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
  }, [messages, sending]);

  // Yangi dars chat tepasida ochiladi: unga qaytamiz.
  useEffect(() => {
    if (lesson?.id) scrollRef.current?.scrollTo({ top: 0, behavior: 'smooth' });
  }, [lesson?.id]);

  // Auto-grow the composer up to its max height.
  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input]);

  async function openConversation(id: number) {
    if (sending) return;
    setListOpen(false);
    setPendingDelete(null);
    setActiveId(id);
    setError(null);
    setLoadingThread(true);
    try {
      const { messages: rows } = await apiFetch<{ messages: HistoryRow[] }>(`/api/tutor/chat/history/?conversation=${id}`);
      const planIds = [...new Set(rows.filter((r) => r.plan_id).map((r) => r.plan_id as number))].slice(-3);
      const plans = await Promise.all(planIds.map((pid) => apiFetch<Plan>(`/api/tutor/plans/${pid}/`).catch(() => null)));
      const byId = new Map(plans.filter(Boolean).map((p) => [p!.id, p!]));
      setMessages(rows.map((r) => ({
        sender: r.role === 'user' ? ('user' as const) : ('ai' as const),
        text: r.text,
        time: new Date(r.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        plan: r.plan_id ? byId.get(r.plan_id) : undefined,
      })));
    } catch {
      toast.error("Suhbatni ochib bo'lmadi");
      newChat();
    } finally {
      setLoadingThread(false);
    }
  }

  function newChat() {
    setActiveId(null);
    setMessages([]);
    setError(null);
    setListOpen(false);
    setPendingDelete(null);
    inputRef.current?.focus();
  }

  async function deleteConversation(id: number) {
    setPendingDelete(null);
    try {
      await apiFetch(`/api/tutor/chat/conversations/${id}/`, { method: 'DELETE' });
      invalidateTutor();
      setConversations((list) => list.filter((c) => c.id !== id));
      if (id === activeId) newChat();
      toast.success("Suhbat o'chirildi");
    } catch {
      toast.error("O'chirib bo'lmadi");
    }
  }

  function copyMessage(i: number, text: string) {
    // Copy what the student sees: the display layer shows the IlmIldizi script, the source stays plain Latin.
    navigator.clipboard?.writeText(ilmScript ? ilmAlphabetConvert(text) : text).then(() => {
      setCopied(i);
      setTimeout(() => setCopied((c) => (c === i ? null : c)), 1500);
    }).catch(() => {});
  }

  async function send(preset?: string) {
    const message = (preset ?? input).trim() || (image ? 'Rasmdagi masalani tushuntir' : '');
    if (!message || sending) return;
    setMessages((m) => [
      ...m,
      { sender: 'user', text: message, time: timeNow() },
      { sender: 'ai', text: '', time: timeNow() },
    ]);
    setInput('');
    setSending(true);
    setError(null);

    const setLast = (patch: Partial<ChatMessage>) =>
      setMessages((m) => {
        const c = [...m];
        c[c.length - 1] = { ...c[c.length - 1], ...patch };
        return c;
      });

    if (tutor && image) {
      const file = image;
      setImage(null);
      try {
        const r = await askWithImage(file, message, subject, activeId);
        setLast({ text: r.reply });
        setActiveId(r.conversation.id);
        loadConversations();
      } catch (e) {
        setLast({ text: e instanceof Error ? e.message : "Rasmni yuborib bo'lmadi." });
      } finally {
        setSending(false);
      }
      return;
    }

    if (tutor) {
      const controller = new AbortController();
      abortRef.current = controller;
      let full = '';
      try {
        const result = await streamTutor(
          message,
          subject,
          activeId,
          (delta) => {
            full += delta;
            setLast({ text: full });
          },
          (plan) => setLast({ plan }),
          (conv) => {
            setActiveId(conv.id);
            setConversations((list) => [
              { id: conv.id, title: conv.title, updated_at: new Date().toISOString() },
              ...list.filter((c) => c.id !== conv.id),
            ]);
          },
          mode,
          (practice) => setLast({ practice }),
          (cards) => setLast({ cards }),
          { signal: controller.signal, onStrategy: (strategy) => setLast({ strategy }) },
        );
        if (result === 'rate_limited') setLast({ text: "Juda ko'p so'rov yubordingiz, biroz kuting." });
        if (result === 'not_found') {
          setLast({ text: "Bu suhbat topilmadi. Yangi suhbat boshlandi — savolingizni qayta yuboring." });
          setActiveId(null);
        }
        loadConversations();
      } catch (e) {
        if (controller.signal.aborted) {
          // Server yozilgan qismni saqlaydi; bu yerda ham o'sha qism qoladi.
          setLast({ text: full ? `${full}\n\n_(to'xtatildi)_` : "_(to'xtatildi)_" });
          loadConversations();
        } else {
          setLast({ text: "Xatolik yuz berdi. Qaytadan urinib ko'ring." });
          setError('Xatolik yuz berdi.');
        }
      } finally {
        abortRef.current = null;
        setSending(false);
      }
      return;
    }

    try {
      let token = useAuthStore.getState().access;
      const doFetch = (t: string | null) =>
        fetch(`${API_URL}/api/learning/mentor/stream/`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...(t ? { Authorization: `Bearer ${t}` } : {}),
          },
          body: JSON.stringify({ message, subject }),
        });

      let res = await doFetch(token);
      if (res.status === 401) {
        token = await refreshAccessToken();
        res = await doFetch(token);
      }
      if (res.status === 429) {
        setLast({ text: "Juda ko'p so'rov yubordingiz, biroz kuting." });
        return;
      }
      if (!res.ok || !res.body) throw new Error('stream failed');

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let full = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';
        for (const part of parts) {
          if (!part.startsWith('data: ')) continue;
          const data = part.slice(6);
          if (data === '[DONE]') continue;
          try {
            const parsed = JSON.parse(data);
            if (parsed.delta) {
              full += parsed.delta;
              setLast({ text: full });
            }
          } catch {
            /* ignore partial JSON */
          }
        }
      }
    } catch {
      setLast({ text: "Xatolik yuz berdi. Qaytadan urinib ko'ring." });
      setError('Xatolik yuz berdi.');
    } finally {
      setSending(false);
    }
  }

  function clearChat() {
    setMessages([{ sender: 'ai', text: 'Suhbat tarixi tozalandi. Yangi savolingizni berishingiz mumkin!', time: timeNow() }]);
  }

  const assistantName = tutor ? 'Ildizbek' : 'AI Mentor';
  const subjectName = status?.subjects?.find((x) => x.slug === subject)?.name;
  const activeTitle = conversations.find((c) => c.id === activeId)?.title;
  const empty = tutor && messages.length === 0 && !loadingThread && !lesson;
  const firstName = user?.first_name || '';

  const list = (
    <ConversationList
      conversations={conversations}
      activeId={activeId}
      busy={sending}
      pendingDelete={pendingDelete}
      onOpen={openConversation}
      onNew={newChat}
      onDelete={deleteConversation}
      onAskDelete={setPendingDelete}
    />
  );

  return (
    <ModernAppLayout user={user} variant="pastel">
      <div className="mx-auto flex h-[calc(var(--tg-viewport,100dvh)-9.75rem)] w-full max-w-6xl gap-4 md:h-[calc(100dvh-6.5rem)]">
        {/* Suhbatlar tarixi (desktop) */}
        {tutor && <aside className="ps-card hidden w-64 shrink-0 overflow-hidden !rounded-card min-[1800px]:block">{list}</aside>}

        {/* Suhbatlar tarixi (mobil panel) */}
        {tutor && listOpen && (
          <div className="fixed inset-0 z-50 min-[1800px]:hidden" role="dialog" aria-modal="true" aria-label="Suhbatlar tarixi">
            <button type="button" aria-label="Yopish" onClick={() => setListOpen(false)} className="absolute inset-0 bg-black/40 backdrop-blur-[2px]" />
            <div className="ps-drawer absolute inset-y-0 left-0 flex w-[82%] max-w-80 flex-col pt-3 shadow-2xl">
              <div className="flex items-center justify-between px-4 pb-1">
                <p className="ps-display text-[20px]">Suhbatlar</p>
                <button type="button" onClick={() => setListOpen(false)} aria-label="Yopish" className="flex size-9 cursor-pointer items-center justify-center rounded-full hover:bg-black/5 dark:hover:bg-white/10">
                  <X className="size-4" />
                </button>
              </div>
              {list}
            </div>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col gap-3">
          {/* Sarlavha */}
          <header className="ps-card relative shrink-0 overflow-hidden !rounded-card px-3 py-2.5 sm:px-4">
            <div className="flex items-center justify-between gap-3">
              <div className="flex min-w-0 items-center gap-3">
                {tutor && (
                  <button type="button" onClick={() => setListOpen(true)} aria-label="Suhbatlar tarixi" className="relative flex size-10 shrink-0 cursor-pointer items-center justify-center rounded-xl hover:bg-black/5 min-[1800px]:hidden dark:hover:bg-white/10">
                    <History className="size-5" />
                    {conversations.length > 0 && (
                      <span className="absolute right-1 top-1 flex min-w-4 items-center justify-center rounded-full bg-[var(--ps-green-deep)] px-1 text-[10px] font-bold leading-4 text-white">
                        {conversations.length}
                      </span>
                    )}
                  </button>
                )}
                <div className="relative shrink-0 rounded-2xl bg-[var(--ps-green)]/15 p-0.5">
                  <Ildizbek mood={sending ? 'reading' : 'happy'} size={44} />
                  <span className="absolute bottom-0.5 right-0.5 size-2.5 rounded-full border-2 border-[var(--ps-paper)] bg-[var(--ps-green-deep)]" aria-hidden />
                </div>
                <div className="min-w-0">
                  <h1 className="ps-display truncate text-[20px] sm:text-[22px]">
                    {assistantName}
                    <span className="text-[var(--ps-coral)]">.</span>
                  </h1>
                  <p className="truncate text-[12px] text-[var(--text-secondary)]" aria-live="polite">
                    {sending ? "O'ylayapti..." : tutor ? (activeTitle || "Shaxsiy o'quv hamrohingiz") : "DTM & Milliy Sertifikat bo'yicha repetitor"}
                    {tutor && !sending && subjectName && <span className="text-[var(--text-muted)]"> · {subjectName}</span>}
                  </p>
                </div>
              </div>
              {tutor ? (
                <button type="button" onClick={newChat} disabled={sending} className="ps-chip shrink-0 cursor-pointer min-[1800px]:hidden" aria-label="Yangi suhbat">
                  <Plus className="size-3.5" />
                  <span className="hidden sm:inline">Yangi suhbat</span>
                </button>
              ) : (
                <button type="button" onClick={clearChat} className="ps-chip shrink-0 cursor-pointer" aria-label="Suhbatni tozalash">
                  <RefreshCw className="size-3.5" />
                  <span className="hidden sm:inline">Tozalash</span>
                </button>
              )}
            </div>
          </header>

          {/* O'qitish uslubi (faqat Ildizbek) */}
          {tutor && (
            <div className="flex shrink-0 items-center gap-1.5 overflow-x-auto px-0.5 pb-0.5 scrollbar-none">
              <div role="radiogroup" aria-label="O'qitish uslubi" className="flex items-center gap-1.5">
              {TUTOR_MODES.map((m) => (
                <button
                  key={m.label}
                  type="button"
                  role="radio"
                  aria-checked={mode === m.id}
                  title={m.hint}
                  aria-label={`${m.label}: ${m.hint}`}
                  disabled={sending}
                  onClick={() => setMode(m.id)}
                  className={cn(
                    'shrink-0 cursor-pointer rounded-full px-3.5 py-1.5 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-60',
                    mode === m.id
                      ? 'bg-[var(--ps-green-deep)] text-white'
                      : 'border border-[var(--border)] bg-[var(--ps-paper)] text-[var(--text-secondary)] hover:text-foreground',
                  )}
                >
                  {m.label}
                </button>
              ))}
              </div>
              {status?.lessons && (
                <button
                  type="button"
                  disabled={sending || startingLesson || (!!lesson && !lessonDone)}
                  onClick={startLesson}
                  title="Ildizbek zaif mavzuingizni tanlab, tushuntiradi va savol bilan tekshiradi"
                  className="ml-auto flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full bg-[var(--ps-green)]/20 px-3.5 py-1.5 text-xs font-semibold text-[var(--ps-green-deep)] transition hover:bg-[var(--ps-green)]/30 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {startingLesson ? <Loader2 className="size-3.5 animate-spin" /> : <GraduationCap className="size-3.5" />}
                  Dars boshlash
                </button>
              )}
            </div>
          )}



          {/* Ildizbek: qaysi fan bo'yicha gaplashamiz (kontekst, darslar va savollar shu fandan). */}
          {tutor && (status?.subjects?.length ?? 0) > 1 && (
            <div role="radiogroup" aria-label="Fan" className="flex shrink-0 items-center gap-1.5 overflow-x-auto px-0.5 pb-0.5 scrollbar-none">
              <span className="shrink-0 pr-1 text-[11.5px] font-semibold text-[var(--text-muted)]">Fan:</span>
              {status!.subjects!.map((s) => (
                <button
                  key={s.slug}
                  type="button"
                  role="radio"
                  aria-checked={subject === s.slug}
                  disabled={sending}
                  title={s.mine ? undefined : "Bu fandan hali natijangiz yo'q"}
                  onClick={() => {
                    setSubject(s.slug);
                    localStorage.setItem(SUBJECT_KEY, s.slug);
                  }}
                  className={cn(
                    'shrink-0 cursor-pointer rounded-full px-3 py-1 text-[12px] font-semibold transition disabled:cursor-not-allowed disabled:opacity-60',
                    subject === s.slug
                      ? 'bg-[var(--ps-ink-solid)] text-[var(--ps-on-ink)]'
                      : cn('border border-[var(--border)] bg-[var(--ps-paper)] hover:text-foreground', s.mine ? 'text-[var(--text-secondary)]' : 'text-[var(--text-muted)]'),
                  )}
                >
                  {s.name}
                </button>
              ))}
            </div>
          )}

          {/* Fanlar (faqat eski AI Mentor rejimida) */}
          {!tutor && subjects.length > 0 && (
            <div className="flex shrink-0 items-center gap-1.5 overflow-x-auto px-0.5 pb-0.5 scrollbar-none">
              {subjects.map((s) => (
                <button
                  key={s.slug}
                  type="button"
                  onClick={() => setSubject(s.slug)}
                  aria-pressed={subject === s.slug}
                  className={cn(
                    'shrink-0 cursor-pointer rounded-full px-3.5 py-1.5 text-xs font-semibold transition',
                    subject === s.slug
                      ? 'bg-[var(--ps-ink-solid)] text-[var(--ps-on-ink)]'
                      : 'border border-[var(--border)] bg-[var(--ps-paper)] text-[var(--text-secondary)] hover:text-foreground',
                  )}
                >
                  {s.name}
                </button>
              ))}
            </div>
          )}

          {error && (
            <div role="alert" className="shrink-0 rounded-2xl bg-[var(--ps-coral)]/15 p-3 text-xs font-semibold text-foreground">
              {error}
            </div>
          )}

          {/* Suhbat */}
          <div className="ps-card @container flex min-h-0 flex-1 flex-col overflow-hidden !rounded-card">
            <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto p-3.5 sm:p-6">
              {loadingThread ? (
                <div className="flex h-full items-center justify-center text-[var(--text-muted)]">
                  <Loader2 className="size-5 animate-spin" aria-label="Yuklanmoqda" />
                </div>
              ) : empty ? (
                <div className="mx-auto flex min-h-full max-w-2xl flex-col items-center justify-center py-6 text-center">
                  <div className="rounded-full bg-[var(--ps-green)]/15 p-3">
                    <Ildizbek mood="happy" size={112} />
                  </div>
                  <h2 className="ps-display mt-5 text-[26px] leading-tight @xl:text-[34px]">
                    Salom{firstName ? `, ${firstName}` : ''}! Bugun nimani{' '}
                    <span className="text-[var(--ps-purple)]">o&apos;rganamiz</span>
                    <span className="text-[var(--ps-coral)]">?</span>
                  </h2>
                  <p className="mt-2 max-w-md text-[14px] leading-relaxed text-[var(--text-secondary)]">
                    Men test natijalaringiz va bilim xaritangizni bilaman: tushuntiraman, reja tuzaman, jadval va misollar bilan ko&apos;rsataman.
                  </p>
                  <div className="mt-6 grid w-full gap-2.5 @lg:grid-cols-2">
                    {TUTOR_PROMPTS.map((p, i) => (
                      <button
                        key={p.text}
                        type="button"
                        disabled={sending}
                        onClick={() => send(p.text)}
                        className={cn(
                          'group flex cursor-pointer items-center gap-3 rounded-2xl bg-black/[0.03] p-3 text-left ring-1 ring-black/[0.05] transition hover:-translate-y-0.5 hover:bg-black/[0.05] dark:bg-white/[0.04] dark:ring-white/10 dark:hover:bg-white/[0.07]',
                          i === TUTOR_PROMPTS.length - 1 && '@lg:col-span-2',
                        )}
                      >
                        <span className="flex size-10 shrink-0 items-center justify-center rounded-xl" style={{ background: `color-mix(in srgb, ${p.tone} 22%, transparent)` }}>
                          <p.icon className="size-[18px]" style={{ color: p.tone }} aria-hidden />
                        </span>
                        <span className="min-w-0">
                          <span className="block text-[13.5px] font-semibold text-foreground">{p.text}</span>
                          <span className="block text-[12px] text-[var(--text-muted)]">{p.hint}</span>
                        </span>
                      </button>
                    ))}
                  </div>
                  <ExamPrepCard />
                </div>
              ) : (
                <div className="mx-auto max-w-3xl space-y-5">
                  {/* Dars chat ichida: xabarlar bilan birga aylanadi, yozish maydoni doim pastda qoladi. */}
                  {lesson && (
                    <LessonCard
                      key={lesson.id}
                      lesson={lesson}
                      onClose={() => setLesson(null)}
                      onChange={setLesson}
                      onNewLesson={startLesson}
                      starting={startingLesson}
                    />
                  )}
                  {!tutor && messages.length <= 1 && (
                    <div className="space-y-2 pb-2">
                      <span className="ps-eyebrow text-[var(--text-muted)]">Tezkor savollar</span>
                      <div className="flex flex-wrap gap-2">
                        {SAMPLE_PROMPTS.map((p) => (
                          <button key={p} type="button" disabled={sending} onClick={() => send(p)} className="inline-flex cursor-pointer items-center gap-1.5 rounded-2xl bg-[var(--ps-purple)]/12 px-3.5 py-2 text-left text-xs font-medium text-foreground transition hover:-translate-y-0.5">
                            <Sparkles className="size-3.5 shrink-0 text-[var(--ps-purple)]" />
                            <span>{p}</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {messages.map((m, i) => (
                    <div key={i} className={cn('flex items-start gap-2.5', m.sender === 'user' && 'flex-row-reverse')}>
                      {m.sender === 'ai' && (
                        <div className="mt-0.5 shrink-0 rounded-full bg-[var(--ps-green)]/15 p-0.5">
                          <Ildizbek mood={m.text ? 'happy' : 'reading'} size={32} animate={false} />
                        </div>
                      )}

                      <div className={cn('group/msg min-w-0', m.sender === 'user' ? 'max-w-[85%] sm:max-w-[75%]' : 'max-w-full flex-1')}>
                        <div
                          className={cn(
                            'text-[13.5px] leading-relaxed sm:text-sm',
                            m.sender === 'user'
                              ? 'rounded-2xl rounded-tr-md bg-[var(--ps-ink-solid)] px-4 py-2.5 font-medium text-[var(--ps-on-ink)]'
                              : 'rounded-2xl rounded-tl-md bg-[var(--ps-cream)] px-4 py-3 text-foreground',
                          )}
                        >
                          {m.sender === 'user' ? (
                            <p className="whitespace-pre-line">{m.text}</p>
                          ) : m.text ? (
                            <>
                              <MentorMessage text={m.text} />
                              {m.plan && <PlanProposalCard plan={m.plan} />}
                              {m.practice && m.practice.length > 0 && (
                                <div className="mt-3 grid gap-2 border-t border-[var(--border)] pt-3 sm:grid-cols-2">
                                  {m.practice.map((p) => (
                                    <Link
                                      key={p.href}
                                      href={p.href}
                                      className="group/pl flex flex-col rounded-xl border border-[var(--border)] bg-[var(--ps-paper)] px-3 py-2 transition hover:border-[var(--ps-green-deep)]"
                                    >
                                      <span className="flex items-center gap-1.5 text-[13px] font-semibold text-foreground">
                                        <Target className="size-3.5 shrink-0 text-[var(--ps-green-deep)]" aria-hidden />
                                        {p.title}
                                      </span>
                                      <span className="mt-0.5 text-[11.5px] text-[var(--text-secondary)]">{p.reason}</span>
                                    </Link>
                                  ))}
                                </div>
                              )}
                            </>
                          ) : (
                            <span className="flex items-center gap-1.5 py-1 text-[var(--text-secondary)]" aria-label={`${assistantName} javob yozyapti`}>
                              {[0, 1, 2].map((d) => (
                                <span key={d} className="size-1.5 animate-bounce rounded-full bg-current" style={{ animationDelay: `${d * 150}ms` }} />
                              ))}
                            </span>
                          )}
                        </div>
                        {m.cards && m.cards.length > 0 && <ChatAnalyticsCards cards={m.cards} />}
                        <div className={cn('mt-1 flex items-center gap-2 px-1 text-[11px] text-[var(--text-muted)]', m.sender === 'user' && 'justify-end')}>
                          {/* Server UTC, brauzer mahalliy vaqtda chizadi — farq kutilgan. */}
                          <span className="font-mono" suppressHydrationWarning>{m.time}</span>
                          {m.strategy && (
                            <span title={m.strategy.reason} className="rounded-full bg-[var(--ps-green)]/15 px-2 py-0.5 font-semibold text-[var(--ps-green-deep)]">
                              Usul: {m.strategy.label}
                            </span>
                          )}
                          {m.sender === 'ai' && m.text && (
                            <button
                              type="button"
                              onClick={() => copyMessage(i, m.text)}
                              aria-label="Javobni nusxalash"
                              className="flex cursor-pointer items-center gap-1 rounded-md px-1.5 py-0.5 transition hover:bg-black/5 hover:text-foreground sm:opacity-0 sm:group-hover/msg:opacity-100 dark:hover:bg-white/10"
                            >
                              {copied === i ? <Check className="size-3" /> : <Copy className="size-3" />}
                              {copied === i ? 'Nusxalandi' : 'Nusxa'}
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Yozish maydoni */}
            <div className="shrink-0 px-3 pb-3 pt-1 sm:px-6 sm:pb-4">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  send();
                }}
                className="mx-auto flex max-w-3xl flex-wrap items-end gap-2 rounded-[22px] bg-black/[0.035] p-1.5 pl-4 ring-1 ring-black/[0.06] transition focus-within:ring-2 focus-within:ring-[var(--ps-green-deep)]/40 dark:bg-white/[0.05] dark:ring-white/10"
              >
                {image && (
                  <span className="flex w-full items-center gap-2 pt-1 text-[12px] text-[var(--text-secondary)]">
                    <ImagePlus className="size-3.5" aria-hidden />
                    <span className="truncate">{image.name}</span>
                    <button type="button" onClick={() => setImage(null)} aria-label="Rasmni olib tashlash" className="flex size-6 cursor-pointer items-center justify-center rounded-full hover:bg-black/5 dark:hover:bg-white/10">
                      <X className="size-3" />
                    </button>
                  </span>
                )}
                <textarea
                  ref={inputRef}
                  rows={1}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                      e.preventDefault();
                      send();
                    }
                  }}
                  placeholder={`${assistantName}ga savol yozing...`}
                  aria-label={`${assistantName}ga savol`}
                  disabled={sending}
                  className="max-h-40 min-h-[40px] flex-1 resize-none bg-transparent py-2.5 text-[14px] leading-snug outline-none placeholder:text-[var(--text-muted)]"
                />
                {status?.image && (
                  <>
                    <input
                      ref={fileRef}
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        e.target.value = '';
                        if (f && f.size > 4 * 1024 * 1024) toast.error("Rasm 4 MB dan katta bo'lmasin");
                        else if (f) setImage(f);
                      }}
                    />
                    <button type="button" onClick={() => fileRef.current?.click()} disabled={sending} aria-label="Masala rasmini biriktirish" className="flex size-10 shrink-0 cursor-pointer items-center justify-center rounded-full text-[var(--text-secondary)] transition hover:bg-black/5 disabled:opacity-35 dark:hover:bg-white/10">
                      <ImagePlus className="size-5" />
                    </button>
                  </>
                )}
                {status?.voice && (
                  <button
                    type="button"
                    onClick={toggleRecording}
                    disabled={sending || transcribing}
                    aria-pressed={recording}
                    aria-label={recording ? "Yozishni to'xtatish" : 'Ovoz bilan yozish'}
                    className={cn(
                      'flex size-10 shrink-0 cursor-pointer items-center justify-center rounded-full transition disabled:opacity-35',
                      recording ? 'animate-pulse bg-[var(--ps-coral)] text-white' : 'text-[var(--text-secondary)] hover:bg-black/5 dark:hover:bg-white/10',
                    )}
                  >
                    {transcribing ? <Loader2 className="size-4 animate-spin" /> : <Mic className="size-5" />}
                  </button>
                )}
                {sending && abortRef.current ? (
                  <button
                    type="button"
                    onClick={() => abortRef.current?.abort()}
                    className="ps-btn-ink flex size-10 shrink-0 cursor-pointer items-center justify-center rounded-full transition"
                    aria-label="Javobni to'xtatish"
                  >
                    <Square className="size-3.5 fill-current" />
                  </button>
                ) : (
                  <button
                    type="submit"
                    disabled={sending || (!input.trim() && !image)}
                    className="ps-btn-ink flex size-10 shrink-0 cursor-pointer items-center justify-center rounded-full transition disabled:opacity-35"
                    aria-label="Yuborish"
                  >
                    {sending ? <Loader2 className="size-4 animate-spin" /> : <ArrowUp className="size-5 stroke-[2.5]" />}
                  </button>
                )}
              </form>
              {tutor && (
                <p className="mt-1.5 text-center text-[11px] text-[var(--text-muted)]">
                  Enter — yuborish, Shift+Enter — yangi qator. Ildizbek xato qilishi mumkin.
                </p>
              )}
            </div>
          </div>
        </div>
      </div>
    </ModernAppLayout>
  );
}
