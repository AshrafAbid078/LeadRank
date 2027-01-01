import Workspace from "@/components/navigation";
import WorkspaceSession from "@/components/workspace-session";

export default function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <Workspace>
      <WorkspaceSession>{children}</WorkspaceSession>
    </Workspace>
  );
}
