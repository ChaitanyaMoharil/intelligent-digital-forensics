/** Evidence upload component. [Person A] — logic already in CasePage; extract here over time */
export default function EvidenceUpload({ caseId, onUploaded }) {
  return (
    <section>
      <h3>Upload Evidence</h3>
      <input
        type="file"
        disabled
        title="Stub — use CasePage upload for now"
      />
      <p>TODO: extract upload UI from CasePage into this reusable component.</p>
    </section>
  );
}
