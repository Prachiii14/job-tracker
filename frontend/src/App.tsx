import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { useAuth } from "./auth";
import AuthPage from "./components/AuthPage";
import ApplicationModal from "./components/ApplicationModal";
import Board from "./components/Board";
import Dashboard from "./components/Dashboard";
import { formatDay } from "./components/Card";
import type { Application, Status } from "./types";

type View = "board" | "dashboard";

interface ModalState {
  application: Application | null;
  status: Status;
}

function Tracker() {
  const { user, logout } = useAuth();
  const [view, setView] = useState<View>("board");
  const [apps, setApps] = useState<Application[]>([]);
  const [reminders, setReminders] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState<ModalState | null>(null);

  const reload = useCallback(async () => {
    try {
      const [a, r] = await Promise.all([api.list(), api.reminders()]);
      setApps(a);
      setReminders(r);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load your applications");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  return (
    <div className="shell">
      <header className="topbar">
        <h1>Job Tracker</h1>
        <nav aria-label="Views">
          <button type="button" className={view === "board" ? "tab active" : "tab"} onClick={() => setView("board")}>
            Board
          </button>
          <button type="button" className={view === "dashboard" ? "tab active" : "tab"} onClick={() => setView("dashboard")}>
            Dashboard
          </button>
        </nav>
        <span className="spacer" />
        <button type="button" className="primary" onClick={() => setModal({ application: null, status: "wishlist" })}>
          + Add
        </button>
        <span className="user">{user?.name}</span>
        <button type="button" onClick={logout}>
          Log out
        </button>
      </header>

      {error && (
        <p className="banner error" role="alert">
          {error}
        </p>
      )}

      {loading ? (
        <p className="muted pad">Loading...</p>
      ) : view === "board" ? (
        <main className="content">
          {reminders.length > 0 && (
            <section className="reminders" aria-label="Reminders">
              <h2>Reminders</h2>
              <ul>
                {reminders.map((r) => (
                  <li key={r.id}>
                    <button type="button" className={`reminder ${r.reminder_state ?? ""}`} onClick={() => setModal({ application: r, status: r.status })}>
                      <strong>{r.company}</strong>
                      <span>
                        {r.reminder_note || "Follow up"} · {r.reminder_date ? formatDay(r.reminder_date) : ""}
                        {r.reminder_state === "overdue" ? " (overdue)" : r.reminder_state === "today" ? " (today)" : ""}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <Board
            apps={apps}
            onOpen={(application) => setModal({ application, status: application.status })}
            onAdd={(status) => setModal({ application: null, status })}
            onReload={reload}
            onError={setError}
          />
        </main>
      ) : (
        <main className="content">
          <Dashboard refreshKey={apps} />
        </main>
      )}

      {modal && (
        <ApplicationModal
          key={modal.application?.id ?? `new-${modal.status}`}
          application={modal.application}
          initialStatus={modal.status}
          onClose={() => setModal(null)}
          onChanged={reload}
        />
      )}
    </div>
  );
}

export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <p className="muted pad">Loading...</p>;
  return user ? <Tracker /> : <AuthPage />;
}
