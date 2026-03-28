import type { TemplateField } from "../api/types";

export type EditableFieldRow = TemplateField & { clientId: string };

function newRow(partial: Partial<TemplateField> = {}): EditableFieldRow {
  return {
    clientId: crypto.randomUUID(),
    name: partial.name ?? "",
    type: partial.type ?? "text",
    required: partial.required ?? false,
  };
}

export function rowsFromStructure(structure: unknown, normalize: (s: unknown) => TemplateField[]): EditableFieldRow[] {
  const list = normalize(structure);
  if (list.length === 0) {
    return [newRow({ name: "finding", type: "text", required: true }), newRow({ name: "impression", type: "text", required: false })];
  }
  return list.map((f) => newRow(f));
}

export function rowsToStructure(rows: EditableFieldRow[]): { name: string; type: string; required: boolean }[] {
  return rows
    .map((r) => ({
      name: r.name.trim(),
      type: r.type.trim() || "text",
      required: Boolean(r.required),
    }))
    .filter((r) => r.name.length > 0);
}

type Props = {
  rows: EditableFieldRow[];
  onChange: (rows: EditableFieldRow[]) => void;
};

export function TemplateStructureEditor({ rows, onChange }: Props) {
  function updateRow(clientId: string, patch: Partial<TemplateField>) {
    onChange(rows.map((r) => (r.clientId === clientId ? { ...r, ...patch } : r)));
  }

  function removeRow(clientId: string) {
    if (rows.length <= 1) return;
    onChange(rows.filter((r) => r.clientId !== clientId));
  }

  function addRow() {
    onChange([...rows, newRow({ name: "", type: "text", required: false })]);
  }

  return (
    <div className="template-structure-editor">
      <div className="template-notepad" role="note">
        <p className="template-notepad-title">What is a template?</p>
        <p className="template-notepad-body">
          A template defines the sections of your radiology report. Each <strong>field</strong> is one part of the report
          (for example the main findings and the impression). When you dictate or use AI to populate, the app fills these
          sections for you.
        </p>
        <p className="template-notepad-title">Report fields</p>
        <p className="template-notepad-body">
          Add one row per section. Give each field a short <strong>name</strong> (no spaces is best, e.g.{" "}
          <em>finding</em>, <em>impression</em>). Mark a field as <strong>required</strong> if it must always be filled
          in. You can add, edit, or remove rows anytime.
        </p>
      </div>

      <div className="template-field-list">
        {rows.map((row, index) => (
          <div key={row.clientId} className="template-field-card">
            <div className="template-field-card-head">
              <span className="template-field-number">Field {index + 1}</span>
              <button
                type="button"
                className="btn small danger"
                onClick={() => removeRow(row.clientId)}
                disabled={rows.length <= 1}
                title={rows.length <= 1 ? "Keep at least one field" : "Remove this field"}
              >
                Remove
              </button>
            </div>
            <label>
              Section name
              <input
                value={row.name}
                onChange={(e) => updateRow(row.clientId, { name: e.target.value })}
                placeholder="e.g. finding, impression, technique"
                autoComplete="off"
              />
            </label>
            <div className="template-field-inline">
              <label>
                Type
                <select value={row.type} onChange={(e) => updateRow(row.clientId, { type: e.target.value })}>
                  <option value="text">Text</option>
                </select>
              </label>
              <label className="checkbox template-field-required">
                <input
                  type="checkbox"
                  checked={row.required}
                  onChange={(e) => updateRow(row.clientId, { required: e.target.checked })}
                />
                Required
              </label>
            </div>
          </div>
        ))}
      </div>

      <button type="button" className="btn secondary template-add-field" onClick={addRow}>
        + Add field
      </button>
    </div>
  );
}
