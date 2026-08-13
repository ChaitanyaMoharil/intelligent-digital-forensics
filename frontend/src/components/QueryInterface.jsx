import React, { useState } from "react";
import api from "../hooks/useApi";
import AgentProgressStream from "./AgentProgressStream";
import SuspectMatchBoard from "./SuspectMatchBoard";
import styles from "../pages/CasePage.module.css";

function formatDetail(detail) {
  if (!detail) return "Query failed.";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  return JSON.stringify(detail);
}

export default function QueryInterface({ caseId, evidenceList = [], onResult }) {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [payload, setPayload] = useState(null);
  const [reportBusy, setReportBusy] = useState(false);
  const [reportInfo, setReportInfo] = useState("");
  const [progressReset, setProgressReset] = useState(0);

  const handleSubmit = async (event) => {
    event.preventDefault();
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setError("Enter at least 2 characters.");
      return;
    }

    setLoading(true);
    setError("");
    setPayload(null);
    setReportInfo("");
    setProgressReset((value) => value + 1);

    try {
      const response = await api.post(
        `/cases/${caseId}/query/`,
        { query: trimmed },
        { timeout: 180000 }
      );
      setPayload(response.data);
      if (onResult) {
        onResult(response.data);
      }
    } catch (err) {
      const status = err.response?.status;
      if (status === 401) {
        setError("Session expired or missing token. Log in again, then retry.");
      } else if (err.code === "ECONNABORTED") {
        setError("Query timed out. Ollama/tunnel may be down — try a shorter question.");
      } else {
        setError(formatDetail(err.response?.data?.detail) || err.message || "Query failed.");
      }
    } finally {
      setLoading(false);
    }
  };

  const result = payload?.result || {};
  const subtasks = result.subtasks || [];
  const findings = result.findings || [];
  const csafe = result.csafe || {};
  const passedFindings = findings.filter((finding) => finding.csafe_passed);
  const biometricTasks = subtasks.filter((task) => task.target_agent === "biometric");
  const otherTasks = subtasks.filter((task) => task.target_agent !== "biometric");
  const suspectNames = biometricTasks.map((task) => {
    const hint = (task.context_hints || []).find((h) => String(h).startsWith("suspect="));
    if (hint) return hint.slice("suspect=".length);
    const match = evidenceList.find((item) => item.id === task.reference_image_id);
    return match?.original_filename || "Suspect photo";
  });

  const downloadReport = async () => {
    if (!findings.length) {
      setError("No findings to put in a report.");
      return;
    }
    setReportBusy(true);
    setReportInfo("");
    try {
      const response = await api.post(
        `/cases/${caseId}/generate-report`,
        {
          case_title: result.case_title || "Untitled case",
          findings,
        },
        { responseType: "blob" }
      );
      const blob = new Blob([response.data], { type: "application/pdf" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${caseId}_report.pdf`;
      link.click();
      URL.revokeObjectURL(url);
      setReportInfo(
        `PDF downloaded. C-SAFE kept ${csafe.passed_count ?? passedFindings.length} of ${
          csafe.submitted ?? findings.length
        } findings.`
      );
    } catch (err) {
      setError(formatDetail(err.response?.data?.detail) || "Report download failed.");
    } finally {
      setReportBusy(false);
    }
  };

  return (
    <section className={styles.searchSection}>
      <h3 className={styles.sectionTitle}>Assistant (Chat → TTA → agents)</h3>
      <p className={styles.hint}>
        Chat → TTA → agents. For face match: on Evidence, mark mugshots as
        <strong> Suspect</strong> and CCTV stills as <strong>Scene</strong>, then ask
        <code> who is the suspect</code>. Multiple suspects are compared separately.
      </p>

      <form className={styles.queryForm} onSubmit={handleSubmit}>
        <textarea
          className={styles.queryTextarea}
          rows={4}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="e.g. bank transfer, or what was said about Thane"
          disabled={loading}
        />
        <button type="submit" className={styles.primaryBtn} disabled={loading || !query.trim()}>
          {loading ? "Processing…" : "Submit query"}
        </button>
      </form>

      <AgentProgressStream caseId={caseId} clearSignal={progressReset} />

      {error ? <p className={styles.errorText}>{error}</p> : null}

      {payload ? (
        <div className={styles.searchResults}>
          <p className={styles.infoText}>
            Status: <strong>{payload.status}</strong>
            {payload.query_id ? ` · ${payload.query_id}` : ""}
          </p>
          {payload.message ? <p className={styles.infoText}>{payload.message}</p> : null}

          {result.assistant_response ? (
            <pre className={styles.narrativeBox}>{result.assistant_response}</pre>
          ) : null}

          <p className={styles.infoText} style={{ marginTop: 14 }}>
            Subtasks: {subtasks.length} · Findings: {findings.length}
            {csafe.threshold != null
              ? ` · C-SAFE ≥${csafe.threshold}: ${csafe.passed_count ?? 0} passed`
              : ""}
          </p>

          {result.narrative ? (
            <>
              <p className={styles.infoText}>Report narrative (C-SAFE-passed only)</p>
              <pre className={styles.narrativeBox}>{result.narrative}</pre>
            </>
          ) : null}

          {findings.length ? (
            <div className={styles.actionRow}>
              <button
                type="button"
                className={styles.primaryBtn}
                disabled={reportBusy}
                onClick={downloadReport}
              >
                {reportBusy ? "Building PDF…" : "Download C-SAFE PDF"}
              </button>
            </div>
          ) : null}
          {reportInfo ? <p className={styles.successText}>{reportInfo}</p> : null}

          {subtasks.length ? (
            <div className={styles.searchGrid}>
              {biometricTasks.length ? (
                <article className={styles.searchHitText}>
                  <div className={styles.badgeRow}>
                    <span className={styles.llavaBadge}>biometric</span>
                    <span className={styles.clipOnlyBadge}>
                      {biometricTasks.length} suspect{biometricTasks.length === 1 ? "" : "s"}
                    </span>
                  </div>
                  <p className={styles.searchClaim}>
                    Face match against the same scene stills / video frames.
                  </p>
                  <div className={styles.suspectChipRow}>
                    {suspectNames.map((name, index) => (
                      <span className={styles.suspectChip} key={`${name}-${index}`}>
                        {name}
                      </span>
                    ))}
                  </div>
                </article>
              ) : null}
              {otherTasks.map((task) => (
                <article className={styles.searchHitText} key={task.id}>
                  <div className={styles.badgeRow}>
                    <span className={styles.llavaBadge}>{task.target_agent}</span>
                    {task.priority != null ? (
                      <span className={styles.clipOnlyBadge}>priority {task.priority}</span>
                    ) : null}
                  </div>
                  <p className={styles.searchClaim}>{task.what || task.query}</p>
                </article>
              ))}
            </div>
          ) : (
            <p className={styles.warnText}>No subtasks. TTA may be in mock mode or Redis/Ollama failed.</p>
          )}

          {findings.length ? (
            <SuspectMatchBoard findings={findings} evidenceList={evidenceList} />
          ) : (
            <p className={styles.warnText}>
              {biometricTasks.length
                ? "Biometric ran but returned no face findings. Check that each suspect photo and each scene still show a clear face."
                : "No findings yet. Check that video is indexed or docs/audio are ready."}
            </p>
          )}
        </div>
      ) : null}
    </section>
  );
}
