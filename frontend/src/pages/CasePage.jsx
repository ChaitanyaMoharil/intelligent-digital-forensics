import React, { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import api from "../hooks/useApi";
import Navbar from "../components/Navbar";
import styles from "./CasePage.module.css";

const STATUS_OPTIONS = ["open", "pending", "closed", "archived"];

function CasePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [caseData, setCaseData] = useState(null);
  const [evidenceList, setEvidenceList] = useState([]);
  const [auditList, setAuditList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState("");
  const [statusUpdating, setStatusUpdating] = useState(false);
  const [statusError, setStatusError] = useState("");

  const username = localStorage.getItem("username") || localStorage.getItem("full_name") || "Investigator";

  const loadCaseData = async () => {
    setLoading(true);
    setError("");
    try {
      const [caseRes, evidenceRes, auditRes] = await Promise.all([
        api.get(`/cases/${id}`),
        api.get(`/cases/${id}/evidence/`),
        api.get(`/audit/?case_id=${id}`)
      ]);
      setCaseData(caseRes.data);
      setEvidenceList(evidenceRes.data);
      setAuditList(auditRes.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load case details.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCaseData();
  }, [id]);

  const handleStatusChange = async (event) => {
    const nextStatus = event.target.value;
    setStatusError("");
    setStatusUpdating(true);
    try {
      const response = await api.patch(`/cases/${id}`, { status: nextStatus });
      setCaseData(response.data);
      const auditRes = await api.get(`/audit/?case_id=${id}`);
      setAuditList(auditRes.data);
    } catch (err) {
      setStatusError(err.response?.data?.detail || "Failed to update status.");
    } finally {
      setStatusUpdating(false);
    }
  };

  const handleUpload = async (event) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    setUploadError("");
    setUploading(true);
    setUploadProgress(0);
    try {
      const formData = new FormData();
      formData.append("file", file);

      await api.post(`/cases/${id}/evidence/`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (progressEvent) => {
          if (!progressEvent.total) return;
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          setUploadProgress(percent);
        }
      });

      await loadCaseData();
    } catch (err) {
      setUploadError(err.response?.data?.detail || "Failed to upload evidence.");
    } finally {
      setUploading(false);
      setTimeout(() => setUploadProgress(0), 300);
      event.target.value = "";
    }
  };

  const evidenceIconMap = useMemo(
    () => ({
      video: "🎥",
      audio: "🎙️",
      image: "🖼️",
      document: "📄"
    }),
    []
  );

  return (
    <div className={styles.page}>
      <Navbar username={username} />
      <button type="button" className={styles.backButton} onClick={() => navigate("/dashboard")}>
        Back to Dashboard
      </button>

      {loading ? <p className={styles.infoText}>Loading...</p> : null}
      {error ? <p className={styles.errorText}>{error}</p> : null}

      {!loading && !error && caseData && (
        <>
          <section className={styles.card}>
            <h2 className={styles.caseTitle}>{caseData.case_number}</h2>
            <p className={styles.row}>
              <span className={styles.label}>Title:</span> {caseData.title}
            </p>
            <p className={styles.row}>
              <span className={styles.label}>Description:</span> {caseData.description || "N/A"}
            </p>
            <p className={styles.row}>
              <span className={styles.label}>Suspect:</span> {caseData.suspect_name || "N/A"}
            </p>
            <div className={styles.statusRow}>
              <span className={styles.label}>Status:</span>
              <select
                className={styles.select}
                value={caseData.status}
                onChange={handleStatusChange}
                disabled={statusUpdating}
              >
                {STATUS_OPTIONS.map((statusOption) => (
                  <option key={statusOption} value={statusOption}>
                    {statusOption}
                  </option>
                ))}
              </select>
              {statusUpdating ? <span className={styles.infoText}>Loading...</span> : null}
            </div>
            {statusError ? <p className={styles.errorText}>{statusError}</p> : null}
          </section>

          <section className={styles.card}>
            <h3 className={styles.sectionTitle}>Evidence</h3>
            <label className={styles.uploadLabel} htmlFor="evidenceUpload">
              Upload Evidence
            </label>
            <input
              id="evidenceUpload"
              type="file"
              className={styles.fileInput}
              accept="video/*,audio/*,image/*,application/pdf,text/plain,text/csv"
              onChange={handleUpload}
              disabled={uploading}
            />

            {uploading ? <p className={styles.infoText}>Uploading... {uploadProgress}%</p> : null}
            {uploadError ? <p className={styles.errorText}>{uploadError}</p> : null}

            <div className={styles.list}>
              {evidenceList.length === 0 ? (
                <p className={styles.infoText}>No evidence uploaded yet.</p>
              ) : (
                evidenceList.map((item) => (
                  <div className={styles.listItem} key={item.id}>
                    <div className={styles.itemTop}>
                      <span className={styles.icon}>{evidenceIconMap[item.file_type] || "📄"}</span>
                      <strong>{item.original_filename}</strong>
                    </div>
                    <p className={styles.itemText}>Hash: {item.sha256_hash.slice(0, 16)}</p>
                    <p className={styles.itemText}>Size: {item.file_size_bytes} bytes</p>
                    <p className={styles.itemText}>
                      Ingested: {new Date(item.ingested_at).toLocaleString()}
                    </p>
                  </div>
                ))
              )}
            </div>
          </section>

          <section className={styles.card}>
            <h3 className={styles.sectionTitle}>Audit Log</h3>
            <div className={styles.list}>
              {auditList.length === 0 ? (
                <p className={styles.infoText}>No audit records found.</p>
              ) : (
                auditList.map((entry) => (
                  <div className={styles.listItem} key={entry.id}>
                    <p className={styles.itemText}>
                      <span className={styles.label}>Action:</span> {entry.action}
                    </p>
                    <p className={styles.itemText}>
                      <span className={styles.label}>Details:</span>{" "}
                      {entry.details ? JSON.stringify(entry.details) : "N/A"}
                    </p>
                    <p className={styles.itemText}>
                      <span className={styles.label}>IP:</span> {entry.ip_address || "N/A"}
                    </p>
                    <p className={styles.itemText}>
                      <span className={styles.label}>Time:</span>{" "}
                      {new Date(entry.created_at).toLocaleString()}
                    </p>
                  </div>
                ))
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
}

export default CasePage;
