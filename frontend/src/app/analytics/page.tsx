import { redirect } from 'next/navigation';

// Analitika endi alohida /progress sahifasida — eski havolalar yo'naltiriladi.
export default function AnalyticsPage() {
  redirect('/progress');
}
