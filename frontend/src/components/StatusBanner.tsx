type StatusBannerProps = {
  health: "checking" | "ok" | "down" | "unconfigured";
  healthMessage: string | null;
  loadingMessage: string | null;
  error: string | null;
  onRetry?: () => void;
  onRetryHealth?: () => void;
};

export default function StatusBanner({
  health,
  healthMessage,
  loadingMessage,
  error,
  onRetry,
  onRetryHealth,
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
        {healthMessage ??
          "Analysis service is unreachable. Confirm the API is running and retry."}
        {onRetryHealth ? (
          <button type="button" className="text-button" onClick={onRetryHealth}>
            Retry connection
          </button>
        ) : null}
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
        {healthMessage ?? "Checking analysis service."}
      </p>
    );
  }

  return null;
}
