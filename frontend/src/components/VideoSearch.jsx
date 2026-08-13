import React, { useState } from "react";
import api from "../hooks/useApi";
import FrameThumbnail from "./FrameThumbnail";
import SuspectMatchBoard from "./SuspectMatchBoard";
import styles from "../pages/CasePage.module.css";

export default function VideoSearch({ caseId, hasIndexedVideo, evidenceList = [] }) {
  const [query, setQuery] = useState("");
  const [useRerank, setUseRerank] = useState(false);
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
      const response = await api.post(`/cases/${caseId}/search/video`, {
        query: trimmed,
        top_k: 10,
        use_rerank: useRerank,
        clip_recall_k: 50,
        final_top_k: 5,
      });
      setResults(response.data);
    } catch (err) {
      const detail = err.response?.data?.detail || "Video search failed.";
      const text = String(detail);
      if (
        text.includes("name resolution") ||
        text.includes("urlopen") ||
        text.includes("CLIP weights")
      ) {
        setError(
          `${detail} — Celery is likely still downloading CLIP (~354MB) after rebuild. ` +
            "Watch docker logs idf_celery for the % progress, wait until 100%, then retry (LLaVA off)."
        );
      } else {
        setError(detail);
      }
    } finally {
      setLoading(false);
    }
  };

  const pipelineLabel = results?.pipeline?.pipeline === "clip+llava"
    ? "CLIP recall → LLaVA re-rank"
    : "CLIP only";

  return (
    <section className={styles.searchSection}>
      <h3 className={styles.sectionTitle}>Video search (Phase 3–4)</h3>
      <p className={styles.hint}>
        Phase 3: CLIP semantic search. Phase 4: LLaVA re-ranks top CLIP hits for
        sharper results (requires Ollama + <code>llava</code> model).
      </p>

      {!hasIndexedVideo ? (
        <p className={styles.infoText}>
          Upload a video and wait until status is <strong>indexed</strong> before searching.
        </p>
      ) : null}

      <label className={styles.rerankToggle}>
        <input
          type="checkbox"
          checked={useRerank}
          onChange={(e) => setUseRerank(e.target.checked)}
          disabled={loading || !hasIndexedVideo}
        />
        LLaVA re-rank (Phase 4) — slower, more accurate
      </label>

      <form className={styles.searchForm} onSubmit={handleSearch}>
        <input
          type="text"
          className={styles.searchInput}
          placeholder="Describe what you are looking for in the video..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          disabled={loading || !hasIndexedVideo}
        />
        <button
          type="submit"
          className={styles.primaryBtn}
          disabled={loading || !hasIndexedVideo}
        >
          {loading
            ? useRerank
              ? "CLIP → LLaVA…"
              : "Searching…"
            : "Search frames"}
        </button>
      </form>

      {error ? <p className={styles.errorText}>{error}</p> : null}

      {results ? (
        <div className={styles.searchResults}>
          <p className={styles.infoText}>
            Query: <strong>{results.query}</strong> · {pipelineLabel} · {results.total}{" "}
            result{results.total === 1 ? "" : "s"}
            {results.pipeline?.clip_candidates != null
              ? ` (from ${results.pipeline.clip_candidates} CLIP candidates)`
              : ""}
          </p>
          {results.message ? (
            <p className={styles.warnText}>{results.message}</p>
          ) : null}
          {results.biometric_handoff?.status === "completed" ? (
            <p className={styles.successText}>
              Video → biometric: {results.biometric_handoff.suspect_count || 1} suspect
              {(results.biometric_handoff.suspect_count || 1) === 1 ? "" : "s"} ·{" "}
              {results.biometric_handoff.finding_count || 0} comparison
              {(results.biometric_handoff.finding_count || 0) === 1 ? "" : "s"} ·{" "}
              {results.biometric_handoff.frame_ids?.length || 0} frame
              {(results.biometric_handoff.frame_ids?.length || 0) === 1 ? "" : "s"}.
            </p>
          ) : null}
          {results.biometric_handoff?.status === "skipped_no_reference" ? (
            <p className={styles.warnText}>
              Mark at least one image as Suspect on the Evidence tab before face search.
            </p>
          ) : null}
          {results.biometric_handoff?.findings?.length ? (
            <SuspectMatchBoard
              findings={results.biometric_handoff.findings}
              evidenceList={evidenceList}
            />
          ) : null}
          <div className={styles.searchGrid}>
            {results.results.map((hit) => (
              <article className={styles.searchHit} key={`${hit.frame_id}-${hit.rank}`}>
                <FrameThumbnail
                  caseId={caseId}
                  evidenceId={hit.evidence_id}
                  frameId={hit.frame_id}
                  frameNumber={hit.frame_number}
                />
                <div className={styles.searchHitBody}>
                  <div className={styles.badgeRow}>
                    <span className={styles.confidenceBadge}>
                      {(hit.confidence * 100).toFixed(0)}% match
                    </span>
                    {hit.metadata?.llava_verified ? (
                      <span className={styles.llavaBadge}>LLaVA YES</span>
                    ) : null}
                    {hit.metadata?.biometric_handoff ? (
                      <span className={styles.bioBadge}>→ Biometric</span>
                    ) : null}
                    {hit.metadata?.rerank_stage === "clip_only" ? (
                      <span className={styles.clipOnlyBadge}>CLIP only</span>
                    ) : null}
                  </div>
                  <p className={styles.searchClaim}>{hit.claim}</p>
                  <p className={styles.itemText}>
                    Rank #{hit.rank} · Frame {hit.frame_number} ·{" "}
                    {(hit.timestamp_ms / 1000).toFixed(1)}s
                  </p>
                </div>
              </article>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
