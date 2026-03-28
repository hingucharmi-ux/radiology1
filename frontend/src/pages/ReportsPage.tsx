import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch, parseError } from "../api/client";
import type { Report, Template } from "../api/types";

export function ReportsPage() {
  const [items, setItems] = useState<Report[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [templateId, setTemplateId] = useState("");
  const [title, setTitle] = useState("");
  const [saving, setSaving] = useState(false);

  const pageSize = 20;

  const load = useCallback(async () => {
    setErr(null);
    const [repRes, tplRes] = await Promise.all([
      apiFetch(`/api/reports?page=${page}&page_size=${pageSize}`),
      apiFetch("/api/templates"),
    ]);
    if (!repRes.ok) {
      setErr(await parseError(repRes));
      setLoading(false);
      return;
    }
    if (!tplRes.ok) {
      setErr(await parseError(tplRes));
      setLoading(false);
      return;
    }
    const data = (await repRes.json()) as { items: Report[]; total: number };
    setItems(data.items);
    setTotal(data.total);
    setTemplates(await tplRes.json());
    setLoading(false);
  }, [page]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    if (!templateId) return;
    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      setErr("Enter a report title.");
      return;
    }
    setSaving(true);
    setErr(null);
    try {
      const res = await apiFetch("/api/reports", {
        method: "POST",
        body: JSON.stringify({
          template_id: templateId,
          title: trimmedTitle,
          content: {},
        }),
      });
      if (!res.ok) throw new Error(await parseError(res));
      setShowCreate(false);
      setTitle("");
      setPage(1);
      await load();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to create report");
    } finally {
      setSaving(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  if (loading) {
    return <p className="muted">Loading reports…</p>;
  }

  return (
    <div className="page">
      <div className="page-head">
        <h1>Reports</h1>
        <button
          type="button"
          className="btn primary"
          onClick={() => setShowCreate(true)}
          disabled={templates.length === 0}
        >
          New report
        </button>
      </div>
      {templates.length === 0 && (
        <div className="banner warn">
          Create a <Link to="/templates">template</Link> before adding reports.
        </div>
      )}
      {err && <div className="banner error">{err}</div>}

      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Title</th>
              <th>Status</th>
              <th>Updated</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={4} className="muted">
                  No reports yet.
                </td>
              </tr>
            ) : (
              items.map((r) => (
                <tr key={r.id}>
                  <td>{r.title}</td>
                  <td>{r.status}</td>
                  <td>{new Date(r.updated_at).toLocaleString()}</td>
                  <td>
                    <Link to={`/reports/${r.id}`} className="btn small">
                      Open
                    </Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <div className="pagination">
          <button type="button" className="btn small" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            Previous
          </button>
          <span className="muted">
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            className="btn small"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </button>
        </div>
      )}

      {showCreate && (
        <div className="modal-backdrop" role="presentation" onClick={() => !saving && setShowCreate(false)}>
          <div className="modal" role="dialog" onClick={(e) => e.stopPropagation()}>
            <h2>New report</h2>
            <form onSubmit={onCreate} className="form">
              <label>
                Template
                <select value={templateId} onChange={(e) => setTemplateId(e.target.value)} required>
                  <option value="">Select…</option>
                  {templates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Title
                <input value={title} onChange={(e) => setTitle(e.target.value)} required minLength={1} />
              </label>
              <div className="form-actions">
                <button type="button" className="btn ghost" onClick={() => setShowCreate(false)} disabled={saving}>
                  Cancel
                </button>
                <button type="submit" className="btn primary" disabled={saving}>
                  {saving ? "Creating…" : "Create"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
