import type { Metadata } from "next"

import { Toaster } from "@/components/ui/sonner"

import "./globals.css"

export const metadata: Metadata = {
  title: "psembed",
  description:
    "QtWe/QtWc embed",
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className="h-svh overflow-hidden antialiased">
        {children}
        <Toaster />
      </body>
    </html>
  )
}
