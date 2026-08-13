import React, { useState } from "react";
import api from "../hooks/useApi";
import styles from "../pages/CasePage.module.css";

const ROLES = [
  { id: "suspect", label: "Suspect" },
  { id: "scene", label: "Scene" },
];
const HINTS = ["suspect", "reference", "mugshot", "probe", "id_photo"];

function inferredRole(evidence) {
  if (evidence.evidence_role === "suspect" || evidence.evidence_role === "scene") {
    return evidence.evidence_role;
  }
  const name = (evidence.original_filename || "").toLowerCase();
  return HINTS.some((hint) => name.includes(hint)) ? "suspect" : "scene";
}

export default function ImageRoleToggle({ caseId, evidence, onUpdated }) {
  const [busy, setBusy] = useState(false);
  const current = inferredRole(evidence);

  const setRole = async (role) => {
    if (role === current || busy) return;
    setBusy(true);
    try {
      await api.patch(`/cases/${caseId}/evidence/${evidence.id}/role`, {
        evidence_role: role,
      });
      if (onUpdated) onUpdated();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={styles.roleToggle} role="group" aria-label="Image role">
      <span className={styles.roleHint}>Use as</span>
      {ROLES.map((role) => (
        <button
          key={role.id}
          type="button"
          className={`${styles.roleBtn} ${current === role.id ? styles.roleBtnActive : ""}`}
          onClick={() => setRole(role.id)}
          disabled={busy}
        >
          {role.label}
        </button>
      ))}
    </div>
  );
}
