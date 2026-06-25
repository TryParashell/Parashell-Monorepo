import { Button } from "@/components/ui/button";
import { Highlighter } from "@/components/ui/highlighter";

const WAITLIST_URL = "https://forms.gle/NmD4uoE63Nsz3bBX9";

export default function Cortex() {
  return (
    <main className="page-shell py-24">
      <h1 className="page-heading">
        <Highlighter action="highlight" color="#87CEFA">
          Cortex
        </Highlighter>{" "}
        keeps your models
        <br />
        and your{" "}
        <Highlighter action="underline" color="#FF9800">
          machine
        </Highlighter>{" "}
        safe.
      </h1>
      <div className="mt-8 flex justify-center">
        <Button
          asChild
          variant="default"
          className="h-12 gap-2 rounded-lg px-8 text-base"
        >
          <a href={WAITLIST_URL} target="_blank" rel="noopener noreferrer">
            Join the waitlist
          </a>
        </Button>
      </div>
      <div className="mx-auto mt-20 flex max-w-2xl flex-col gap-12">
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            Why Cortex exists
          </h2>
          <p className="text-muted-foreground">
            Parashell drives CAD by running code in the background, because code
            is the most adaptable way to control a modeler. That power comes
            with real risk: a malicious file or a prompt injection could try to
            turn that same code against you.
          </p>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            Smarter than approve or deny
          </h2>
          <p className="text-muted-foreground">
            Asking you to approve every single action trains you to click
            &ldquo;allow&rdquo; without reading. Cortex inspects what the AI is
            about to run and surfaces only the genuinely risky operations, so
            your attention lands where it matters.
          </p>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">Stay in flow</h2>
          <p className="text-muted-foreground">
            Routine, safe edits run uninterrupted. You review the handful of
            actions that actually carry risk, instead of rubber-stamping a wall
            of prompts on everything the Agent touches.
          </p>
        </section>
      </div>
    </main>
  );
}
