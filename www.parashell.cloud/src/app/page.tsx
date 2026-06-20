import { HeroGrainGradient } from "@/components/home/hero-grain-gradient";

export default function Home() {
  return (
    <main className="page-shell py-24">
      <h1 className="page-heading">
        Parashell is an AI-driven CAD
        <br />
        for creating and editing large assemblies.
      </h1>
      <div className="mt-g3">
        <HeroGrainGradient />
      </div>
    </main>
  );
}
