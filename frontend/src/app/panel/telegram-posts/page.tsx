import PageHeader from '@/components/panel/PageHeader';
import { MarketingSection } from '@/app/panel/growth/marketing-sections';

export default function TelegramPostsPage() {
  return (
    <div className="space-y-6">
      <PageHeader title="Telegram postlar" description="Platforma ma'lumotlaridan Telegram kanal uchun post tayyorlash va yuborish." />
      <MarketingSection tab="generator" />
    </div>
  );
}
