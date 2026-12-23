// Every green is a shade of one hue (157°); only lightness and saturation change.
export const colors = {
  ink: "#183329",
  muted: "#566A62",
  canvas: "#F7F7F2",
  surface: "#FFFFFF",
  primary: "#176B4B",
  primaryDark: "#104F37",
  primaryMid: "#2A8160",
  primaryLine: "#74A793",
  primaryTint: "#B7D7CB",
  primaryPale: "#D0E6DE",
  primarySoft: "#E5F1EC",
  /** Supporting text on a primary surface. */
  onPrimaryMuted: "#D8E9E2",
  lime: "#C9E9A3",
  peach: "#F7D8C8",
  lavender: "#E9E4F6",
  line: "#E3E9E7",
  danger: "#A83E33",
  dangerSoft: "#FCEBE7",
  shadow: "#183329",
} as const;

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  xxl: 32,
  xxxl: 40,
} as const;

export const radii = {
  sm: 10,
  md: 16,
  lg: 22,
  pill: 999,
} as const;

export const typography = {
  display: 34,
  title: 25,
  heading: 18,
  body: 15,
  label: 14,
  caption: 12,
} as const;

/** The smallest touch target, in points (Fitts's law). */
export const touchTarget = 44;

/** Durations in milliseconds. Feedback starts at once; no step makes the member wait. */
export const motion = {
  fast: 110,
  standard: 200,
  enter: 320,
  stagger: 90,
  breathe: 700,
} as const;
