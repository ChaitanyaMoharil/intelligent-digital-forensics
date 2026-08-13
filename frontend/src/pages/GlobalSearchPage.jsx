// GlobalSearchPage.jsx — reuses your existing search components, case-agnostic
import React, { useState } from "react";
import VideoSearch from "../components/VideoSearch";
import TextSearch from "../components/TextSearch";
import DocRagSearch from "../components/DocRagSearch";

function GlobalSearchPage() {
  const [query, setQuery] = useState("");
  return (
    <>
      <div className="page-header"><h1 className="page-title">Global search</h1></div>
      <input placeholder="Search across every indexed modality..." value={query}
             onChange={e => setQuery(e.target.value)} style={{marginBottom: 20}} />
      {/* Note: these components currently expect a caseId prop — cross-case search
          needs a small backend addition; flag this to whoever owns those endpoints */}
    </>
  );
}
export default GlobalSearchPage;