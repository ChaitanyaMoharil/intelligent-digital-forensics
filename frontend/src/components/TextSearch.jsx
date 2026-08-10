import React, { useState } from "react";
import api from "../hooks/useApi";
import styles from "../pages/CasePage.module.css";

export default function TextSearch({ caseId, hasIndexedText }) {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [results, setResults] = useState(null);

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
    } catch (err) {
      setError(err.response?.data?.detail || "Text search failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className={styles.searchSection}>
      <h3 className={styles.sectionTitle}>Text search (Phase 5)</h3>
      <p className={styles.hint}>
        Semantic search over Whisper transcripts (temporary Person B index — Person D
        RAG will replace later). Try words you know were spoken.
      </p>

      {!hasIndexedText ? (
        <p className={styles.infoText}>
          Upload audio and wait until status is <strong>indexed</strong>. If status is{" "}
          <strong>done</strong>, click <strong>Index text</strong> on the audio card.
        </p>
      ) : null}

      <form className={styles.searchForm} onSubmit={handleSearch}>
        <input
          type="text"
          className={styles.searchInput}
          placeholder="e.g. murder in Thane, testing English..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          disabled={loading || !hasIndexedText}
        />
        <button
          type="submit"
          className={styles.primaryBtn}
          disabled={loading || !hasIndexedText}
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
            {results.results.map((hit) => (
              <article className={styles.searchHitText} key={`${hit.chunk_id}-${hit.rank}`}>
                <div className={styles.badgeRow}>
                  <span className={styles.confidenceBadge}>
                    {(hit.confidence * 100).toFixed(0)}% match
                  </span>
                  {hit.speaker_label ? (
                    <span className={styles.clipOnlyBadge}>{hit.speaker_label}</span>
                  ) : null}
                </div>
                <p className={styles.searchClaim}>{hit.text}</p>
                <p className={styles.itemText}>
                  Rank #{hit.rank}
                  {hit.start_ms != null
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
