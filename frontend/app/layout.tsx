import type { Metadata, Viewport } from "next";
import {
  Fustat,
  Ibarra_Real_Nova,
  Noto_Sans_Devanagari,
  Noto_Serif_Devanagari,
} from "next/font/google";
import { PhoneFrame } from "@/components/shell/PhoneFrame";
import { ThemeScript } from "@/components/ui/ThemeScript";
import { BRAND } from "@/lib/brand";
import "./globals.css";

const ibarra = Ibarra_Real_Nova({
  subsets: ["latin"],
  weight: ["400", "600"],
  style: ["normal", "italic"],
  variable: "--font-ibarra",
  display: "swap",
});

const fustat = Fustat({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"],
  variable: "--font-fustat",
  display: "swap",
});

const devaSans = Noto_Sans_Devanagari({
  subsets: ["devanagari"],
  variable: "--font-deva-sans",
  display: "swap",
});

const devaSerif = Noto_Serif_Devanagari({
  subsets: ["devanagari"],
  variable: "--font-deva-serif",
  display: "swap",
});

export const metadata: Metadata = {
  title: BRAND.name,
  description: BRAND.tagline,
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#1C1C1C" },
    { media: "(prefers-color-scheme: light)", color: "#FFF9F2" },
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${ibarra.variable} ${fustat.variable} ${devaSans.variable} ${devaSerif.variable}`}
    >
      <head>
        <ThemeScript />
      </head>
      <body>
        <PhoneFrame>{children}</PhoneFrame>
      </body>
    </html>
  );
}
