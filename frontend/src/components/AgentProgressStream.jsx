/** Live agent progress via WebSocket. [Person A] — TODO */
import { useEffect, useState } from "react";
import { connectProgressSocket } from "../ws/client";

export default function AgentProgressStream({ caseId }) {
  const [events, setEvents] = useState([]);

  useEffect(() => {
    if (!caseId) return undefined;
    const socket = connectProgressSocket(caseId, (msg) => {
      setEvents((prev) => [...prev, msg]);
    });
    return () => socket?.close();
  }, [caseId]);

  return (
    <section>
      <h3>Agent progress</h3>
      <ul>
        {events.map((e, i) => (
          <li key={i}>{typeof e === "string" ? e : JSON.stringify(e)}</li>
        ))}
      </ul>
    </section>
  );
}
