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
      <div className="status-banner is-error" role="alert">
        {error}
        {onRetry ? (
          <button type="button" className="text-button" onClick={onRetry}>
            Retry
          </button>
        ) : null}
      </div>
    );
  }

  if (loadingMessage) {
    return (
      <div className="status-banner is-loading" role="status">
        <span className="status-spinner" aria-hidden="true" />
        {loadingMessage}
      </div>
    );
  }

  if (health === "down") {
    return (
      <div className="status-banner is-error" role="status">
        {healthMessage ??
          "Analysis service is unreachable. Confirm the API is running and retry."}
        {onRetryHealth ? (
          <button type="button" className="text-button" onClick={onRetryHealth}>
            Retry connection
          </button>
        ) : null}
      </div>
    );
  }

  if (health === "unconfigured") {
    return (
      <div className="status-banner is-error" role="status">
        Routing is not configured on the server. Analyze will fail closed until
        MAPBOX_TOKEN is set.
      </div>
    );
  }

  if (health === "checking") {
    return (
      <div className="status-banner is-checking" role="status">
        <span className="status-spinner" aria-hidden="true" />
        {healthMessage ?? "Checking analysis service."}
      </div>
    );
  }

  return null;
}
