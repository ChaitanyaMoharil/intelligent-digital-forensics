import React from "react";
import { Link } from "react-router-dom";

function GlobalSearchPage() {
  return (
    <>
      <div className="page-header">
        <h1 className="page-title">Global search</h1>
      </div>
      <p className="page-subtitle">
        Cross-case search is not wired yet. Open a case and use the Search or
        Assistant tabs for video, text, documents, and face match.
      </p>
      <p>
        <Link to="/cases">Go to cases</Link>
      </p>
    </>
  );
}

export default GlobalSearchPage;
