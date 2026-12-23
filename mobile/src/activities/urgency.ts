import { parseTime } from "./postRules";

/** A plan is urgent from three hours before its start until its end. */
const SOON_MINUTES = 3 * 60;

/**
 * Says in words how soon a plan is ("Starts in 40 min"), so urgency never depends on a colour.
 * `date` and `time` are the labels of an Activity: "Today" and "18:30–19:30".
 * Null when the plan is not today, starts later, or has ended.
 */
export function urgencyWords(date: string, time: string, now: Date): string | null {
  if (date !== "Today") return null;
  const [start, end] = time.split("–").map(parseTime);
  if (start === undefined || end === undefined) return null;
  const minute = now.getHours() * 60 + now.getMinutes();
  if (minute >= end) return null;
  if (minute >= start) return "Happening now";
  const left = start - minute;
  if (left > SOON_MINUTES) return null;
  const hours = Math.floor(left / 60);
  const minutes = left % 60;
  return `Starts in ${[hours ? `${hours} h` : "", minutes ? `${minutes} min` : ""].filter(Boolean).join(" ")}`;
}
