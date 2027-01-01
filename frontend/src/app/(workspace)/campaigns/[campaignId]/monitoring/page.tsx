import ReportsWorkspace from "@/components/reports-workspace";
export default async function MonitoringPage({
  params,
}: {
  params: Promise<{ campaignId: string }>;
}) {
  const { campaignId } = await params;
  return <ReportsWorkspace key={campaignId} initialCampaign={campaignId} />;
}
