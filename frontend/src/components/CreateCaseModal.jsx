import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../hooks/useApi";
import styles from "./CreateCaseModal.module.css";

export default function CreateCaseModal({ open, onClose, onCreated }) {
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    title: "",
    description: "",
    suspect_name: "",
  });

  if (!open) return null;

  const update = (field) => (event) => {
    setForm((prev) => ({ ...prev, [field]: event.target.value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const title = form.title.trim();
    if (!title) {
      setError("Title is required.");
      return;
    }

    setCreating(true);
    setError("");
    try {
      const response = await api.post("/cases/", {
        title,
        description: form.description.trim() || null,
        suspect_name: form.suspect_name.trim() || null,
      });
      const created = response.data;
      setForm({ title: "", description: "", suspect_name: "" });
      onClose();
      if (onCreated) onCreated(created);
      if (created?.id) navigate(`/cases/${created.id}`);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to create case.");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div
      className={styles.backdrop}
      onClick={onClose}
      role="presentation"
    >
      <form
        className={styles.card}
        onSubmit={handleSubmit}
        onClick={(event) => event.stopPropagation()}
      >
        <h3 className={styles.title}>New case</h3>
        <label className={styles.label} htmlFor="case-title">
          Title
        </label>
        <input
          id="case-title"
          className={styles.input}
          value={form.title}
          onChange={update("title")}
          placeholder="e.g. Robbery in Andheri"
          required
          autoFocus
        />
        <label className={styles.label} htmlFor="case-description">
          Description
        </label>
        <textarea
          id="case-description"
          className={styles.textarea}
          value={form.description}
          onChange={update("description")}
          placeholder="Short case summary"
        />
        <label className={styles.label} htmlFor="case-suspect">
          Suspect name
        </label>
        <input
          id="case-suspect"
          className={styles.input}
          value={form.suspect_name}
          onChange={update("suspect_name")}
          placeholder="Optional"
        />
        {error ? <p className={styles.error}>{error}</p> : null}
        <div className={styles.actions}>
          <button
            className="btn-secondary"
            type="button"
            onClick={onClose}
            disabled={creating}
          >
            Cancel
          </button>
          <button className="btn-primary" type="submit" disabled={creating}>
            {creating ? "Creating…" : "Create case"}
          </button>
        </div>
      </form>
    </div>
  );
}
