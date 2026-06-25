import { Badge } from "@/components/ui/badge";
import { Highlighter } from "@/components/ui/highlighter";

export default function Quick() {
  return (
    <main className="page-shell py-24">
      <h1 className="page-heading">
        Hit{" "}
        <Highlighter action="highlight" color="#87CEFA">
          space
        </Highlighter>
        , say the edit,
        <br />
        and watch it happen in{" "}
        <Highlighter action="underline" color="#FF9800">
          under a second
        </Highlighter>
        .
      </h1>
      <div className="mt-8 flex justify-center">
        <Badge variant="secondary">Coming soon</Badge>
      </div>
      <div className="mx-auto mt-20 flex max-w-2xl flex-col gap-12">
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            One keystroke, one command
          </h2>
          <p className="text-muted-foreground">
            Press space, type something like &ldquo;Extrude by 5,&rdquo; and a
            focused agent carries it out end to end in under a second. No
            hunting through toolbars, no dialogs to fill in.
          </p>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            Built for momentum
          </h2>
          <p className="text-muted-foreground">
            Quick is for the small, constant edits that make up real modeling.
            It keeps your hands on the keyboard and your attention on the design
            instead of the interface.
          </p>
        </section>
      </div>
    </main>
  );
}
