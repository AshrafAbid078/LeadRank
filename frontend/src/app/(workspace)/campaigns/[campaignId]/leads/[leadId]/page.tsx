import ScoreExplanation from "@/components/score-explanation";
export default async function LeadPage({
  params,
}: {
  params: Promise<{ campaignId: string; leadId: string }>;
}) {
  const { campaignId, leadId } = await params;
  return (
    <ScoreExplanation
      key={campaignId + leadId}
      campaignId={campaignId}
      leadId={leadId}
    />
  );
}
