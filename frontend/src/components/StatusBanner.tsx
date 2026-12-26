type StatusBannerProps = {
  health: "checking" | "ok" | "down" | "unconfigured";
  loadingMessage: string | null;
  error: string | null;
  onRetry?: () => void;
};

export default function StatusBanner({
  health,
  loadingMessage,
  error,
  onRetry,
}: StatusBannerProps) {
  if (error) {
    return (
      <p className="status-banner is-error" role="alert">
        {error}
        {onRetry ? (
          <button type="button" className="text-button" onClick={onRetry}>
            Retry
          </button>
        ) : null}
      </p>
    );
  }

  if (loadingMessage) {
    return (
      <p className="status-banner is-loading" role="status">
        {loadingMessage}
      </p>
    );
  }

  if (health === "down") {
    return (
      <p className="status-banner is-error" role="status">
        Analysis service is waking or unreachable. Hosted demos can take up to a
        minute after idle. Retry shortly.
      </p>
    );
  }

  if (health === "unconfigured") {
    return (
      <p className="status-banner is-error" role="status">
        Routing is not configured on the server. Analyze will fail closed until
        MAPBOX_TOKEN is set.
      </p>
    );
  }

  if (health === "checking") {
    return (
      <p className="status-banner" role="status">
        Checking analysis service.
      </p>
    );
  }

  return null;
}
