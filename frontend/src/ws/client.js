const WS_BASE =
  import.meta?.env?.VITE_WS_URL ||
  `ws://${window.location.hostname}:8000`;

export function connectProgressSocket(
  caseId,
  onMessage
) {
  const url =
    `${WS_BASE}/ws/cases/${caseId}/progress`;

  const socket = new WebSocket(url);

  socket.onopen = () => {
    onMessage({
      type: "connected",
      case_id: caseId,
    });
  };

  socket.onmessage = (event) => {
    try {
      onMessage(JSON.parse(event.data));
    } catch {
      onMessage(event.data);
    }
  };

  socket.onerror = () => {
    onMessage({
      type: "error",
      message: "WebSocket connection failed",
    });
  };

  return socket;
}