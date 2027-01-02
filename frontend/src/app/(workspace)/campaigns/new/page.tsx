import Link from "next/link";
import CampaignForm from "@/components/campaign-form";

export default function NewCampaignPage() {
  return (
    <main>
      <Link href="/campaigns">All campaigns</Link>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Campaign setup</p>
          <h1>New campaign</h1>
          <p className="muted">
            Set the calling window, cost and capacity. Save the draft before
            uploading leads.
          </p>
        </div>
      </div>
      <CampaignForm />
    </main>
  );
}
