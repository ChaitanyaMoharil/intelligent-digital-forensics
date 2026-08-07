/** Case dashboard shell. [Person A] — wire to existing DashboardPage/CasePage as needed */
export default function CaseDashboard({ caseData, stats }) {
  return (
    <section>
      <h2>Case Dashboard</h2>
      <p>{caseData?.title || "No case loaded"}</p>
      {/* TODO: stats widgets */}
    </section>
  );
}
