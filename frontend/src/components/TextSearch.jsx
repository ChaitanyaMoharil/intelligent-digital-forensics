import React, { useState } from "react";
import api from "../hooks/useApi";
import styles from "../pages/CasePage.module.css";

function sourceLabel(source) {
  if (source === "page_index") return "Document (Page Index)";
  if (source === "transcript_chunks") return "Transcript";
  return source || "Text";
}

export default function TextSearch({
  caseId,
  hasIndexedText,
  hasDocuments,
  onResults,
}) {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [results, setResults] = useState(null);
  const canSearch = hasIndexedText || hasDocuments;

  const handleSearch = async (event) => {
    event.preventDefault();
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setError("Enter at least 2 characters.");
      return;
    }

    setLoading(true);
    setError("");
    setResults(null);

    try {
      const response = await api.post(`/cases/${caseId}/search/text`, {
        query: trimmed,
        top_k: 8,
      });
      setResults(response.data);
      if (onResults) {
        onResults(response.data.results || []);
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Text search failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className={styles.searchSection}>
      <h3 className={styles.sectionTitle}>Text search (Phase 7 — unified)</h3>
      <p className={styles.hint}>
        Merges <strong>Person D Page Index</strong> (PDF/TXT/CSV) with{" "}
        <strong>Whisper transcripts</strong> (indexed audio). Results show a source badge.
      </p>

      {!canSearch ? (
        <p className={styles.infoText}>
          Upload a PDF/TXT/CSV (text extracted on upload) and/or audio (wait until{" "}
          <strong>indexed</strong>, or click <strong>Index text</strong>).
        </p>
      ) : (
        <p className={styles.infoText}>
          Ready: {hasDocuments ? "documents" : null}
          {hasDocuments && hasIndexedText ? " + " : null}
          {hasIndexedText ? "indexed audio" : null}
        </p>
      )}

      <form className={styles.searchForm} onSubmit={handleSearch}>
        <input
          type="text"
          className={styles.searchInput}
          placeholder="e.g. bank transfer, Thane, suspect name…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          disabled={loading || !canSearch}
        />
        <button
          type="submit"
          className={styles.primaryBtn}
          disabled={loading || !canSearch}
        >
          {loading ? "Searching…" : "Search text"}
        </button>
      </form>

      {error ? <p className={styles.errorText}>{error}</p> : null}

      {results ? (
        <div className={styles.searchResults}>
          <p className={styles.infoText}>
            Query: <strong>{results.query}</strong> — {results.total} hit
            {results.total === 1 ? "" : "s"}
          </p>
          {results.message ? <p className={styles.warnText}>{results.message}</p> : null}
          <div className={styles.searchGrid}>
            {(results.results || []).map((hit) => (
              <article className={styles.searchHitText} key={`${hit.chunk_id}-${hit.rank}`}>
                <div className={styles.badgeRow}>
                  <span className={styles.confidenceBadge}>
                    {(hit.confidence * 100).toFixed(0)}% match
                  </span>
                  <span
                    className={
                      hit.source === "page_index" ? styles.llavaBadge : styles.clipOnlyBadge
                    }
                  >
                    {sourceLabel(hit.source)}
                  </span>
                  {hit.speaker_label ? (
                    <span className={styles.clipOnlyBadge}>{hit.speaker_label}</span>
                  ) : null}
                  {hit.metadata?.title ? (
                    <span className={styles.clipOnlyBadge}>{hit.metadata.title}</span>
                  ) : null}
                </div>
                <p className={styles.searchClaim}>{hit.text || hit.claim}</p>
                <p className={styles.itemText}>
                  Rank #{hit.rank}
                  {hit.start_ms
                    ? ` · ${(hit.start_ms / 1000).toFixed(1)}s–${(hit.end_ms / 1000).toFixed(1)}s`
                    : ""}
                </p>
              </article>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
