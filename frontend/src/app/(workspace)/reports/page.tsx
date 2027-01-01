import ReportsWorkspace from "@/components/reports-workspace";
export default async function ReportsPage({
  searchParams,
}: {
  searchParams: Promise<{ campaign_id?: string; report_id?: string }>;
}) {
  const query = await searchParams;
  return (
    <ReportsWorkspace
      key={(query.campaign_id ?? "") + (query.report_id ?? "")}
      initialCampaign={query.campaign_id}
      initialReport={query.report_id}
    />
  );
}
