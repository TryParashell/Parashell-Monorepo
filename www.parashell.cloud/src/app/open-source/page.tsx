import { Button } from "@/components/ui/button";
import { Highlighter } from "@/components/ui/highlighter";

export default function OpenSource() {
  return (
    <main className="page-shell py-24">
      <h1 className="page-heading">
        The{" "}
        <Highlighter action="highlight" color="#87CEFA">
          core components
        </Highlighter>{" "}
        of Parashell are licensed
        <br />
        under the{" "}
        <Highlighter action="underline" color="#FF9800">
          LGPL-2.0-or-later
        </Highlighter>{" "}
        license.
      </h1>
      <div className="mt-8 flex justify-center">
        <Button
          asChild
          variant="default"
          className="h-12 gap-2 rounded-lg px-8 text-base"
        >
          <a
            href="https://github.com/TryParashell/Parashell"
            target="_blank"
            rel="noopener noreferrer"
          >
            Go to GitHub
          </a>
        </Button>
      </div>
      <div className="mx-auto mt-20 flex max-w-2xl flex-col gap-12">
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            FreeCAD origins
          </h2>
          <p className="text-muted-foreground">
            Parashell was originally forked from FreeCAD because of how reliable
            it is. The agent and other proprietary features are built on top of
            it.
          </p>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">Improvements</h2>
          <p className="text-muted-foreground">
            Regular improvements from the base FreeCAD are routinely committed
            to our fork.
          </p>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">Attribution</h2>
          <p className="text-muted-foreground">
            The FreeCAD community has done amazing work for two decades. Without
            them, Parashell would never have been possible.
          </p>
        </section>
      </div>
    </main>
  );
}
