import { headers } from "next/headers"

import { HomeClient } from "@/app/home-client"
import { ClientRejected } from "@/components/client-rejected"
import { isAcceptedUserAgent } from "@/lib/client-gate"

export default async function Home() {
  const headerList = await headers()
  const userAgent = headerList.get("user-agent")

  if (!isAcceptedUserAgent(userAgent)) {
    return <ClientRejected />
  }

  return <HomeClient />
}
