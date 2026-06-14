import { SiteNavbar } from "@/components/site-navbar";
import { HeroShader } from "@/components/hero-shader";

export default function Home() {
  return (
    <main
      id="top"
      className="shell flex flex-1 flex-col items-center pt-40 text-center"
    >
      <SiteNavbar />
      <section className="section hero-section flex flex-col items-center">
        <HeroShader />
        <div className="hero-content flex flex-col items-center">
          <h1 className="font-display text-4xl font-semibold tracking-tight text-foreground sm:text-5xl">
            CAD designed for the AI-era
          </h1>
          <p className="mt-4 max-w-xl text-m leading-8 text-muted-foreground">
            Parashell is an AI-backed CAD (Computer Aided Design) capable of
            creating and editing large assemblies.
          </p>
        </div>
      </section>
    </main>
  );
}
