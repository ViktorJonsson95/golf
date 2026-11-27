import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
// Kitet först, så att appens egna regler i globals.css vinner vid krock
import "../styles/globals.css";
import "../styles/wii-ui.css";
import "../styles/podium.css"
import "../styles/transparent.css" // TEST: genomskinliga komponenter, ta bort raden för att ändra tillbaka
import "../styles/wii-theme.css" // Blått tema från spelarsidan: .wii-glass, .wii-glass-title, .wii-tile
import BgVideo from "@/components/BgVideo";
import Navbar from "../components/Navbar";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});


export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
      // The script below sets data-theme before React loads, which React
      // would otherwise report as a mismatch with the server's HTML
      suppressHydrationWarning
    >

      <body className="h-dvh flex flex-col">
        {/* Applies the saved theme from ThemeToggle before the page is
            drawn, so it doesn't flash the wrong theme on load */}
        <script
          dangerouslySetInnerHTML={{
            __html: `try { if (localStorage.getItem("wii-theme") === "blue") document.documentElement.dataset.theme = "blue"; } catch {}`,
          }}
        />
        <BgVideo />
        <Navbar />
        {children}
      </body>
    </html>
  );
}
