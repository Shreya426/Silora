import "./globals.css";
import "./product.css";
import "./experience.css";
export const metadata = { title: "Silora" };
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-background text-foreground">{children}</body>
    </html>
  );
}
