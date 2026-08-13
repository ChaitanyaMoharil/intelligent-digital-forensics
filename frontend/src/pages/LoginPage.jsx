import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../hooks/useApi";
import styles from "./LoginPage.module.css";

function LoginPage() {
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const body = new URLSearchParams();
      body.append("username", username);
      body.append("password", password);

      const response = await api.post("/auth/login", body, {
        headers: {
          "Content-Type": "application/x-www-form-urlencoded"
        }
      });

      const { access_token, investigator_id, full_name } = response.data;
      localStorage.setItem("idf_token", access_token);
      localStorage.setItem("investigator_id", investigator_id);
      localStorage.setItem("username", response.data.username || "");
      localStorage.setItem("full_name", full_name || "");
      navigate("/dashboard");
    } catch (err) {
      setError(err.response?.data?.detail || "Login failed. Please try again.");
    } finally {
      setLoading(false);
    }
  };

return (
  <div className={styles.container}>
    <div className={styles.left}>
      <div className={styles.brand}><span>◆</span> IDF Console</div>
      <p className={styles.eyebrow}>AGENTIC MULTI-MODAL FORENSIC INTELLIGENCE</p>
      <h1 className={styles.headline}>Evidence in. Correlated, cited findings out.</h1>
      <p className={styles.desc}>
        Upload seized video, audio, images and documents. Specialist agents extract,
        embed and index each modality, a fusion layer correlates them, and every
        finding stays traceable to its source frame, timestamp or page.
      </p>
      <ul className={styles.features}>
        <li>Video & audio intelligence agents</li>
        <li>Biometric matching with C-SAFE validation</li>
        <li>Page-indexed document RAG and PDF reporting</li>
      </ul>
      <p className={styles.footerNote}>chain-of-custody · sha256 verified · audit logged</p>
    </div>

    <form className={styles.card} onSubmit={handleSubmit}>
      <h2 className={styles.cardTitle}>Investigator sign-in</h2>
      <p className={styles.cardSub}>Access is restricted to authorised case personnel.</p>

      <label className={styles.label}>USERNAME</label>
      <input value={username} onChange={(e) => setUsername(e.target.value)} required />

      <label className={styles.label}>PASSWORD</label>
      <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />

      {error && <p className={styles.error}>{error}</p>}
      <button className="btn-primary" type="submit" disabled={loading} style={{width: "100%", marginTop: 8}}>
        {loading ? "Signing in..." : "Enter console"}
      </button>
    </form>
  </div>
);
}

export default LoginPage;
