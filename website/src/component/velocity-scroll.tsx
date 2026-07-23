import { onCleanup, onMount } from "solid-js";

export function VelocityScroll() {
  onMount(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");

    let current = window.scrollY;
    let target = window.scrollY;
    let frame = 0;
    let running = false;
    const ease = 0.16;

    const maxScroll = () =>
      document.documentElement.scrollHeight - window.innerHeight;

    const clampTarget = () => {
      target = Math.max(0, Math.min(target, maxScroll()));
    };

    const step = () => {
      const delta = target - current;
      if (Math.abs(delta) < 0.5) {
        current = target;
        window.scrollTo(0, current);
        running = false;
        return;
      }
      current += delta * ease;
      window.scrollTo(0, current);
      frame = requestAnimationFrame(step);
    };

    const onWheel = (event: WheelEvent) => {
      if (event.ctrlKey || event.defaultPrevented || reduce.matches) return;
      const scale =
        event.deltaMode === 1
          ? 16
          : event.deltaMode === 2
            ? window.innerHeight
            : 1;
      event.preventDefault();
      current = window.scrollY;
      target = (running ? target : current) + event.deltaY * scale;
      clampTarget();
      if (!running) {
        running = true;
        frame = requestAnimationFrame(step);
      }
    };

    const onResize = () => {
      if (!running) {
        current = window.scrollY;
        target = window.scrollY;
      } else {
        clampTarget();
      }
    };

    window.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("resize", onResize);

    onCleanup(() => {
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("resize", onResize);
      cancelAnimationFrame(frame);
    });
  });

  return null;
}
