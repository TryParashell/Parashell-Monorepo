export default function Home() {
  return (
    <main className="shell flex flex-1 flex-col items-center pt-32 text-center">
      <section className="section flex flex-col items-center">
        <h1 className="font-display text-4xl font-semibold tracking-tight text-foreground sm:text-5xl">
          CAD designed for the AI-era
        </h1>
        <p className="mt-4 max-w-xl text-lg leading-8 text-muted-foreground">
          Parashell is an AI-backed CAD (Computer Aided Design) capable of
          creating and editing large assemblies.
        </p>
      </section>
    </main>
  );
}
