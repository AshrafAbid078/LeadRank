import Link from "next/link";
import CampaignForm from "@/components/campaign-form";

export default function NewCampaignPage() {
  return (
    <main>
      <Link href="/campaigns">All campaigns</Link>
      <div className="page-heading">
        <h1>New campaign</h1>
      </div>
      <CampaignForm />
    </main>
  );
}
