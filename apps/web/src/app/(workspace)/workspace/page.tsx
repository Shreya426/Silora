"use client";
import { Title } from "@/components/ui/shared";
import { Members } from "@/features/workspace/members";
import { BusinessForm } from "@/features/workspace/business-form";
import { useWorkspace } from "@/features/workspace/context";
import { Timeline } from "@/features/activity/timeline";
export default function Settings() {
  const { workspace, canManage, userId, refresh } = useWorkspace();
  return (
    <>
      <Title
        title="Workspace settings"
        subtitle="Business details, access and recent changes."
      />
      <div className="split">
        <section className="card pad">
          <h2>{workspace.name}</h2>
          {canManage ? (
            <BusinessForm
              workspace={workspace}
              userId={userId}
              refresh={refresh}
            />
          ) : (
            <p>
              {[
                workspace.business_type,
                workspace.industry,
                workspace.city,
                workspace.state,
                workspace.country,
              ]
                .filter(Boolean)
                .join(" · ")}
            </p>
          )}
        </section>
        <div className="stack">
          <Members />
          <Timeline />
        </div>
      </div>
    </>
  );
}
