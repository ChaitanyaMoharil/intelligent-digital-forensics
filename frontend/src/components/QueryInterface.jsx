/** Investigator query interface. [Person A] — TODO */
export default function QueryInterface({ caseId, onSubmit }) {
  return (
    <section>
      <h3>Ask a question</h3>
      <textarea placeholder="e.g. Who appears in the CCTV near the entrance?" rows={3} disabled />
      <button type="button" disabled>
        Submit query
      </button>
      <p>TODO: POST /cases/{'{caseId}'}/query</p>
    </section>
  );
}
