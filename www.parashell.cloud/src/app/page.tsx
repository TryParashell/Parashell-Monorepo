import { SiteNavbar } from "@/components/site-navbar";
import { HeroShader } from "@/components/hero-shader";
import { SiteFooter } from "@/components/site-footer";

export default function Home() {
  return (
    <main
      id="top"
      className="shell flex flex-1 flex-col items-center text-center"
    >
      <SiteNavbar />
      <section className="section hero-section flex flex-col items-center">
        <HeroShader />
        <div className="hero-content flex flex-col items-center">
          <h1 className="hero-title font-display text-5xl font-semibold tracking-tight sm:text-6xl">
            CAD designed for the AI-era
          </h1>
          <p className="hero-subtitle mt-4 max-w-2xl text-m leading-8">
            Parashell is an AI-backed CAD (Computer Aided Design) capable of
            creating and editing large assemblies.
          </p>
        </div>
      </section>
      <section className="section showcase-section flex flex-col items-center pb-24 pt-10">
        <h2 className="font-display text-4xl font-semibold tracking-tight sm:text-5xl">
          See it in action
        </h2>
        <p className="showcase-subtitle mt-4 max-w-2xl text-lg leading-8">
          Because f*ck believing what we say
        </p>
        <div className="showcase-video mt-10">
          <video
            src="/ui-assets/demos/placeholder1.webm"
            autoPlay
            loop
            muted
            playsInline
          />
        </div>
      </section>
      <SiteFooter />
    </main>
  );
}
