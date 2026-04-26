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
      <form className={styles.card} onSubmit={handleSubmit}>
        <h1 className={styles.logo}>IDF - Intelligent Digital Forensic System</h1>
        <p className={styles.subtitle}>Secure Investigator Access</p>

        <label className={styles.label} htmlFor="username">
          Username
        </label>
        <input
          id="username"
          type="text"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          className={styles.input}
          placeholder="Enter username"
          required
        />

        <label className={styles.label} htmlFor="password">
          Password
        </label>
        <input
          id="password"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          className={styles.input}
          placeholder="Enter password"
          required
        />

        {error ? <p className={styles.error}>{error}</p> : null}

        <button type="submit" className={styles.button} disabled={loading}>
          {loading ? "Loading..." : "Login"}
        </button>
      </form>
    </div>
  );
}

export default LoginPage;
