import React, { useState } from "react";
import api from "../hooks/useApi";
import styles from "../pages/CasePage.module.css";

/** Person D — document-only Page Index via GET /rag-search */
export default function DocRagSearch({ caseId, hasDocuments }) {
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
      const response = await api.get(`/cases/${caseId}/rag-search`, {
        params: { q: trimmed },
      });
      setResults({ query: trimmed, hits: response.data || [] });
    } catch (err) {
      setError(err.response?.data?.detail || "Document RAG search failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className={styles.searchSection}>
      <h3 className={styles.sectionTitle}>Document RAG (Person D — Page Index)</h3>
      <p className={styles.hint}>
        Calls D&apos;s <code>/rag-search</code> endpoint only — keyword/structure match over{" "}
        <code>extracted_text</code> from PDF/TXT/CSV. No transcript results here.
      </p>

      {!hasDocuments ? (
        <p className={styles.infoText}>
          Upload a PDF, TXT, or CSV first. Text is extracted on upload (look for{" "}
          <strong>text ready</strong> on the evidence card).
        </p>
      ) : null}

      <form className={styles.searchForm} onSubmit={handleSearch}>
        <input
          type="text"
          className={styles.searchInput}
          placeholder="e.g. financial transaction, bank transfer…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          disabled={loading || !hasDocuments}
        />
        <button
          type="submit"
          className={styles.primaryBtn}
          disabled={loading || !hasDocuments}
        >
          {loading ? "Searching…" : "Search documents"}
        </button>
      </form>

      {error ? <p className={styles.errorText}>{error}</p> : null}

      {results ? (
        <div className={styles.searchResults}>
          <p className={styles.infoText}>
            Query: <strong>{results.query}</strong> — {results.hits.length} hit
            {results.hits.length === 1 ? "" : "s"}
          </p>
          {results.hits.length === 0 ? (
            <p className={styles.warnText}>
              No Page Index hits. Try words that appear in the uploaded document.
            </p>
          ) : (
            <div className={styles.searchGrid}>
              {results.hits.map((hit, index) => (
                <article
                  className={styles.searchHitText}
                  key={`${hit.node_id || hit.chunk_id}-${index}`}
                >
                  <div className={styles.badgeRow}>
                    <span className={styles.confidenceBadge}>
                      {((hit.confidence || hit.score || 0) * 100).toFixed(0)}% overlap
                    </span>
                    <span className={styles.llavaBadge}>page_index</span>
                    {hit.metadata?.title ? (
                      <span className={styles.clipOnlyBadge}>{hit.metadata.title}</span>
                    ) : null}
                  </div>
                  <p className={styles.searchClaim}>{hit.text || hit.claim}</p>
                </article>
              ))}
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}
