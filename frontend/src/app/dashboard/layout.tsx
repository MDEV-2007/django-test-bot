import type { Metadata } from 'next';

// Faqat brauzer tabi sarlavhasi. Indekslash qoidalari o'zgartirilmagan (robots.ts / sitemap.ts).
export const metadata: Metadata = {
  title: "Bosh sahifa",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
