import ModelMetrics from "@/components/model-metrics";
export default async function ModelPage({
  params,
}: {
  params: Promise<{ version: string }>;
}) {
  const { version } = await params;
  return <ModelMetrics key={version} version={version} />;
}
