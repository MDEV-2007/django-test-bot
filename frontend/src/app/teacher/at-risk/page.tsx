'use client';

import { useEffect, useState } from 'react';
import { AlertTriangle, TrendingDown, Clock, BookOpen, Shield } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import TeacherShell from '@/components/teacher/TeacherShell';
import PageHeader from '@/components/panel/PageHeader';
import Reveal from '@/components/motion/Reveal';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';

type Student = {
  profile_id: number;
  username: string;
  risk_score: number;
  risk_level: 'high' | 'medium' | 'low';
  factors: string[];
  days_active_30: number;
  gap_days: number;
  mastery_avg: number;
};

type AtRiskData = {
  enabled: boolean;
  students: Student[];
  model_missing?: boolean;
};

function riskColor(level: string) {
  if (level === 'high') return 'bg-[var(--danger-soft)] text-[var(--danger-text)]';
  if (level === 'medium') return 'bg-[var(--warning-soft)] text-[var(--warning-text)]';
  return 'bg-[var(--success-soft)] text-[var(--success-text)]';
}

function riskLabel(level: string) {
  if (level === 'high') return 'Yuqori xavf';
  if (level === 'medium') return "O'rtacha xavf";
  return 'Past xavf';
}

export default function TeacherAtRiskPage() {
  const { access } = useAuthStore();
  const [data, setData] = useState<AtRiskData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!access) return;
    apiFetch<AtRiskData>('/api/panel/intelligence/at-risk/')
      .then(setData)
      .catch((e) => toast.error(e instanceof Error ? e.message : "Yuklashda xatolik"))
      .finally(() => setLoading(false));
  }, [access]);

  const high = data?.students.filter((s) => s.risk_level === 'high') ?? [];
  const medium = data?.students.filter((s) => s.risk_level === 'medium') ?? [];

  return (
    <TeacherShell>
      <div className="space-y-6">
        <PageHeader
          title="Xavf tahlili"
          description="O'quvchilarning o'zlashtirish xavfi. Faqat sizning sinfingizdagi o'quvchilar ko'rsatiladi."
        />

        {loading ? (
          <div className="space-y-3">
            <Skeleton className="h-24 w-full rounded-xl" />
            <Skeleton className="h-24 w-full rounded-xl" />
            <Skeleton className="h-24 w-full rounded-xl" />
          </div>
        ) : !data?.enabled ? (
          <Card className="border-dashed">
            <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
              <Shield className="size-10 text-muted-foreground" />
              <p className="text-muted-foreground">Xavf tahlili hozircha yoqilmagan.</p>
            </CardContent>
          </Card>
        ) : data.model_missing ? (
          <Card className="border-dashed">
            <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
              <AlertTriangle className="size-10 text-muted-foreground" />
              <p className="text-muted-foreground">Xavf modeli hali tayyorlanmagan. Yetarli ma&apos;lumot to&apos;plangandan keyin avtomatik ishga tushadi.</p>
            </CardContent>
          </Card>
        ) : data.students.length === 0 ? (
          <Card className="border-dashed">
            <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
              <Shield className="size-10 text-[var(--success-text)]" />
              <p className="font-medium">Barcha o&apos;quvchilar yaxshi holatda!</p>
              <p className="text-sm text-muted-foreground">Hozircha xavfli o&apos;quvchi aniqlanmadi.</p>
            </CardContent>
          </Card>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-3">
              <Reveal>
                <Card>
                  <CardContent className="flex items-center gap-3 py-4">
                    <div className="flex size-10 items-center justify-center rounded-xl bg-[var(--danger-soft)]">
                      <AlertTriangle className="size-5 text-[var(--danger-text)]" />
                    </div>
                    <div>
                      <p className="text-2xl font-bold">{high.length}</p>
                      <p className="text-xs text-muted-foreground">Yuqori xavf</p>
                    </div>
                  </CardContent>
                </Card>
              </Reveal>
              <Reveal delay={0.05}>
                <Card>
                  <CardContent className="flex items-center gap-3 py-4">
                    <div className="flex size-10 items-center justify-center rounded-xl bg-[var(--warning-soft)]">
                      <TrendingDown className="size-5 text-[var(--warning-text)]" />
                    </div>
                    <div>
                      <p className="text-2xl font-bold">{medium.length}</p>
                      <p className="text-xs text-muted-foreground">O&apos;rtacha xavf</p>
                    </div>
                  </CardContent>
                </Card>
              </Reveal>
              <Reveal delay={0.1}>
                <Card>
                  <CardContent className="flex items-center gap-3 py-4">
                    <div className="flex size-10 items-center justify-center rounded-xl bg-[var(--tone-ai-soft)]">
                      <BookOpen className="size-5 text-[var(--tone-ai-text)]" />
                    </div>
                    <div>
                      <p className="text-2xl font-bold">{data.students.length}</p>
                      <p className="text-xs text-muted-foreground">Jami tahlil qilingan</p>
                    </div>
                  </CardContent>
                </Card>
              </Reveal>
            </div>

            <div className="space-y-3">
              {data.students.map((student, i) => (
                <Reveal key={student.profile_id} delay={i * 0.03}>
                  <Card className="transition-shadow hover:shadow-md">
                    <CardContent className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
                      <div className="flex items-center gap-3">
                        <div className={cn(
                          'flex size-10 items-center justify-center rounded-full text-sm font-bold',
                          riskColor(student.risk_level),
                        )}>
                          {Math.round(student.risk_score * 100)}
                        </div>
                        <div>
                          <p className="font-semibold">@{student.username}</p>
                          <div className="flex flex-wrap gap-1.5 mt-1">
                            <Badge variant="outline" className={cn('text-[11px]', riskColor(student.risk_level))}>
                              {riskLabel(student.risk_level)}
                            </Badge>
                            {student.factors.map((f, fi) => (
                              <Badge key={fi} variant="outline" className="text-[11px] text-muted-foreground">
                                {f}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      </div>
                      <div className="flex gap-4 text-xs text-muted-foreground sm:text-right">
                        <div>
                          <p className="font-medium text-foreground">{student.days_active_30}</p>
                          <p>Faol kun (30k)</p>
                        </div>
                        <div>
                          <p className="font-medium text-foreground">{student.gap_days}</p>
                          <p>Tanaffus (kun)</p>
                        </div>
                        <div>
                          <p className="font-medium text-foreground">{Math.round(student.mastery_avg * 100)}%</p>
                          <p>O&apos;zlashtirish</p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                </Reveal>
              ))}
            </div>
          </>
        )}
      </div>
    </TeacherShell>
  );
}
