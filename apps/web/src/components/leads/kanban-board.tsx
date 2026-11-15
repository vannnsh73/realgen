"use client";

import {
  DndContext,
  DragEndEvent,
  PointerSensor,
  closestCorners,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { Lead, LeadStatus, useLeadMutations } from "@/hooks/use-leads";
import { KanbanColumn } from "./kanban-column";

interface KanbanBoardProps {
  leads: Lead[];
  onQuickAdd?: (stage: LeadStatus) => void;
}

const ALL_STAGES: LeadStatus[] = [
  "New",
  "Contacted",
  "Qualified",
  "Site Visit",
  "Negotiation",
  "Won",
  "Lost",
];

export function KanbanBoard({ leads, onQuickAdd }: KanbanBoardProps) {
  const { updateLead } = useLeadMutations();

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: {
        distance: 8,
      },
    })
  );

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over) return;

    const leadId = active.id as string;
    const targetStage = over.id as LeadStatus;

    const currentLead = leads.find((l) => l.id === leadId);
    if (!currentLead || currentLead.status === targetStage) return;

    // Optimistically trigger backend stage transition
    updateLead.mutate({
      id: leadId,
      data: { status: targetStage },
    });
  };

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCorners}
      onDragEnd={handleDragEnd}
    >
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7 gap-3 items-start overflow-x-auto pb-4">
        {ALL_STAGES.map((stage) => {
          const stageLeads = leads.filter((l) => l.status === stage);
          return (
            <KanbanColumn
              key={stage}
              stage={stage}
              leads={stageLeads}
              onQuickAdd={onQuickAdd}
            />
          );
        })}
      </div>
    </DndContext>
  );
}
