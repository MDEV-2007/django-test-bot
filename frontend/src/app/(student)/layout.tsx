import AppShell from '@/components/AppShell';

export default function StudentLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      {children}
    </div>
  );
}
