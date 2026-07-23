import "./scroll-progress.css";
import { createSignal, onCleanup, onMount } from "solid-js";

export function ScrollProgress() {
  const [progress, setProgress] = createSignal(0);

  const update = () => {
    const scrollable =
      document.documentElement.scrollHeight - window.innerHeight;
    setProgress(scrollable > 0 ? Math.min(window.scrollY / scrollable, 1) : 0);
  };

  onMount(() => {
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    onCleanup(() => {
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    });
  });

  return (
    <div
      data-component="scroll-progress"
      role="progressbar"
      aria-label="Page scroll progress"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(progress() * 100)}
    >
      <div
        data-slot="scroll-progress-bar"
        style={{ transform: `scaleX(${progress()})` }}
      />
    </div>
  );
}
