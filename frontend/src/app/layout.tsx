import type { Metadata } from 'next';
import '@/styles/globals.css';

export const metadata: Metadata = {
  title: 'Qur\'an AI Assistant — Islamic Knowledge System',
  description: 'Multi-agent AI system for Qur\'an, Hadith, and Tafseer research. Ask questions in Roman Urdu and receive comprehensive, sourced answers.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="ur" dir="ltr">
      <body>{children}</body>
    </html>
  );
}
