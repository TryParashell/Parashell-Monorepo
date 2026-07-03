import { Badge } from "@/components/ui/badge";
import { Highlighter } from "@/components/ui/highlighter";

export default function Parametrics() {
  return (
    <main className="page-shell py-24">
      <h1 className="page-heading">
        Export your model{" "}
        <Highlighter action="highlight" color="#87CEFA">
          natively
        </Highlighter>{" "}
        to
        <br />
        <Highlighter action="underline" color="#FF9800">
          SolidWorks, CATIA, NX, Creo
        </Highlighter>{" "}
        and more.
      </h1>
      <div className="mt-8 flex justify-center">
        <Badge variant="secondary">Coming soon</Badge>
      </div>
      <div className="mx-auto mt-20 flex max-w-2xl flex-col gap-12">
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            Native exports, not lossy conversions
          </h2>
          <p className="text-muted-foreground">
            Parametrics will hand your model off to the CAD systems your team
            already runs. Export natively to SolidWorks, CATIA, NX, Creo, and
            others instead of fighting with neutral formats that lose detail
            along the way.
          </p>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            Fits your existing pipeline
          </h2>
          <p className="text-muted-foreground">
            Build in Parashell, then drop the result straight into the workflow
            your colleagues, suppliers, and customers depend on. No lock-in, no
            forcing everyone onto one tool.
          </p>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="font-heading text-xl text-foreground">
            Parametric history is coming too
          </h2>
          <p className="text-muted-foreground">
            The first exports will carry your geometry across faithfully. After
            that, Parametrics will carry the full parametric history with it, so
            the features and edits stay live in the destination CAD system too.
          </p>
        </section>
      </div>
    </main>
  );
}
