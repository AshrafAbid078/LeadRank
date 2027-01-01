import ScenarioComparison from "@/components/scenario-comparison";
export default async function SimulatorPage({
  searchParams,
}: {
  searchParams: Promise<{ campaign_id?: string }>;
}) {
  const { campaign_id } = await searchParams;
  return (
    <ScenarioComparison
      key={campaign_id ?? "all"}
      initialCampaign={campaign_id ?? ""}
    />
  );
}
