import { headers } from "next/headers";

import { ClientRejected } from "@/components/client-rejected";
import { SettingsView } from "@/components/settings/settings-view";
import { isAcceptedUserAgent } from "@/lib/client-gate";

export default async function SettingsPage() {
  const headerList = await headers();
  const userAgent = headerList.get("user-agent");

  if (!isAcceptedUserAgent(userAgent)) {
    return <ClientRejected />;
  }

  return <SettingsView />;
}
