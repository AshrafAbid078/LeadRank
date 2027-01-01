import DailyCalls from "@/components/daily-calls";

export default async function OutcomesPage({
  params,
}: {
  params: Promise<{ campaignId: string }>;
}) {
  const { campaignId } = await params;
  return <DailyCalls key={campaignId} id={campaignId} mode="outcomes" />;
}
