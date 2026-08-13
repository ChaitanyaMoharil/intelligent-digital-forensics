const WS_BASE = `ws://${window.location.hostname}:8000`;

const PIPELINE_TYPES = new Set([
  "query_started",
  "chat_completed",
  "tta_completed",
  "routing_started",
  "routing_completed",
  "query_completed",
]);

export function connectProgressSocket(caseId, onMessage) {
  const token = localStorage.getItem("idf_token") || "";
  const params = token ? `?token=${encodeURIComponent(token)}` : "";
  const url = `${WS_BASE}/ws/cases/${caseId}/progress${params}`;
  const socket = new WebSocket(url);

  let opened = false;
  let closedByClient = false;

  socket.onopen = () => {
    opened = true;
    onMessage({ type: "connected", case_id: caseId });
  };

  socket.onmessage = (event) => {
    try {
      onMessage(JSON.parse(event.data));
    } catch {
      // ignore non-JSON keepalive / junk
    }
  };

  // Chrome fires onerror on Strict Mode teardown and on some successful
  // handshakes. Only report a real failure if we never got onopen.
  socket.onerror = () => {};

  socket.onclose = () => {
    if (!opened && !closedByClient) {
      onMessage({
        type: "error",
        message: "WebSocket connection failed",
      });
    }
  };

  socket.gracefulClose = () => {
    closedByClient = true;
    if (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING) {
      socket.close();
    }
  };

  return socket;
}

export function isPipelineEvent(event) {
  return PIPELINE_TYPES.has(event?.type);
}

export function labelProgressEvent(event) {
  const type = event?.type || "event";
  switch (type) {
    case "query_started":
      return "Query started";
    case "chat_completed":
      return "Chat manager finished";
    case "tta_completed":
      return `TTA decomposed ${event.subtask_count ?? "?"} subtask(s)`;
    case "routing_started":
      return "Routing to agents";
    case "routing_completed":
      return `Agents returned ${event.finding_count ?? 0} finding(s)`;
    case "query_completed":
      return "Query completed (C-SAFE + narrative ready)";
    default:
      return type.replaceAll("_", " ");
  }
}
