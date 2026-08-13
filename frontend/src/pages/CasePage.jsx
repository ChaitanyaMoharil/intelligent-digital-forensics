import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import api from "../hooks/useApi";
import FrameThumbnail from "../components/FrameThumbnail";
import VideoSearch from "../components/VideoSearch";
import TextSearch from "../components/TextSearch";
import DocRagSearch from "../components/DocRagSearch";
import ReportPanel from "../components/ReportPanel";
import QueryInterface from "../components/QueryInterface";
import ImageRoleToggle from "../components/ImageRoleToggle";
import styles from "./CasePage.module.css";

const STATUS_OPTIONS = ["open", "pending", "closed", "archived"];
const ACTIVE_PROCESSING = new Set(["pending", "processing", "indexing"]);
const TABS = ["overview", "evidence", "search", "assistant", "report", "audit"];

function statusBadgeClass(status) {
  switch (status) {
    case "indexed":
      return styles.badgeIndexed;
    case "done":
      return styles.badgeDone;
    case "index_failed":
      return styles.badgeFailed;
    case "failed":
      return styles.badgeFailed;
    case "processing":
    case "indexing":
      return styles.badgeBusy;
    default:
      return styles.badgePending;
  }
}

function CasePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [caseData, setCaseData] = useState(null);
  const [evidenceList, setEvidenceList] = useState([]);
  const [auditList, setAuditList] = useState([]);
  const [framesByEvidence, setFramesByEvidence] = useState({});
  const [expandedEvidence, setExpandedEvidence] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState("");
  const [statusUpdating, setStatusUpdating] = useState(false);
  const [statusError, setStatusError] = useState("");
  const [actionMessage, setActionMessage] = useState("");
  const [lastTextHits, setLastTextHits] = useState([]);
  const [lastQueryFindings, setLastQueryFindings] = useState([]);
  const [activeTab, setActiveTab] = useState("overview");

  const username =
    localStorage.getItem("username") || localStorage.getItem("full_name") || "Investigator";

  const loadCaseData = useCallback(async () => {
    try {
      const [caseRes, evidenceRes, auditRes] = await Promise.all([
        api.get(`/cases/${id}`),
        api.get(`/cases/${id}/evidence/`),
        api.get(`/audit/?case_id=${id}`)
      ]);
      setCaseData(caseRes.data);
      setEvidenceList(evidenceRes.data);
      setAuditList(auditRes.data);
      setError("");
      return evidenceRes.data;
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load case details.");
      return [];
    } finally {
      setLoading(false);
    }
  }, [id]);

  const loadFrames = useCallback(
    async (evidenceId) => {
      try {
        const res = await api.get(`/cases/${id}/evidence/${evidenceId}/frames`);
        setFramesByEvidence((prev) => ({ ...prev, [evidenceId]: res.data }));
      } catch {
        setFramesByEvidence((prev) => ({ ...prev, [evidenceId]: [] }));
      }
    },
    [id]
  );

  useEffect(() => {
    setLoading(true);
    loadCaseData();
  }, [loadCaseData]);

  useEffect(() => {
    const needsPoll = evidenceList.some((item) => ACTIVE_PROCESSING.has(item.processing_status));
    if (!needsPoll) {
      return undefined;
    }
    const timer = setInterval(async () => {
      const fresh = await loadCaseData();
      fresh
        .filter((item) => item.file_type === "video" && ["done", "indexed"].includes(item.processing_status))
        .forEach((item) => {
          if (expandedEvidence[item.id]) {
            loadFrames(item.id);
          }
        });
    }, 3000);
    return () => clearInterval(timer);
  }, [evidenceList, expandedEvidence, loadCaseData, loadFrames]);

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
    setActionMessage("");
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

      setActionMessage(
        file.type.startsWith("video/")
          ? "Video uploaded. Watch status: pending → processing → done → indexing → indexed."
          : file.type.startsWith("audio/")
            ? "Audio uploaded. Wait for transcription, then Index text if needed."
            : file.type === "application/pdf" ||
                file.type === "text/plain" ||
                file.type === "text/csv"
              ? "Document uploaded. Text is extracted immediately for Person D Page Index."
              : "Evidence uploaded."
      );
      await loadCaseData();
    } catch (err) {
      setUploadError(err.response?.data?.detail || "Failed to upload evidence.");
    } finally {
      setUploading(false);
      setTimeout(() => setUploadProgress(0), 300);
      event.target.value = "";
    }
  };

  const toggleFrames = async (evidenceId) => {
    const next = !expandedEvidence[evidenceId];
    setExpandedEvidence((prev) => ({ ...prev, [evidenceId]: next }));
    if (next && !framesByEvidence[evidenceId]) {
      await loadFrames(evidenceId);
    } else if (next) {
      await loadFrames(evidenceId);
    }
  };

  const handleReindex = async (evidenceId) => {
    setActionMessage("");
    try {
      await api.post(`/cases/${id}/evidence/${evidenceId}/index`);
      setActionMessage("Re-indexing queued. Status should move to indexing → indexed.");
      await loadCaseData();
    } catch (err) {
      setUploadError(err.response?.data?.detail || "Failed to queue indexing.");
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

  const hasIndexedVideo = useMemo(
    () =>
      evidenceList.some(
        (item) => item.file_type === "video" && item.processing_status === "indexed"
      ),
    [evidenceList]
  );

  const hasIndexedText = useMemo(
    () =>
      evidenceList.some(
        (item) => item.file_type === "audio" && item.processing_status === "indexed"
      ),
    [evidenceList]
  );

  const hasDocuments = useMemo(
    () => evidenceList.some((item) => item.has_extracted_text),
    [evidenceList]
  );

  const imageEvidence = useMemo(
    () => evidenceList.filter((item) => item.file_type === "image"),
    [evidenceList]
  );
  const suspectCount = imageEvidence.filter((item) => item.evidence_role === "suspect").length;
  const sceneCount = imageEvidence.filter((item) => item.evidence_role === "scene").length;

  const handleIndexText = async (evidenceId) => {
    setActionMessage("");
    try {
      await api.post(`/cases/${id}/evidence/${evidenceId}/index-text`);
      setActionMessage("Text indexing queued. Status should move to indexing → indexed.");
      await loadCaseData();
    } catch (err) {
      setUploadError(err.response?.data?.detail || "Failed to queue text indexing.");
    }
  };

  return (
    <div className={styles.page}>
      <button type="button" className={styles.backButton} onClick={() => navigate("/dashboard")}>
        ← Back to Dashboard
      </button>

      {loading ? <p className={styles.infoText}>Loading...</p> : null}
      {error ? <p className={styles.errorText}>{error}</p> : null}

      {!loading && !error && caseData && (
        <>
          <div className="page-header">
            <div>
              <h1 className="page-title">
                {caseData.case_number} · {caseData.title}
              </h1>
              <p className="page-subtitle">
                Lead {username} · opened {new Date(caseData.created_at).toLocaleDateString()}
              </p>
            </div>
            <span className={`badge badge-${caseData.status}`}>{caseData.status}</span>
          </div>

          <div style={{ display: "flex", gap: 4, borderBottom: "1px solid var(--border)", marginBottom: 20 }}>
            {TABS.map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setActiveTab(t)}
                style={{
                  background: activeTab === t ? "var(--accent-soft)" : "transparent",
                  color: activeTab === t ? "var(--accent)" : "var(--text-dim)",
                  border: "none",
                  borderRadius: "6px 6px 0 0",
                  padding: "10px 16px",
                  textTransform: "capitalize",
                  cursor: "pointer",
                  fontSize: 13
                }}
              >
                {t}
              </button>
            ))}
          </div>

          {activeTab === "overview" && (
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
          )}

          {activeTab === "evidence" && (
            <section className={styles.card}>
              <h3 className={styles.sectionTitle}>Evidence</h3>
              <p className={styles.hint}>
                Upload video, audio, documents, or images. For face match, mark each mugshot
                as <strong>Suspect</strong> and CCTV stills as <strong>Scene</strong>. Video
                frames are searched automatically. You can mark several suspects.
              </p>
              {imageEvidence.length ? (
                <p className={styles.suspectSummaryLine}>
                  Suspect list: <strong>{suspectCount}</strong>
                  {" · "}
                  Scene stills: <strong>{sceneCount}</strong>
                  {suspectCount > 6 ? " · only the first 6 suspects are compared" : ""}
                </p>
              ) : null}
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
              {actionMessage ? <p className={styles.successText}>{actionMessage}</p> : null}

              <div className={styles.list}>
                {evidenceList.length === 0 ? (
                  <p className={styles.infoText}>No evidence uploaded yet.</p>
                ) : (
                  evidenceList.map((item) => (
                    <div className={styles.listItem} key={item.id}>
                      <div className={styles.itemTop}>
                        <span className={styles.icon}>{evidenceIconMap[item.file_type] || "📄"}</span>
                        <strong>{item.original_filename}</strong>
                        <span className={`${styles.badge} ${statusBadgeClass(item.processing_status)}`}>
                          {item.processing_status || "pending"}
                        </span>
                      </div>
                      <p className={styles.itemText}>Type: {item.file_type}</p>
                      {item.file_type === "image" ? (
                        <ImageRoleToggle
                          caseId={id}
                          evidence={item}
                          onUpdated={loadCaseData}
                        />
                      ) : null}
                      {item.has_extracted_text ? (
                        <p className={styles.successText}>Document text ready (Page Index)</p>
                      ) : null}
                      <p className={styles.itemText}>Hash: {item.sha256_hash.slice(0, 16)}…</p>
                      <p className={styles.itemText}>Size: {item.file_size_bytes} bytes</p>
                      <p className={styles.itemText}>
                        Ingested: {new Date(item.ingested_at).toLocaleString()}
                      </p>
                      {item.file_type === "video" ? (
                        <>
                          <p className={styles.itemText}>
                            Frames: {item.frame_count} · Indexed in Qdrant: {item.indexed_frame_count}
                          </p>
                          <div className={styles.actionRow}>
                            <button
                              type="button"
                              className={styles.secondaryBtn}
                              onClick={() => toggleFrames(item.id)}
                              disabled={item.frame_count === 0 && ACTIVE_PROCESSING.has(item.processing_status)}
                            >
                              {expandedEvidence[item.id] ? "Hide frames" : "Show frames"}
                            </button>
                            <button
                              type="button"
                              className={styles.secondaryBtn}
                              onClick={() => handleReindex(item.id)}
                              disabled={item.frame_count === 0 || ACTIVE_PROCESSING.has(item.processing_status)}
                            >
                              Re-index CLIP
                            </button>
                          </div>
                          {expandedEvidence[item.id] ? (
                            <div className={styles.frameGrid}>
                              {(framesByEvidence[item.id] || []).length === 0 ? (
                                <p className={styles.infoText}>
                                  {item.frame_count === 0
                                    ? "No frames yet — wait for processing to finish."
                                    : "Loading frames…"}
                                </p>
                              ) : (
                                framesByEvidence[item.id].map((frame) => (
                                  <figure className={styles.frameCard} key={frame.id}>
                                    <FrameThumbnail
                                      caseId={id}
                                      evidenceId={item.id}
                                      frameId={frame.id}
                                      frameNumber={frame.frame_number}
                                    />
                                    <figcaption className={styles.frameCaption}>
                                      #{frame.frame_number} · {(frame.timestamp_ms / 1000).toFixed(1)}s
                                      <span
                                        className={`${styles.dot} ${
                                          frame.indexed ? styles.dotOn : styles.dotOff
                                        }`}
                                        title={frame.indexed ? "In Qdrant" : "Not indexed"}
                                      />
                                    </figcaption>
                                  </figure>
                                ))
                              )}
                            </div>
                          ) : null}
                        </>
                      ) : null}
                      {item.file_type === "audio" ? (
                        <div className={styles.actionRow}>
                          <button
                            type="button"
                            className={styles.secondaryBtn}
                            onClick={() => handleIndexText(item.id)}
                            disabled={ACTIVE_PROCESSING.has(item.processing_status)}
                          >
                            Index text
                          </button>
                        </div>
                      ) : null}
                    </div>
                  ))
                )}
              </div>
            </section>
          )}

          {activeTab === "search" && (
            <>
              <section className={styles.card}>
                <VideoSearch
                  caseId={id}
                  hasIndexedVideo={hasIndexedVideo}
                  evidenceList={evidenceList}
                />
              </section>
              <section className={styles.card}>
                <TextSearch
                  caseId={id}
                  hasIndexedText={hasIndexedText}
                  hasDocuments={hasDocuments}
                  onResults={setLastTextHits}
                />
              </section>
              <section className={styles.card}>
                <DocRagSearch caseId={id} hasDocuments={hasDocuments} />
              </section>
            </>
          )}

          {activeTab === "assistant" && (
            <section className={styles.card}>
              <QueryInterface
                caseId={id}
                evidenceList={evidenceList}
                onResult={(data) =>
                  setLastQueryFindings(data?.result?.findings || [])
                }
              />
            </section>
          )}

          {activeTab === "report" && (
            <section className={styles.card}>
              <ReportPanel
                caseId={id}
                caseTitle={caseData.title}
                lastTextHits={lastTextHits}
                lastQueryFindings={lastQueryFindings}
              />
            </section>
          )}

          {activeTab === "audit" && (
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
          )}
        </>
      )}
    </div>
  );
}

export default CasePage;