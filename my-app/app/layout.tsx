import type { Metadata } from 'next';
import { Geist, Geist_Mono } from 'next/font/google';
import './globals.css';
import ToastProvider from './components/ToastProvider';

const geistSans = Geist({
  variable: '--font-geist-sans',
  subsets: ['latin'],
  display: 'swap',
});

const geistMono = Geist_Mono({
  variable: '--font-geist-mono',
  subsets: ['latin'],
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'Nebula Invest — AI Portfolio Studio',
  description:
    'Mean-variance portfolio optimization with Ledoit-Wolf shrinkage and Black-Litterman expected returns, rendered honestly: every number on screen comes from the optimizer.',
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    // The font variables live on <html> so `--font-geist-sans` is in scope for
    // the `--font-sans` token that Tailwind's preflight applies to <html>.
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable}`}>
      <body className="bg-canvas text-ink antialiased">
        {children}
        <ToastProvider />
      </body>
    </html>
  );
}
