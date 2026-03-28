import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiFetch, parseError } from "../api/client";
import type { Template } from "../api/types";
import {
  TemplateStructureEditor,
  rowsFromStructure,
  rowsToStructure,
  type EditableFieldRow,
} from "../components/TemplateStructureEditor";
import { normalizeStructure } from "../utils/templateStructure";

export function TemplatesPage() {
  const [items, setItems] = useState<Template[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [modal, setModal] = useState<"create" | "edit" | null>(null);
  const [editing, setEditing] = useState<Template | null>(null);
  const [name, setName] = useState("");
  const [fieldRows, setFieldRows] = useState<EditableFieldRow[]>(() => rowsFromStructure([], normalizeStructure));
  const [active, setActive] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setErr(null);
    const res = await apiFetch("/api/templates?active_only=false");
    if (!res.ok) {
      setErr(await parseError(res));
      setLoading(false);
      return;
    }
    setItems((await res.json()) as Template[]);
    setLoading(false);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function openCreate() {
    setEditing(null);
    setName("");
    setFieldRows(rowsFromStructure([], normalizeStructure));
    setActive(true);
    setModal("create");
  }

  function openEdit(t: Template) {
    setEditing(t);
    setName(t.name);
    setFieldRows(rowsFromStructure(t.structure, normalizeStructure));
    setActive(t.is_active);
    setModal("edit");
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const structure = rowsToStructure(fieldRows);
    if (structure.length === 0) {
      setErr("Add at least one field and give it a section name.");
      return;
    }
    const names = structure.map((f) => f.name.toLowerCase());
    if (new Set(names).size !== names.length) {
      setErr("Each section name must be unique.");
      return;
    }
    setSaving(true);
    setErr(null);
    try {
      if (modal === "create") {
        const res = await apiFetch("/api/templates", {
          method: "POST",
          body: JSON.stringify({ name, structure, is_active: active }),
        });
        if (!res.ok) throw new Error(await parseError(res));
      } else if (editing) {
        const res = await apiFetch(`/api/templates/${editing.id}`, {
          method: "PUT",
          body: JSON.stringify({ name, structure, is_active: active }),
        });
        if (!res.ok) throw new Error(await parseError(res));
      }
      setModal(null);
      await load();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function remove(t: Template) {
    if (!confirm(`Delete template "${t.name}"?`)) return;
    const res = await apiFetch(`/api/templates/${t.id}`, { method: "DELETE" });
    if (!res.ok) {
      setErr(await parseError(res));
      return;
    }
    await load();
  }

  if (loading) {
    return <p className="muted">Loading templates…</p>;
  }

  return (
    <div className="page">
      <div className="page-head">
        <h1>Templates</h1>
        <button type="button" className="btn primary" onClick={openCreate}>
          New template
        </button>
      </div>
      {err && <div className="banner error">{err}</div>}
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Active</th>
              <th>Updated</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={4} className="muted">
                  No templates yet. Create one to use in reports.
                </td>
              </tr>
            ) : (
              items.map((t) => (
                <tr key={t.id}>
                  <td>{t.name}</td>
                  <td>{t.is_active ? "Yes" : "No"}</td>
                  <td>{new Date(t.updated_at).toLocaleString()}</td>
                  <td className="actions">
                    <button type="button" className="btn small" onClick={() => openEdit(t)}>
                      Edit
                    </button>
                    <button type="button" className="btn small danger" onClick={() => void remove(t)}>
                      Delete
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {modal && (
        <div className="modal-backdrop" role="presentation" onClick={() => !saving && setModal(null)}>
          <div className="modal modal-wide template-modal" role="dialog" onClick={(e) => e.stopPropagation()}>
            <h2>{modal === "create" ? "New template" : "Edit template"}</h2>
            <form onSubmit={onSubmit} className="form">
              <label>
                Template name
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. CT Chest — Standard"
                  required
                />
              </label>

              <div className="form-section-label">Report structure</div>
              <TemplateStructureEditor rows={fieldRows} onChange={setFieldRows} />

              <label className="checkbox">
                <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} />
                Active
              </label>
              <div className="form-actions">
                <button type="button" className="btn ghost" onClick={() => setModal(null)} disabled={saving}>
                  Cancel
                </button>
                <button type="submit" className="btn primary" disabled={saving}>
                  {saving ? "Saving…" : "Save"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
