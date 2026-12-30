import "./globals.css";
export const metadata = { title: "KIET Skyline", description: "Tap a building. Get your answer." };
export default function Root({ children }: { children: React.ReactNode }) {
  return (<html lang="en"><body>{children}</body></html>);
}
