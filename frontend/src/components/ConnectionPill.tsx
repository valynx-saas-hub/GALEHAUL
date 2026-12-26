type ConnectionPillProps = {
  health: "checking" | "ok" | "down" | "unconfigured";
};

const LABEL: Record<ConnectionPillProps["health"], string> = {
  checking: "Connecting",
  ok: "API ready",
  down: "API offline",
  unconfigured: "Routing not configured",
};

export default function ConnectionPill({ health }: ConnectionPillProps) {
  return (
    <span className={`connection-pill is-${health}`} role="status">
      <span className="connection-pill-dot" aria-hidden="true" />
      {LABEL[health]}
    </span>
  );
}