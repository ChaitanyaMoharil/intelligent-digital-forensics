import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../hooks/useApi";
import CreateCaseModal from "../components/CreateCaseModal";

function DashboardPage() {
  const navigate = useNavigate();
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showModal, setShowModal] = useState(false);

  const username = localStorage.getItem("username") || localStorage.getItem("full_name") || "Investigator";

  const fetchCases = async () => {
    setLoading(true);
    setError("");
    try {
      const response = await api.get("/cases/");
      setCases(response.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to fetch cases.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCases();
  }, []);

  // keep all existing state/effects/handlers, replace the return() body:
const stats = [
  { label: "ACTIVE CASES", value: cases.filter(c => c.status === "open").length },
  { label: "EVIDENCE ITEMS", value: cases.reduce((s,c) => s + (c.evidence_count||0), 0) },
];

return (
  <>
    <div className="page-header">
      <div>
        <h1 className="page-title">Caseload</h1>
        <p className="page-subtitle">{username}'s active investigations</p>
      </div>
      <button className="btn-primary" onClick={() => setShowModal(true)}>+ New case</button>
    </div>

    <div style={{display: "grid", gridTemplateColumns: "repeat(4,1fr)", gap: 16, marginBottom: 24}}>
      {stats.map(s => (
        <div className="card" key={s.label}>
          <div className="mono">{s.label}</div>
          <div style={{fontSize: 28, fontWeight: 700, marginTop: 6}}>{s.value}</div>
        </div>
      ))}
    </div>

    {loading && <p>Loading…</p>}
    {error && <p style={{color: "var(--red)"}}>{error}</p>}

    <div className="card">
      <h3 style={{marginTop: 0}}>Active investigations</h3>
      {cases.map((c) => (
        <div key={c.id} onClick={() => navigate(`/cases/${c.id}`)}
             style={{padding: "14px 0", borderTop: "1px solid var(--border)", cursor: "pointer"}}>
          <span className="mono" style={{color: "var(--accent)"}}>{c.case_number}</span>{" "}
          <span className={`badge badge-${c.status}`}>{c.status}</span>
          <h4 style={{margin: "6px 0 4px"}}>{c.title}</h4>
          <p style={{color: "var(--text-dim)", fontSize: 13, margin: 0}}>{c.description}</p>
        </div>
      ))}
    </div>

    <CreateCaseModal
      open={showModal}
      onClose={() => setShowModal(false)}
      onCreated={fetchCases}
    />
  </>
);
}

export default DashboardPage;
