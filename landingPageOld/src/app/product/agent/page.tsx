import { Button } from "@/components/ui/button";
import { Highlighter } from "@/components/ui/highlighter";

const WAITLIST_URL = "https://forms.gle/NmD4uoE63Nsz3bBX9";

export default function Agent() {
  return (
    <main className="page-shell py-24">
      <h1 className="page-heading">
        The Parashell{" "}
        <Highlighter action="highlight" color="#87CEFA">
          Agent
        </Highlighter>{" "}
        builds and edits
        <br />
        entire{" "}
        <Highlighter action="underline" color="#FF9800">
          assemblies
        </Highlighter>{" "}
        for you.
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
            Autonomous by design
          </h2>
          <p className="text-muted-foreground">
            The Agent plans, writes, and executes CAD operations on its own. You
            describe the outcome you want, and it works through the steps to get
            there across your whole model.
          </p>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            Built for large assemblies
          </h2>
          <p className="text-muted-foreground">
            Most AI CAD tools stop at single parts. The Agent reasons about many
            parts, constraints, and relationships at once, so it holds up on the
            assemblies real engineering work depends on.
          </p>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            Driven by code
          </h2>
          <p className="text-muted-foreground">
            Under the hood the Agent interfaces with CAD through code, the most
            adaptable way to drive a modeler. That flexibility is what lets it
            handle work no fixed set of buttons could.
          </p>
        </section>
      </div>
    </main>
  );
}
