'use client';

/* Ildiz AI (backend: backend/tutor/). Tiplar va SSE oqimi. */

import type { AnalyticsCard } from '@/components/progress/LearningAnalytics';
import { API_URL, apiFetch, refreshAccessToken } from './api-client';
import { invalidateApi } from './api-cache';
import { useAuthStore } from './auth-store';

export const TUTOR_FLAG = 'ildiz_ai_tutor';

export type TaskStatus = 'pending' | 'started' | 'completed' | 'skipped';

export type PlanTask = {
  id: number;
  scheduled_date: string;
  task_type: 'revision' | 'diagnostic' | 'practice' | 'new_topic' | 'mixed' | 'checkpoint';
  title: string;
  duration_minutes: number;
  difficulty: string;
  priority: 'high' | 'medium' | 'low';
  status: TaskStatus;
  reason: string;
  subject: { id: number; name: string } | null;
  topic: { id: number; title: string } | null;
  href: string;
  /** Faqat Twin yozgan haqiqiy javoblar — vazifani belgilash bu yerga hech narsa yozmaydi. */
  evidence?: { answers: number; correct: number; mastery_before?: number; mastery_after?: number } | null;
  learning_state?: 'assigned' | 'started' | 'completed' | 'assessment_recorded' | 'improvement_observed';
};

export type Plan = {
  id: number;
  plan_type: 'daily' | 'weekly' | 'exam';
  status: 'proposed' | 'active' | 'archived' | 'cancelled';
  title: string;
  objective: string;
  exam_target: string;
  period_start: string;
  period_end: string;
  generated_by: 'ai' | 'rules';
  estimated_minutes: number;
  progress: { completed: number; total: number };
  tasks: PlanTask[];
};

export type TodayPlan = {
  date: string;
  plan: { id: number; title: string; objective: string; plan_type: Plan['plan_type']; generated_by: string } | null;
  tasks: PlanTask[];
  progress: { completed: number; total: number; minutes_total: number; minutes_done: number };
  proposed_plan_id: number | null;
  /** Yangi natijalar asosida taklif qilingan yangilanish — hech qachon avtomatik qabul qilinmaydi. */
  plan_update?: { plan_id: number; replaces_plan_id: number; added: string[]; removed: string[]; reason: string } | null;
  week: { date: string; completed: number; total: number }[];
};

export const TODAY_PATH = '/api/tutor/plans/today/';

// Brauzerlarda 'uz-UZ' lokali ko'pincha yo'q ("M12 10, Thu" chiqadi) — nomlar qo'lda.
const UZ_MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];
export const UZ_WEEKDAYS = ['yakshanba', 'dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba'];

/** "2026-12-10" -> "payshanba, 10-dekabr" (weekday=false: "10-dekabr"). */
export function uzDate(iso: string, weekday = true) {
  const d = new Date(`${iso}T00:00:00`);
  const day = `${d.getDate()}-${UZ_MONTHS[d.getMonth()]}`;
  return weekday ? `${UZ_WEEKDAYS[d.getDay()]}, ${day}` : day;
}

export const PRIORITY_LABEL: Record<PlanTask['priority'], string> = { high: 'Muhim', medium: "O'rta", low: 'Qo\'shimcha' };

export function invalidateTutor() {
  invalidateApi('/api/tutor/');
}

export async function setTaskStatus(taskId: number, status: TaskStatus) {
  const t = await apiFetch<PlanTask>(`/api/tutor/tasks/${taskId}/`, { method: 'PATCH', body: JSON.stringify({ status }) });
  invalidateTutor();
  return t;
}

export async function acceptPlan(planId: number, replace = false) {
  const p = await apiFetch<Plan>(`/api/tutor/plans/${planId}/accept/`, {
    method: 'POST',
    body: JSON.stringify({ replace }),
  });
  invalidateTutor();
  return p;
}

export async function generatePlan(planType: Plan['plan_type'] = 'daily') {
  const p = await apiFetch<Plan>('/api/tutor/plans/generate/', { method: 'POST', body: JSON.stringify({ plan_type: planType }) });
  invalidateTutor();
  return p;
}

/** SSE chat. `onDelta` matn bo'laklari, `onPlan` taklif qilingan reja uchun. */
export type TutorMode = 'teacher' | 'socratic' | 'exam' | 'quick';
export const TUTOR_MODES: { id: TutorMode | null; label: string; hint: string }[] = [
  { id: null, label: 'Avto', hint: "Uslubni natijalaringizga qarab Ildizbek tanlaydi" },
  { id: 'teacher', label: "O'qituvchi", hint: 'Oddiydan murakkabga, misollar bilan' },
  { id: 'socratic', label: 'Sokratik', hint: "Javobni o'zingiz topasiz, men yo'naltiraman" },
  { id: 'exam', label: 'Imtihon', hint: 'Xatolar tahlili va mashq havolalari' },
  { id: 'quick', label: 'Tezkor', hint: 'Qisqa va aniq javob' },
];
/** Links built by the server from real data (never written by the LLM). */
export type PracticeLink = { title: string; href: string; reason: string };

