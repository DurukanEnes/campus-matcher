// A straight two-colour gradient shows a visible edge where it starts and ends. These follow an
// ease-in-out curve instead, written as extra stops, so the change is slow at both ends.

const STOPS = 9;

function channels(hex: string): [number, number, number] {
  return [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16)) as [number, number, number];
}

const ease = (t: number) => t * t * (3 - 2 * t);

/** A CSS gradient for the `backgroundImage` style. Colours are #RRGGBB; `alpha` fades from the first to the second value. */
export function easedGradient(from: string, to: string, angle = 180, alpha: [number, number] = [1, 1]): string {
  const start = channels(from);
  const end = channels(to);
  const stops = Array.from({ length: STOPS }, (_, index) => {
    const position = index / (STOPS - 1);
    const mix = ease(position);
    const rgb = start.map((value, channel) => Math.round(value + (end[channel] - value) * mix));
    const opacity = alpha[0] + (alpha[1] - alpha[0]) * mix;
    return `rgba(${rgb.join(", ")}, ${opacity.toFixed(3)}) ${(position * 100).toFixed(1)}%`;
  });
  return `linear-gradient(${angle}deg, ${stops.join(", ")})`;
}
