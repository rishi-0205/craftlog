import type { Metadata, Viewport } from "next";
import "@fontsource/ibarra-real-nova/400.css";
import "@fontsource/ibarra-real-nova/600.css";
import "@fontsource/ibarra-real-nova/400-italic.css";
import "@fontsource/ibarra-real-nova/600-italic.css";
import "@fontsource-variable/fustat";
import "@fontsource/noto-sans-devanagari/400.css";
import "@fontsource/noto-sans-devanagari/600.css";
import "@fontsource/noto-serif-devanagari/400.css";
import { PhoneFrame } from "@/components/shell/PhoneFrame";
import { ThemeScript } from "@/components/ui/ThemeScript";
import { BRAND } from "@/lib/brand";
import { WarmupProvider } from "@/lib/WarmupContext";
import "./globals.css";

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
    <html lang="en" suppressHydrationWarning>
      <head>
        <ThemeScript />
      </head>
      <body>
        <WarmupProvider>
          <PhoneFrame>{children}</PhoneFrame>
        </WarmupProvider>
      </body>
    </html>
  );
}
