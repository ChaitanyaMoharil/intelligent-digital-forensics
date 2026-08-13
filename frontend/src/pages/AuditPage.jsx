// AuditPage.jsx
import React, { useEffect, useState } from "react";
import api from "../hooks/useApi";

function AuditPage() {
  const [audit, setAudit] = useState([]);
  useEffect(() => { api.get("/audit/").then(r => setAudit(r.data)); }, []);
  return (
    <>
      <div className="page-header"><h1 className="page-title">Audit trail</h1></div>
      <div className="card">
        {audit.map(e => (
          <div key={e.id} style={{padding: "10px 0", borderTop: "1px solid var(--border)"}}>
            <span className="mono" style={{color: "var(--accent)"}}>{e.action}</span>
            <div>{e.details ? JSON.stringify(e.details) : ""}</div>
            <div className="mono">{new Date(e.created_at).toLocaleString()}</div>
          </div>
        ))}
      </div>
    </>
  );
}
export default AuditPage;