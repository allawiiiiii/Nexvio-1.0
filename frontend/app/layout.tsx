import type { Metadata } from "next";
import { Inter, DM_Serif_Display } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

const serif = DM_Serif_Display({
  subsets: ["latin"],
  weight: "400",
  variable: "--font-serif",
});

export const metadata: Metadata = {
  title: "Nexvio",
  description: "AI-driven ekonomi för svenska småföretag",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="sv"
      className={`${inter.variable} ${serif.variable} h-full antialiased`}
    >
      <body className="min-h-screen bg-[#FDFBF7] text-[#201C18]">
        {children}
      </body>
    </html>
  );
}