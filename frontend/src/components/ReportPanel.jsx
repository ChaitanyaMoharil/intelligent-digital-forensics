import React, { useState } from "react";
import api from "../hooks/useApi";
import styles from "../pages/CasePage.module.css";

function newId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `f-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function hitsToFindings(caseId, hits) {
  return (hits || []).map((hit) => ({
    id: newId(),
    case_id: caseId,
    subtask_id: "ui-phase7-report",
    agent_name: "vector",
    claim: hit.claim || hit.text || "Untitled finding",
    confidence: Math.min(1, Math.max(Number(hit.confidence) || 0, 0.55)),
    source_evidence_ids: hit.evidence_id
      ? [String(hit.evidence_id)]
      : hit.source_evidence_ids || [],
    timestamp_ms: hit.start_ms || null,
    metadata: {
      ...(hit.metadata || {}),
      source: hit.source || "ui",
      boosted_for_csafe: (Number(hit.confidence) || 0) < 0.55,
    },
  }));
}

function demoFindings(caseId) {
  return [
    {
      id: newId(),
      case_id: caseId,
      subtask_id: "ui-demo",
      agent_name: "vector",
      claim: "Document evidence references a bank transfer of 50000 rupees on March 5th.",
      confidence: 0.88,
      source_evidence_ids: ["demo-evidence-doc"],
      timestamp_ms: null,
      metadata: { source: "demo", note: "Sample finding for Person D reporter test" },
    },
    {
      id: newId(),
      case_id: caseId,
      subtask_id: "ui-demo",
      agent_name: "video",
      claim: "Video frame near entrance matches the query context (demo).",
      confidence: 0.82,
      source_evidence_ids: ["demo-evidence-video"],
      timestamp_ms: 12000,
      metadata: { source: "demo" },
    },
    {
      id: newId(),
      case_id: caseId,
      subtask_id: "ui-demo",
      agent_name: "vector",
      claim: "Low-confidence noise claim that should fail C-SAFE.",
      confidence: 0.2,
      source_evidence_ids: [],
      timestamp_ms: null,
      metadata: { source: "demo", expect: "filtered" },
    },
  ];
}

function queryFindingsToPayload(findings) {
  return (findings || []).map((hit) => ({
    id: hit.id || newId(),
    case_id: hit.case_id,
    subtask_id: hit.subtask_id || "query",
    agent_name: hit.agent_name || "vector",
    claim: hit.claim || hit.text || "Untitled finding",
    confidence: Number(hit.confidence) || 0,
    source_evidence_ids: hit.source_evidence_ids || [],
    timestamp_ms: hit.timestamp_ms ?? hit.start_ms ?? null,
    metadata: hit.metadata || {},
  }));
}

/** Person D — C-SAFE + narrative PDF report */
export default function ReportPanel({
  caseId,
  caseTitle,
  lastTextHits,
  lastQueryFindings,
}) {
  const [loading, setLoading] = useState(false);
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const buildFindings = (useDemo) => {
    if (useDemo) {
      return demoFindings(caseId);
    }
    if (lastQueryFindings?.length) {
      return queryFindingsToPayload(lastQueryFindings);
    }
    if (lastTextHits?.length) {
      return hitsToFindings(caseId, lastTextHits);
    }
    return null;
  };

  const handlePreview = async (useDemo) => {
    setError("");
    setInfo("");
    setPreview(null);
    const findings = buildFindings(useDemo);
    if (!findings) {
      setError(
        "No findings yet. Run Assistant query or text search first, or use demo findings."
      );
      return;
    }
    setLoading(true);
    try {
      const response = await api.post(`/cases/${caseId}/report-preview`, {
        case_title: caseTitle || "Untitled case",
        findings,
      });
      setPreview(response.data);
      setInfo(
        useDemo
          ? "Preview used demo findings (includes one low-confidence that C-SAFE should drop)."
          : lastQueryFindings?.length
            ? "Preview used last Assistant findings (C-SAFE applied on the server)."
            : "Preview used last text-search hits (low scores boosted to ≥0.55 for C-SAFE)."
      );
    } catch (err) {
      setError(err.response?.data?.detail || "Report preview failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async (useDemo) => {
    setError("");
    setInfo("");
    const findings = buildFindings(useDemo);
    if (!findings) {
      setError(
        "No findings yet. Run Assistant query or text search first, or use demo findings."
      );
      return;
    }
    setLoading(true);
    try {
      const response = await api.post(
        `/cases/${caseId}/generate-report`,
        {
          case_title: caseTitle || "Untitled case",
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
      setInfo("PDF downloaded. Check your browser downloads folder.");
    } catch (err) {
      const detail = err.response?.data;
      if (detail instanceof Blob) {
        try {
          const text = await detail.text();
          const parsed = JSON.parse(text);
          setError(parsed.detail || "Generate report failed.");
        } catch {
          setError("Generate report failed.");
        }
      } else {
        setError(err.response?.data?.detail || "Generate report failed.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className={styles.searchSection}>
      <h3 className={styles.sectionTitle}>Forensic report (Person D — C-SAFE + PDF)</h3>
      <p className={styles.hint}>
        C-SAFE filter (≥0.70) → narrative → PDF. Prefers last <strong>Assistant</strong>{" "}
        query, then text search, or demo findings.
      </p>

      <div className={styles.actionRow}>
        <button
          type="button"
          className={styles.secondaryBtn}
          disabled={loading}
          onClick={() => handlePreview(false)}
        >
          Preview last findings
        </button>
        <button
          type="button"
          className={styles.primaryBtn}
          disabled={loading}
          onClick={() => handleDownload(false)}
        >
          {loading ? "Working…" : "Download PDF (last findings)"}
        </button>
      </div>
      <div className={styles.actionRow}>
        <button
          type="button"
          className={styles.secondaryBtn}
          disabled={loading}
          onClick={() => handlePreview(true)}
        >
          Preview demo findings
        </button>
        <button
          type="button"
          className={styles.secondaryBtn}
          disabled={loading}
          onClick={() => handleDownload(true)}
        >
          Download PDF (demo)
        </button>
      </div>

      {error ? <p className={styles.errorText}>{error}</p> : null}
      {info ? <p className={styles.successText}>{info}</p> : null}

      {preview ? (
        <div className={styles.searchResults}>
          <p className={styles.infoText}>
            Submitted: <strong>{preview.findings_submitted}</strong> · Passed C-SAFE (≥
            {preview.csafe_threshold}): <strong>{preview.findings_passed_csafe}</strong>
          </p>
          <pre className={styles.narrativeBox}>{preview.narrative}</pre>
        </div>
      ) : null}
    </section>
  );
}
