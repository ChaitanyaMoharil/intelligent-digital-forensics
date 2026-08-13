import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import styles from "./Sidebar.module.css";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Caseload" },
  { to: "/cases", label: "Cases" },
  { to: "/search", label: "Global search" },
  { to: "/audit", label: "Audit trail" },
];

function Sidebar() {
  const navigate = useNavigate();
  const fullName = localStorage.getItem("full_name") || "Investigator";
  const unit = localStorage.getItem("unit_name") || "Cyber Forensics Cell";

  const handleLogout = () => {
    localStorage.clear();
    navigate("/login");
  };

  return (
    <aside className={styles.sidebar}>
      <div>
        <div className={styles.brand}>
          <span className={styles.brandIcon}>◆</span>
          <div>
            <div className={styles.brandName}>IDF Console</div>
            <div className={styles.brandSub}>AGENTIC FORENSICS</div>
          </div>
        </div>
        <nav className={styles.nav}>
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `${styles.navItem} ${isActive ? styles.navItemActive : ""}`}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </div>
      <div className={styles.userBlock}>
        <div className={styles.signedInLabel}>SIGNED IN</div>
        <div className={styles.userName}>{fullName}</div>
        <div className={styles.userUnit}>{unit}</div>
        <button className={styles.signOut} onClick={handleLogout}>Sign out</button>
      </div>
    </aside>
  );
}

export default Sidebar;