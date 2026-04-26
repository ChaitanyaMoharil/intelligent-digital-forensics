import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../hooks/useApi";
import Navbar from "../components/Navbar";
import styles from "./DashboardPage.module.css";

function DashboardPage() {
  const navigate = useNavigate();
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");
  const [formData, setFormData] = useState({
    title: "",
    description: "",
    suspect_name: ""
  });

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

  const handleCreateCase = async (event) => {
    event.preventDefault();
    setCreateError("");
    setCreating(true);
    try {
      await api.post("/cases/", {
        title: formData.title,
        description: formData.description || null,
        suspect_name: formData.suspect_name || null
      });
      setShowModal(false);
      setFormData({ title: "", description: "", suspect_name: "" });
      fetchCases();
    } catch (err) {
      setCreateError(err.response?.data?.detail || "Failed to create case.");
    } finally {
      setCreating(false);
    }
  };

  const getStatusClass = (status) => {
    if (status === "open") return styles.statusOpen;
    if (status === "closed") return styles.statusClosed;
    if (status === "pending") return styles.statusPending;
    return styles.statusArchived;
  };

  return (
    <div className={styles.page}>
      <Navbar username={username} />

      <div className={styles.headerRow}>
        <h2 className={styles.heading}>Cases Dashboard</h2>
        <button type="button" className={styles.newCaseButton} onClick={() => setShowModal(true)}>
          New Case
        </button>
      </div>

      {loading ? <p className={styles.infoText}>Loading...</p> : null}
      {error ? <p className={styles.errorText}>{error}</p> : null}

      {!loading && !error && (
        <div className={styles.caseGrid}>
          {cases.length === 0 ? (
            <p className={styles.infoText}>No cases found.</p>
          ) : (
            cases.map((item) => (
              <button
                type="button"
                key={item.id}
                className={styles.caseCard}
                onClick={() => navigate(`/cases/${item.id}`)}
              >
                <div className={styles.caseTop}>
                  <span className={styles.caseNumber}>{item.case_number}</span>
                  <span className={`${styles.badge} ${getStatusClass(item.status)}`}>{item.status}</span>
                </div>
                <h3 className={styles.caseTitle}>{item.title}</h3>
                <p className={styles.caseText}>Suspect: {item.suspect_name || "N/A"}</p>
                <p className={styles.caseDate}>
                  Created: {new Date(item.created_at).toLocaleString()}
                </p>
              </button>
            ))
          )}
        </div>
      )}

      {showModal ? (
        <div className={styles.modalBackdrop}>
          <div className={styles.modal}>
            <h3 className={styles.modalTitle}>Create New Case</h3>
            <form onSubmit={handleCreateCase} className={styles.modalForm}>
              <label className={styles.label} htmlFor="title">
                Title *
              </label>
              <input
                id="title"
                className={styles.input}
                value={formData.title}
                onChange={(event) => setFormData({ ...formData, title: event.target.value })}
                required
              />

              <label className={styles.label} htmlFor="description">
                Description
              </label>
              <textarea
                id="description"
                className={styles.textarea}
                value={formData.description}
                onChange={(event) => setFormData({ ...formData, description: event.target.value })}
              />

              <label className={styles.label} htmlFor="suspect_name">
                Suspect Name
              </label>
              <input
                id="suspect_name"
                className={styles.input}
                value={formData.suspect_name}
                onChange={(event) => setFormData({ ...formData, suspect_name: event.target.value })}
              />

              {createError ? <p className={styles.errorText}>{createError}</p> : null}

              <div className={styles.modalActions}>
                <button
                  type="button"
                  className={styles.secondaryButton}
                  onClick={() => setShowModal(false)}
                >
                  Cancel
                </button>
                <button type="submit" className={styles.primaryButton} disabled={creating}>
                  {creating ? "Loading..." : "Create Case"}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </div>
  );
}

export default DashboardPage;
