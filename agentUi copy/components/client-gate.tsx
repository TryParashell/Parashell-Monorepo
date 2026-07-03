"use client"

import * as React from "react"

import { isAcceptedUserAgent } from "@/lib/client-gate"
import { ClientRejected } from "@/components/client-rejected"

function subscribe(): () => void {
  return () => {}
}

function getClientSnapshot(): boolean {
  if (typeof navigator === "undefined") return false
  return isAcceptedUserAgent(navigator.userAgent)
}

function getServerSnapshot(): boolean {
  return true
}

export function ClientGate({ children }: { children: React.ReactNode }) {
  const accepted = React.useSyncExternalStore(
    subscribe,
    getClientSnapshot,
    getServerSnapshot
  )

  if (!accepted) {
    return <ClientRejected />
  }

  return <>{children}</>
}
