export function formatMiles(value: number): string {
  return `${value.toFixed(value >= 100 ? 0 : 1)} mi`;
}

export function formatDuration(minutes: number): string {
  const total = Math.round(minutes);
  const hours = Math.floor(total / 60);
  const rest = total % 60;
  if (hours === 0) {
    return `${rest} min`;
  }
  if (rest === 0) {
    return `${hours} h`;
  }
  return `${hours} h ${rest} min`;
}

export function formatLocalEta(value: string): string {
  const match = value.match(
    /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/,
  );
  if (!match) {
    return value.replace("T", " ");
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const hour = Number(match[4]);
  const minute = Number(match[5]);
  const wallClock = new Date(Date.UTC(year, month - 1, day, hour, minute));
  return wallClock.toLocaleString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone: "UTC",
  });
}

export function formatNumber(value: number | null, digits: number, unit: string): string {
  if (value === null || Number.isNaN(value)) {
    return "Unknown";
  }
  return `${value.toFixed(digits)} ${unit}`;
}

export function defaultDepartureLocal(): string {
  const next = new Date();
  next.setDate(next.getDate() + 1);
  next.setHours(6, 0, 0, 0);
  const year = next.getFullYear();
  const month = String(next.getMonth() + 1).padStart(2, "0");
  const day = String(next.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}T06:00`;
}

export function readableReason(
  reason: string,
  routes: Array<{ route_id: string; label: string }>,
): string {
  return routes.reduce(
    (text, route) => text.replaceAll(route.route_id, route.label),
    reason,
  );
}
