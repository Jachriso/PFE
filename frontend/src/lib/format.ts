const euroFormat = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR" });

/** "4,40 €" from a number or a decimal string of the API ("4.40"). */
export function euros(value: number | string | null | undefined): string {
  return euroFormat.format(Number(value ?? 0));
}

export function toNumber(value: number | string | null | undefined): number {
  return Number(value ?? 0);
}

const dayFormat = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long" });
const shortDayFormat = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long" });
const timeFormat = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" });

/** Dates of the API ("2026-12-07") are local days: parse them without time-zone shift. */
function parseDay(value: string): Date {
  const [y, m, d] = value.split("-").map(Number);
  return new Date(y, m - 1, d);
}

/** "lundi 7 décembre" */
export function longDay(value: string): string {
  return dayFormat.format(parseDay(value));
}

/** "7 décembre" */
export function shortDay(value: string): string {
  return shortDayFormat.format(parseDay(value));
}

/** "samedi 5 décembre à 23h59" from an ISO date-time. */
export function deadline(value: string): string {
  const date = new Date(value);
  return `${dayFormat.format(date)} à ${timeFormat.format(date).replace(":", "h")}`;
}

/** "dans 3 jours", "dans 5 heures", "dans 20 minutes" */
export function timeLeft(value: string, now = new Date()): string {
  const minutes = Math.round((new Date(value).getTime() - now.getTime()) / 60000);
  if (minutes <= 0) return "c'est terminé";
  if (minutes < 60) return `dans ${minutes} minute${minutes > 1 ? "s" : ""}`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `dans ${hours} heure${hours > 1 ? "s" : ""}`;
  const days = Math.round(hours / 24);
  return `dans ${days} jours`;
}

export function plural(count: number, singular: string, pluralForm = `${singular}s`): string {
  return `${count} ${count > 1 ? pluralForm : singular}`;
}

const compactDayFormat = new Intl.DateTimeFormat("fr-FR", { weekday: "short", day: "numeric", month: "short" });
const monthFormat = new Intl.DateTimeFormat("fr-FR", { month: "long" });

/** "lun. 14 déc." : a pickup day in a small space (chip, table). */
export function compactDay(value: string): string {
  return compactDayFormat.format(parseDay(value));
}

/** "décembre" from the first day of a month ("2026-12-01"). */
export function monthName(value: string): string {
  return monthFormat.format(parseDay(value));
}
