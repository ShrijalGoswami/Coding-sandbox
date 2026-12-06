import { Workspace } from "@/components/ide/Workspace";

export default async function WorkspacePage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = await params;
  return <Workspace taskId={taskId} />;
}
