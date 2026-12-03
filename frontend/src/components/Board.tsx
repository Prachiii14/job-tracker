import { useEffect, useMemo, useRef, useState } from "react";
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  closestCorners,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import type { DragEndEvent, DragOverEvent, DragStartEvent, UniqueIdentifier } from "@dnd-kit/core";
import { SortableContext, arrayMove, sortableKeyboardCoordinates, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { api } from "../api";
import { STATUSES, STATUS_LABELS } from "../types";
import type { Application, Status } from "../types";
import Card, { CardBody } from "./Card";

type Columns = Record<Status, number[]>;

function buildColumns(apps: Application[]): Columns {
  const columns: Columns = { wishlist: [], applied: [], interview: [], offer: [], rejected: [] };
  [...apps]
    .sort((a, b) => a.position - b.position || a.id - b.id)
    .forEach((app) => columns[app.status].push(app.id));
  return columns;
}

function isStatus(id: UniqueIdentifier): id is Status {
  return typeof id === "string" && (STATUSES as readonly string[]).includes(id);
}

interface ColumnProps {
  status: Status;
  ids: number[];
  byId: Map<number, Application>;
  onOpen: (app: Application) => void;
  onAdd: (status: Status) => void;
}

function Column({ status, ids, byId, onOpen, onAdd }: ColumnProps) {
  const { setNodeRef, isOver } = useDroppable({ id: status });
  return (
    <section className={`column${isOver ? " over" : ""}`} aria-label={STATUS_LABELS[status]}>
      <header className="column-head">
        <h2>
          {STATUS_LABELS[status]} <span className="count">{ids.length}</span>
        </h2>
        <button type="button" className="icon-btn" aria-label={`Add application to ${STATUS_LABELS[status]}`} onClick={() => onAdd(status)}>
          +
        </button>
      </header>
      <SortableContext items={ids} strategy={verticalListSortingStrategy}>
        <div ref={setNodeRef} className="column-body">
          {ids.map((id) => {
            const app = byId.get(id);
            return app ? <Card key={id} app={app} onOpen={onOpen} /> : null;
          })}
          {ids.length === 0 && <p className="empty">Drop a card here</p>}
        </div>
      </SortableContext>
    </section>
  );
}

interface BoardProps {
  apps: Application[];
  onOpen: (app: Application) => void;
  onAdd: (status: Status) => void;
  onReload: () => Promise<void>;
  onError: (message: string) => void;
}

export default function Board({ apps, onOpen, onAdd, onReload, onError }: BoardProps) {
  const [columns, setColumns] = useState<Columns>(() => buildColumns(apps));
  const [activeId, setActiveId] = useState<number | null>(null);
  const start = useRef<{ status: Status; index: number } | null>(null);
  const byId = useMemo(() => new Map(apps.map((a) => [a.id, a])), [apps]);

  useEffect(() => {
    setColumns(buildColumns(apps));
  }, [apps]);

  const sensors = useSensors(
    // A small distance means a plain click opens the card instead of starting a drag.
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  function findColumn(id: UniqueIdentifier): Status | undefined {
    if (isStatus(id)) return id;
    return STATUSES.find((s) => columns[s].includes(Number(id)));
  }

  function handleDragStart(event: DragStartEvent) {
    const id = Number(event.active.id);
    const status = findColumn(event.active.id);
    setActiveId(id);
    if (status) start.current = { status, index: columns[status].indexOf(id) };
  }

  // While dragging over another column, move the card there so the list makes room for it.
  function handleDragOver({ active, over }: DragOverEvent) {
    if (!over) return;
    const from = findColumn(active.id);
    const to = findColumn(over.id);
    if (!from || !to || from === to) return;

    const id = Number(active.id);
    setColumns((prev) => {
      const target = prev[to];
      let index = target.length;
      if (!isStatus(over.id)) {
        const overIndex = target.indexOf(Number(over.id));
        const activeTop = active.rect.current.translated?.top ?? 0;
        const below = activeTop > over.rect.top + over.rect.height / 2;
        index = overIndex + (below ? 1 : 0);
      }
      return {
        ...prev,
        [from]: prev[from].filter((x) => x !== id),
        [to]: [...target.slice(0, index), id, ...target.slice(index)],
      };
    });
  }

  async function handleDragEnd({ active, over }: DragEndEvent) {
    setActiveId(null);
    const id = Number(active.id);
    const origin = start.current;
    start.current = null;
    const status = findColumn(active.id);
    if (!status || !origin) return;

    let next = columns;
    if (over) {
      const overStatus = findColumn(over.id);
      if (overStatus === status) {
        const oldIndex = columns[status].indexOf(id);
        const newIndex = isStatus(over.id) ? columns[status].length - 1 : columns[status].indexOf(Number(over.id));
        if (oldIndex !== -1 && newIndex !== -1 && oldIndex !== newIndex) {
          next = { ...columns, [status]: arrayMove(columns[status], oldIndex, newIndex) };
          setColumns(next);
        }
      }
    }

    const position = next[status].indexOf(id);
    if (status === origin.status && position === origin.index) return; // dropped where it started

    try {
      await api.move(id, status, position);
      await onReload();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not move the card");
      await onReload(); // put the board back in line with the server
    }
  }

  function handleDragCancel() {
    setActiveId(null);
    start.current = null;
    setColumns(buildColumns(apps));
  }

  const activeApp = activeId !== null ? byId.get(activeId) : undefined;

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCorners}
      onDragStart={handleDragStart}
      onDragOver={handleDragOver}
      onDragEnd={handleDragEnd}
      onDragCancel={handleDragCancel}
    >
      <div className="board">
        {STATUSES.map((status) => (
          <Column key={status} status={status} ids={columns[status]} byId={byId} onOpen={onOpen} onAdd={onAdd} />
        ))}
      </div>
      <DragOverlay>
        {activeApp ? (
          <div className="card overlay">
            <CardBody app={activeApp} />
          </div>
        ) : null}
      </DragOverlay>
    </DndContext>
  );
}
