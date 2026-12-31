import CampaignWorkspace from "@/components/campaign-workspace";

export default async function RankingPage({
  params,
}: {
  params: Promise<{ campaignId: string }>;
}) {
  const { campaignId } = await params;
  return <CampaignWorkspace key={campaignId} id={campaignId} view="ranking" />;
}
