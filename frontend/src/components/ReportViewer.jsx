/** Forensic report viewer. [Person A / D] — TODO */
export default function ReportViewer({ reportUrl, narrative }) {
  return (
    <section>
      <h3>Report</h3>
      <p>{narrative || "No report generated yet."}</p>
      {reportUrl ? (
        <a href={reportUrl} target="_blank" rel="noreferrer">
          Download PDF
        </a>
      ) : null}
    </section>
  );
}
