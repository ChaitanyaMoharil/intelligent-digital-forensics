import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../hooks/useApi";
import CreateCaseModal from "../components/CreateCaseModal";
import styles from "./CasesPage.module.css";

function CasesPage() {
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showModal, setShowModal] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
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
    fetchCases();
  }, []);

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Case register</h1>
          <p className="page-subtitle">All investigations assigned to this unit</p>
        </div>
        <button className="btn-primary" type="button" onClick={() => setShowModal(true)}>
          + New case
        </button>
      </div>

      {loading && <p className={styles.infoText}>Loading…</p>}
      {error && <p className={styles.errorText}>{error}</p>}

      {!loading && !error && (
        <div className={`card ${styles.tableCard}`}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Case</th>
                <th>Title</th>
                <th>Status</th>
                <th>Risk</th>
                <th>Evidence</th>
                <th>Findings</th>
                <th>Lead</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {cases.length === 0 ? (
                <tr>
                  <td colSpan={8} className={styles.infoText}>
                    No cases found.
                  </td>
                </tr>
              ) : (
                cases.map((c) => (
                  <tr
                    key={c.id}
                    className={styles.row}
                    onClick={() => navigate(`/cases/${c.id}`)}
                  >
                    <td className={styles.mono}>{c.case_number}</td>
                    <td>{c.title}</td>
                    <td>
                      <span className={`badge badge-${c.status}`}>{c.status}</span>
                    </td>
                    <td>
                      {c.risk_level ? (
                        <span className={`badge badge-${c.risk_level}`}>{c.risk_level}</span>
                      ) : (
                        <span className={styles.dim}>—</span>
                      )}
                    </td>
                    <td>{c.evidence_count ?? "—"}</td>
                    <td>{c.findings_count ?? "—"}</td>
                    <td>{c.suspect_name || "—"}</td>
                    <td className={styles.mono}>
                      {new Date(c.updated_at || c.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      <CreateCaseModal
        open={showModal}
        onClose={() => setShowModal(false)}
      />
    </>
  );
}

export default CasesPage;