export type Conversation = { id: number; title: string; updated_at: string; message_count?: number };

/** conversation=null starts a new thread; the server announces it first via onConversation. */
export async function streamTutor(
  message: string,
  subject: string | null,
  conversation: number | null,
  onDelta: (text: string) => void,
  onPlan: (plan: Plan) => void,
  onConversation?: (c: Pick<Conversation, 'id' | 'title'>) => void,
  mode: TutorMode | null = null,
  onPractice?: (links: PracticeLink[]) => void,
  onCards?: (cards: AnalyticsCard[]) => void,
  opts: { signal?: AbortSignal; onStrategy?: (s: Strategy) => void } = {},
): Promise<'ok' | 'rate_limited' | 'not_found'> {
  const doFetch = (t: string | null) =>
    fetch(`${API_URL}/api/tutor/chat/stream/`, {
      method: 'POST',
      signal: opts.signal,
      headers: { 'Content-Type': 'application/json', ...(t ? { Authorization: `Bearer ${t}` } : {}) },
      body: JSON.stringify({ message, subject, ...(conversation ? { conversation } : {}), ...(mode ? { mode } : {}) }),
    });
  let res = await doFetch(useAuthStore.getState().access);
  if (res.status === 401) res = await doFetch(await refreshAccessToken());
  if (res.status === 429) return 'rate_limited';
  if (res.status === 404) return 'not_found';
  if (!res.ok || !res.body) throw new Error('stream failed');

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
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
        if (parsed.delta) onDelta(parsed.delta);
        if (parsed.plan) onPlan(parsed.plan);
        if (parsed.conversation) onConversation?.(parsed.conversation);
        if (Array.isArray(parsed.practice)) onPractice?.(parsed.practice);
        if (Array.isArray(parsed.cards)) onCards?.(parsed.cards);
        if (parsed.strategy) opts.onStrategy?.(parsed.strategy);
      } catch {
        /* partial JSON */
      }
    }
  }
  invalidateTutor();
  return 'ok';
}

/** Avto rejimda server tanlagan o'qitish usuli (tutor/teaching.py). */
export type Strategy = { key: string; label: string; reason: string };

/** Bu o'quvchiga nimalar ochiq — server har endpointda yana tekshiradi. */
export type TutorStatus = {
  enabled: boolean;
  tier?: 'free' | 'pro' | 'pro_max' | 'staff';
  lessons?: boolean;
  image?: boolean;
  voice?: boolean;
  multimodal_locked?: boolean;
  /** O'quvchining fanlari birinchi (mine), keyin qolganlari. */
  subjects?: { id: number; name: string; slug: string; mine: boolean }[];
};

export type Lesson = {
  id: number;
  state: 'not_started' | 'in_progress' | 'awaiting_answer' | 'feedback' | 'completed' | 'needs_revision';
  state_label: string;
  topic: { id: number; title: string };
  subject: string | null;
  strategy: Strategy;
  step: number;
  total_steps: number;
  explanation: string;
  explanation_by: 'ai' | 'rules';
  feedback: string;
  checks: { total: number; correct: number };
  question: { id: number; body: string; image_url: string | null; options: { id: number; text: string }[] } | null;
  revision_href?: string;
  practice_href?: string;
  result?: { is_correct: boolean; correct_option_id: number | null; duplicate: boolean };
};

const post = <T,>(path: string, body: unknown = {}) =>
  apiFetch<T>(path, { method: 'POST', body: JSON.stringify(body) });

export const lessonApi = {
  start: (subject: string | null, topicId?: number) =>
    post<Lesson>('/api/tutor/lessons/', { ...(subject ? { subject } : {}), ...(topicId ? { topic_id: topicId } : {}) }),
  check: (id: number) => post<Lesson>(`/api/tutor/lessons/${id}/check/`),
  answer: (id: number, optionId: number, timeSpentSec: number) =>
    post<Lesson>(`/api/tutor/lessons/${id}/answer/`, { option_id: optionId, time_spent_sec: timeSpentSec }),
  next: (id: number) => post<Lesson>(`/api/tutor/lessons/${id}/next/`),
};

export function askWithImage(image: File, message: string, subject: string | null, conversation: number | null) {
  const fd = new FormData();
  fd.append('image', image);
  fd.append('message', message);
  if (subject) fd.append('subject', subject);
  if (conversation) fd.append('conversation', String(conversation));
  return apiFetch<{ conversation: Pick<Conversation, 'id' | 'title'>; reply: string }>('/api/tutor/chat/image/', {
    method: 'POST', body: fd, signal: AbortSignal.timeout(45000),
  });
}

export function transcribe(audio: Blob) {
  const fd = new FormData();
  fd.append('audio', audio, audio.type.includes('ogg') ? 'voice.ogg' : audio.type.includes('mp4') ? 'voice.m4a' : 'voice.webm');
  return apiFetch<{ text: string }>('/api/tutor/chat/transcribe/', { method: 'POST', body: fd, signal: AbortSignal.timeout(45000) });
}
