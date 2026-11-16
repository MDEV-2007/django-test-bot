import type { Metadata } from 'next';

// Faqat brauzer tabi sarlavhasi. Indekslash qoidalari o'zgartirilmagan.
export const metadata: Metadata = {
  title: "O'qituvchi paneli",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
