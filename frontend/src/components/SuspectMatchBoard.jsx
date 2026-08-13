import React, { useMemo, useState } from "react";
import styles from "../pages/CasePage.module.css";

function shortName(value, fallback = "Unknown photo") {
  if (!value) return fallback;
  return String(value);
}

function FindingRow({ finding, compact }) {
  const meta = finding.metadata || {};
  const isMatch = meta.match === true;
  const confidence = Number(finding.confidence);
  const pct = Number.isFinite(confidence) ? `${Math.round(confidence * 100)}%` : "—";
  const csafe = Number(finding.csafe_score);
  const passed = finding.csafe_passed === true;
  const target =
    meta.target_filename ||
    (meta.target_kind === "frame" ? "video frame" : "scene still");

  return (
    <article
      className={`${styles.suspectHit} ${isMatch ? styles.suspectHitMatch : styles.suspectHitMiss}`}
    >
      <div className={styles.badgeRow}>
        <span className={isMatch ? styles.llavaBadge : styles.clipOnlyBadge}>
          {isMatch ? "Match" : "No match"}
        </span>
        <span className={styles.confidenceBadge}>{pct}</span>
        {Number.isFinite(csafe) ? (
          <span className={passed ? styles.llavaBadge : styles.bioBadge}>
            C-SAFE {csafe.toFixed(2)} {passed ? "pass" : "drop"}
          </span>
        ) : null}
      </div>
      {!compact ? (
        <p className={styles.searchClaim}>{finding.claim}</p>
      ) : (
        <p className={styles.suspectHitTarget}>vs {shortName(target)}</p>
      )}
    </article>
  );
}

function SuspectGroup({ group, defaultOpen }) {
  const [open, setOpen] = useState(defaultOpen);
  const matches = group.findings.filter((f) => f.metadata?.match === true);
  const misses = group.findings.filter((f) => f.metadata?.match !== true);

  return (
    <section className={styles.suspectGroup}>
      <button
        type="button"
        className={styles.suspectGroupHeader}
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
      >
        <span className={styles.suspectGroupTitle}>{group.label}</span>
        <span className={styles.badgeRow}>
          <span className={matches.length ? styles.llavaBadge : styles.clipOnlyBadge}>
            {matches.length} match{matches.length === 1 ? "" : "es"}
          </span>
          <span className={styles.clipOnlyBadge}>
            {group.findings.length} compared
          </span>
        </span>
        <span className={styles.suspectChevron}>{open ? "▾" : "▸"}</span>
      </button>

      {open ? (
        <div className={styles.suspectGroupBody}>
          {matches.length ? (
            <div className={styles.suspectHitList}>
              {matches.map((finding) => (
                <FindingRow key={finding.id} finding={finding} />
              ))}
            </div>
          ) : (
            <p className={styles.infoText}>No face match for this suspect.</p>
          )}
          {misses.length ? (
            <details className={styles.suspectMisses}>
              <summary>
                {misses.length} other comparison{misses.length === 1 ? "" : "s"}
              </summary>
              <div className={styles.suspectHitList}>
                {misses.map((finding) => (
                  <FindingRow key={finding.id} finding={finding} compact />
                ))}
              </div>
            </details>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

export default function SuspectMatchBoard({ findings = [], evidenceList = [] }) {
  const nameById = useMemo(() => {
    const map = {};
    evidenceList.forEach((item) => {
      map[item.id] = item.original_filename;
    });
    return map;
  }, [evidenceList]);

  const biometric = findings.filter((f) => (f.agent_name || "") === "biometric");
  const other = findings.filter((f) => (f.agent_name || "") !== "biometric");

  const groups = useMemo(() => {
    const byId = new Map();
    biometric.forEach((finding) => {
      const id = finding.metadata?.reference_image_id || "unknown";
      if (!byId.has(id)) {
        const label =
          finding.metadata?.reference_filename ||
          nameById[id] ||
          "Suspect photo";
        byId.set(id, { id, label, findings: [] });
      }
      byId.get(id).findings.push(finding);
    });
    return Array.from(byId.values());
  }, [biometric, nameById]);

  const matchCount = biometric.filter((f) => f.metadata?.match === true).length;

  if (!findings.length) return null;

  return (
    <div className={styles.suspectBoard}>
      {groups.length ? (
        <>
          <div className={styles.suspectSummary}>
            <strong>Face match</strong>
            <span>
              {groups.length} suspect{groups.length === 1 ? "" : "s"} · {matchCount}{" "}
              match{matchCount === 1 ? "" : "es"} · {biometric.length} comparison
              {biometric.length === 1 ? "" : "s"}
            </span>
          </div>
          {groups.map((group) => (
            <SuspectGroup
              key={group.id}
              group={group}
              defaultOpen={group.findings.some((f) => f.metadata?.match === true) || groups.length === 1}
            />
          ))}
        </>
      ) : null}

      {other.length ? (
        <div className={styles.otherFindings}>
          <p className={styles.infoText}>Other agents</p>
          <div className={styles.searchGrid}>
            {other.map((finding, index) => (
              <article className={styles.searchHitText} key={finding.id || index}>
                <div className={styles.badgeRow}>
                  <span className={styles.clipOnlyBadge}>{finding.agent_name || "agent"}</span>
                  <span className={styles.confidenceBadge}>
                    {Number.isFinite(Number(finding.confidence))
                      ? `${Math.round(Number(finding.confidence) * 100)}%`
                      : "—"}
                  </span>
                  {Number.isFinite(Number(finding.csafe_score)) ? (
                    <span className={finding.csafe_passed ? styles.llavaBadge : styles.bioBadge}>
                      C-SAFE {Number(finding.csafe_score).toFixed(2)}{" "}
                      {finding.csafe_passed ? "pass" : "drop"}
                    </span>
                  ) : null}
                </div>
                <p className={styles.searchClaim}>{finding.claim || "No claim"}</p>
              </article>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
