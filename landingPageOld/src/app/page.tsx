import { HeroActions } from "@/components/home/hero-actions";
import { HeroGrainGradient } from "@/components/home/hero-grain-gradient";
import { FeatureSection } from "@/components/home/feature-section";
import { Highlighter } from "@/components/ui/highlighter";

export default function Home() {
  return (
    <main className="page-shell py-24">
      <h1 className="page-heading">
        Parashell is an{" "}
        <Highlighter action="highlight" color="#87CEFA">
          AI-driven CAD
        </Highlighter>
        <br />
        for creating and editing{" "}
        <Highlighter action="underline" color="#FF9800">
          large assemblies
        </Highlighter>
        .
      </h1>
      <HeroActions />
      <div className="mt-20">
        <HeroGrainGradient />
      </div>
      <FeatureSection />
    </main>
  );
}
