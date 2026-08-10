import React, { useEffect, useState } from "react";
import api from "../hooks/useApi";
import styles from "../pages/CasePage.module.css";

/**
 * Loads frame JPEG via authenticated API proxy (MinIO presigned URLs break in Docker).
 */
export default function FrameThumbnail({ caseId, evidenceId, frameId, frameNumber }) {
  const [src, setSrc] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let objectUrl = null;
    setFailed(false);
    setSrc(null);

    api
      .get(
        `/cases/${caseId}/evidence/${evidenceId}/frames/${frameId}/preview`,
        { responseType: "blob" }
      )
      .then((res) => {
        objectUrl = URL.createObjectURL(res.data);
        setSrc(objectUrl);
      })
      .catch(() => setFailed(true));

    return () => {
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [caseId, evidenceId, frameId]);

  if (failed || !src) {
    return (
      <div className={styles.framePlaceholder}>
        {failed ? "Preview failed" : "Loading…"}
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={`Frame ${frameNumber}`}
      className={styles.frameImg}
    />
  );
}
