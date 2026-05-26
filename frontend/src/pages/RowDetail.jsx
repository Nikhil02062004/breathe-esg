import { useState, useEffect } from "react";
import { apiRequest, navigate } from "../App";

const STATUS_COLORS = {
  PENDING: "#64748b", FLAGGED: "#ef4444",
  APPROVED: "#10b981", LOCKED: "#6366f1"
};

function fmt(n, d = 2) {
  if (n == null) return "—";
  return Number(n).toLocaleString("en-GB", { maximumFractionDigits: d });
}

export default function RowDetail({ rowId }) {
  const [row, setRow] = useState(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [editedCo2e, setEditedCo2e] = useState("");
  const [editedNote, setEditedNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [actionMsg, setActionMsg] = useState("");

  const fetchRow = async () => {
    const r = await apiRequest(`/api/activity/rows/${rowId}/`);
    if (r.ok) {
      const data = await r.json();
      setRow(data);
      setEditedCo2e(String(data.co2e_kg));
      setEditedNote(data.analyst_note || "");
    }
    setLoading(false);
  };

  useEffect(() => { fetchRow(); }, [rowId]);

  const handleApprove = async () => {
    setSaving(true);
    const r = await apiRequest(`/api/activity/rows/${rowId}/approve/`, {
      method: "POST", body: JSON.stringify({ note: editedNote })
    });
    if (r.ok) { setActionMsg("Approved ✓"); fetchRow(); }
    setSaving(false);
  };

  const handleFlag = async () => {
    const reason = window.prompt("Reason for flagging:");
    if (!reason) return;
    setSaving(true);
    const r = await apiRequest(`/api/activity/rows/${rowId}/flag/`, {
      method: "POST", body: JSON.stringify({ reason })
    });
    if (r.ok) { setActionMsg("Flagged ⚑"); fetchRow(); }
    setSaving(false);
  };

  const handleSaveEdit = async () => {
    setSaving(true);
    const body = {};
    if (editedCo2e !== String(row.co2e_kg)) body.co2e_kg = editedCo2e;
    if (editedNote !== row.analyst_note) body.analyst_note = editedNote;
    const r = await apiRequest(`/api/activity/rows/${rowId}/`, {
      method: "PATCH", body: JSON.stringify(body)
    });
    if (r.ok) {
      setEditing(false);
      setActionMsg("Saved ✎");
      fetchRow();
    }
    setSaving(false);
  };

  if (loading) return <div className="row-detail-loading">Loading row…</div>;
  if (!row) return <div className="row-detail-loading">Row not found.</div>;

  const locked = row.status === "LOCKED";

  return (
    <div className="row-detail">
      <button className="back-btn" onClick={() => navigate("#/")}>← Back to Dashboard</button>

      <div className="detail-header">
        <div className="detail-title-group">
          <h1 className="detail-title">{row.description || "Activity Row"}</h1>
          <div className="detail-meta">
            <span className="source-badge">{row.source_type}</span>
            <span>Scope {row.scope}</span>
            <span>{row.category_display}</span>
          </div>
        </div>
        <span className="status-chip large" style={{ background: STATUS_COLORS[row.status] + "22", color: STATUS_COLORS[row.status] }}>
          {row.status}
        </span>
      </div>

      {actionMsg && <div className="action-toast">{actionMsg}</div>}

      {row.status === "FLAGGED" && row.flagged_reason && (
        <div className="flag-banner">
          <strong>⚑ Flagged:</strong> {row.flagged_reason}
        </div>
      )}

      {/* Key metrics */}
      <div className="detail-cards">
        <div className="detail-card">
          <div className="dc-label">Activity</div>
          <div className="dc-value">{fmt(row.activity_value)} {row.activity_unit}</div>
        </div>
        <div className="detail-card detail-card-co2e">
          <div className="dc-label">CO₂e</div>
          <div className="dc-value">
            {editing ? (
              <input
                className="co2e-input"
                type="number"
                step="0.01"
                value={editedCo2e}
                onChange={e => setEditedCo2e(e.target.value)}
              />
            ) : (
              <>{fmt(row.co2e_kg)} kg {row.is_edited && <span className="edited-badge">✎ edited</span>}</>
            )}
          </div>
          {row.original_co2e_kg && (
            <div className="dc-sub">Originally: {fmt(row.original_co2e_kg)} kg</div>
          )}
        </div>
        <div className="detail-card">
          <div className="dc-label">Emission Factor</div>
          <div className="dc-value">{fmt(row.emission_factor, 4)}</div>
          <div className="dc-sub">{row.emission_factor_source}</div>
        </div>
        <div className="detail-card">
          <div className="dc-label">Period</div>
          <div className="dc-value">{row.period_start}</div>
          {row.period_end !== row.period_start && <div className="dc-sub">→ {row.period_end}</div>}
        </div>
      </div>

      {/* Analyst note */}
      <div className="detail-section">
        <div className="section-label">Analyst Note</div>
        {editing ? (
          <textarea
            className="note-textarea"
            value={editedNote}
            onChange={e => setEditedNote(e.target.value)}
            placeholder="Add a note for the audit trail…"
            rows={3}
          />
        ) : (
          <div className="note-display">{row.analyst_note || <em>No note</em>}</div>
        )}
        {row.approved_by_name && (
          <div className="approved-by">Approved by {row.approved_by_name} on {new Date(row.approved_at).toLocaleString()}</div>
        )}
      </div>

      {/* Action buttons */}
      {!locked && (
        <div className="detail-actions">
          {editing ? (
            <>
              <button className="btn-save" onClick={handleSaveEdit} disabled={saving}>
                {saving ? "Saving…" : "Save Changes"}
              </button>
              <button className="btn-cancel" onClick={() => setEditing(false)}>Cancel</button>
            </>
          ) : (
            <>
              {row.status !== "APPROVED" && (
                <button className="btn-primary" onClick={handleApprove} disabled={saving}>
                  ✓ Approve
                </button>
              )}
              <button className="btn-flag-large" onClick={handleFlag} disabled={saving}>⚑ Flag</button>
              <button className="btn-edit" onClick={() => setEditing(true)}>✎ Edit CO₂e / Note</button>
            </>
          )}
        </div>
      )}

      {/* Raw data */}
      <div className="detail-section">
        <div className="section-label">Raw Source Data</div>
        <div className="raw-data">
          <table className="raw-table">
            <tbody>
              {Object.entries(row.raw_data || {}).map(([k, v]) => (
                <tr key={k}>
                  <td className="raw-key">{k}</td>
                  <td className="raw-val">{String(v)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="source-id">Source row ID: <code>{row.source_row_id}</code></div>
      </div>

      {/* Audit log */}
      <div className="detail-section">
        <div className="section-label">Audit Trail</div>
        {row.audit_logs && row.audit_logs.length > 0 ? (
          <div className="audit-log">
            {row.audit_logs.map(log => (
              <div key={log.id} className="audit-entry">
                <span className="audit-action">{log.action}</span>
                <span className="audit-user">by {log.username}</span>
                <span className="audit-time">{new Date(log.timestamp).toLocaleString()}</span>
                {log.note && <span className="audit-note">"{log.note}"</span>}
              </div>
            ))}
          </div>
        ) : (
          <div className="audit-empty">No analyst actions yet.</div>
        )}
      </div>
    </div>
  );
}
