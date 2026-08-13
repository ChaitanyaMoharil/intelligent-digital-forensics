import { useEffect, useState } from "react";
import {
  connectProgressSocket,
  isPipelineEvent,
  labelProgressEvent,
} from "../ws/client";
import styles from "../pages/CasePage.module.css";

export default function AgentProgressStream({ caseId, clearSignal }) {
  const [events, setEvents] = useState([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    setEvents([]);
  }, [clearSignal]);

  useEffect(() => {
    if (!caseId) return undefined;
    const socket = connectProgressSocket(caseId, (msg) => {
      if (msg?.type === "connected") {
        setConnected(true);
        return;
      }
      if (msg?.type === "error") {
        setConnected(false);
        return;
      }
      if (isPipelineEvent(msg)) {
        setEvents((prev) => [...prev, { ...msg, at: Date.now() }]);
      }
    });
    return () => {
      setConnected(false);
      socket.gracefulClose?.() || socket.close();
    };
  }, [caseId]);

  return (
    <section className={styles.searchSection} style={{ marginTop: 12 }}>
      <p className={styles.infoText}>
        Live progress:{" "}
        <strong>{connected ? "connected" : "connecting…"}</strong>
      </p>
      {events.length === 0 ? (
        <p className={styles.hint}>Submit a query to see Chat → TTA → agents steps.</p>
      ) : (
        <ol className={styles.progressList}>
          {events.map((event, index) => (
            <li key={`${event.at}-${index}`} className={styles.itemText}>
              {labelProgressEvent(event)}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
