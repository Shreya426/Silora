"use client";
import Link from "next/link";
import { useState } from "react";
import type { Activity, Page } from "@/lib/api/contracts";
import { statuses } from "@/lib/api/contracts";
import { dateLabel } from "@/lib/format";
import { useResource } from "@/lib/api/use-resource";
import { useWorkspace } from "@/features/workspace/context";
import { Feedback, Pagination, Empty } from "@/components/ui/shared";

export function Events({
  events,
  links = false,
}: {
  events: Activity[];
  links?: boolean;
}) {
  const { userId } = useWorkspace();
  if (!events.length)
    return (
      <Empty
        title="No activity yet"
        detail="Case updates and evidence uploads will appear here."
      />
    );
  return (
    <ol className="events">
      {events.map((event) => {
        const extra =
          event.event_type === "status_changed" && event.payload.status
            ? statuses[event.payload.status]
            : event.event_type === "priority_changed"
              ? event.payload.priority
              : event.payload.role;
        const text =
          event.event_type.replaceAll("_", " ") + (extra ? " · " + extra : "");
        return (
          <li key={event.id}>
            <div>
              {links && event.case_id ? (
                <Link href={"/cases/" + event.case_id}>{text}</Link>
              ) : (
                <b>{text}</b>
              )}
              <small>
                {event.actor_id === userId
                  ? "You"
                  : event.actor_id
                    ? "Member " + event.actor_id.slice(0, 6)
                    : "System"}{" "}
                · {dateLabel(event.occurred_at, true)}
              </small>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
export function Timeline({ caseId }: { caseId?: string }) {
  const { base } = useWorkspace();
  const [page, setPage] = useState(1);
  const result = useResource<Page<Activity>>(
    base + (caseId ? "/cases/" + caseId : "") + "/activity?page=" + page,
  );
  return (
    <section className="card">
      <header className="section-head">
        <h2>Activity timeline</h2>
      </header>
      {result.value ? (
        <>
          <Events events={result.value.items} links={!caseId} />
          <Pagination result={result.value} onPage={setPage} />
        </>
      ) : (
        <Feedback {...result} />
      )}
    </section>
  );
}
