import React from "react";
import { useNavigate } from "react-router-dom";
import styles from "./Navbar.module.css";

function Navbar({ title = "IDF System", username }) {
  const navigate = useNavigate();

  const handleLogout = () => {
    localStorage.clear();
    navigate("/login");
  };

  return (
    <header className={styles.navbar}>
      <h1 className={styles.title}>{title}</h1>
      <div className={styles.actions}>
        <span className={styles.userText}>{username || "Investigator"}</span>
        <button type="button" className={styles.logoutButton} onClick={handleLogout}>
          Logout
        </button>
      </div>
    </header>
  );
}

export default Navbar;
