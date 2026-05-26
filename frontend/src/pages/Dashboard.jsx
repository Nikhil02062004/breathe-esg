import { useState, useEffect, useCallback } from "react";
import { apiRequest, navigate } from "../App";

const SCOPE_COLORS = { 1: "#ef4444", 2: "#f59e0b", 3: "#6366f1" };
const STATUS_COLORS = {
  PENDING: "#64748b", FLAGGED: "#ef4444",
  APPROVED: "#10b981", LOCKED: "#6366f1"
};
const SOURCE_ICONS = { SAP: "⚙", UTILITY: "⚡", TRAVEL: "✈" };

function fmt(n, decimals = 1) {
  if (n == null) return "—";
  return Number(n).toLocaleString("en-GB", { maximumFractionDigits: decimals });
}

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [rows, setRows] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ status: "", scope: "", source_type: "", search: "" });
  const [actionLoading, setActionLoading] = useState(null);

  const fetchSummary = async () => {
    const r = await apiRequest("/api/activity/summary/");
    if (r.ok) setSummary(await r.json());
  };

  const fetchRows = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams({ page });
    if (filters.status) params.set("status", filters.status);
    if (filters.scope) params.set("scope", filters.scope);
    if (filters.source_type) params.set("source_type", filters.source_type);
    if (filters.search) params.set("search", filters.search);
    const r = await apiRequest(`/api/activity/rows/?${params}`);
    if (r.ok) {
      const data = await r.json();
      setRows(data.results);
      setTotal(data.count);
    }
    setLoading(false);
  }, [page, filters]);

  useEffect(() => { fetchSummary(); }, []);
  useEffect(() => { fetchRows(); }, [fetchRows]);

  const handleApprove = async (id, e) => {
    e.stopPropagation();
    setActionLoading(id + "_approve");
    const r = await apiRequest(`/api/activity/rows/${id}/approve/`, { method: "POST", body: JSON.stringify({}) });
    if (r.ok) { fetchRows(); fetchSummary(); }
    setActionLoading(null);
  };

  const handleFlag = async (id, e) => {
    e.stopPropagation();
    const reason = window.prompt("Reason for flagging this row:");
    if (!reason) return;
    setActionLoading(id + "_flag");
    await apiRequest(`/api/activity/rows/${id}/flag/`, {
      method: "POST", body: JSON.stringify({ reason })
    });
    fetchRows(); fetchSummary();
    setActionLoading(null);
  };

  const updateFilter = (key, val) => {
    setFilters(f => ({ ...f, [key]: val }));
    setPage(1);
  };

  const totalPages = Math.ceil(total / 50);

  return (
    <div className="dashboard">
      {/* Summary Cards */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Emissions Review</h1>
          <p className="page-sub">
            {summary ? `${fmt(summary.pending_count, 0)} pending · ${fmt(summary.flagged_count, 0)} flagged` : "Loading…"}
          </p>
        </div>
        <a href="#/upload" className="btn-primary">Upload Data</a>
      </div>

      {summary && (
        <div className="cards-grid">
          <div className="card card-total">
            <div className="card-label">Total CO₂e</div>
            <div className="card-value">{fmt(summary.total_co2e_tonnes)} t</div>
            <div className="card-sub">tonnes CO₂ equivalent</div>
          </div>
          {summary.by_scope.map(s => (
            <div key={s.scope} className="card" style={{ borderTop: `3px solid ${SCOPE_COLORS[s.scope]}` }}>
              <div className="card-label">Scope {s.scope}</div>
              <div className="card-value">{fmt(s.co2e / 1000)} t</div>
              <div className="card-sub">{fmt(s.count, 0)} rows</div>
            </div>
          ))}
          {summary.by_status.map(s => (
            <div key={s.status} className="card card-status">
              <div className="card-label" style={{ color: STATUS_COLORS[s.status] }}>{s.status}</div>
              <div className="card-value">{fmt(s.count, 0)}</div>
              <div className="card-sub">rows</div>
            </div>
          ))}
        </div>
      )}

      {/* Filters */}
      <div className="filters-bar">
        <input
          className="filter-search"
          placeholder="Search description, location, row ID…"
          value={filters.search}
          onChange={e => updateFilter("search", e.target.value)}
        />
        <select className="filter-select" value={filters.status} onChange={e => updateFilter("status", e.target.value)}>
          <option value="">All statuses</option>
          <option value="PENDING">Pending</option>
          <option value="FLAGGED">Flagged</option>
          <option value="APPROVED">Approved</option>
          <option value="LOCKED">Locked</option>
        </select>
        <select className="filter-select" value={filters.scope} onChange={e => updateFilter("scope", e.target.value)}>
          <option value="">All scopes</option>
          <option value="1">Scope 1</option>
          <option value="2">Scope 2</option>
          <option value="3">Scope 3</option>
        </select>
        <select className="filter-select" value={filters.source_type} onChange={e => updateFilter("source_type", e.target.value)}>
          <option value="">All sources</option>
          <option value="SAP">SAP</option>
          <option value="UTILITY">Utility</option>
          <option value="TRAVEL">Travel</option>
        </select>
        <button className="filter-clear" onClick={() => { setFilters({ status: "", scope: "", source_type: "", search: "" }); setPage(1); }}>
          Clear
        </button>
      </div>

      {/* Table */}
      <div className="table-wrap">
        {loading ? (
          <div className="table-loading">Loading rows…</div>
        ) : rows.length === 0 ? (
          <div className="table-empty">No rows match your filters.</div>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Source</th>
                <th>Scope</th>
                <th>Description</th>
                <th>Period</th>
                <th>Activity</th>
                <th>CO₂e (kg)</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(row => (
                <tr
                  key={row.id}
                  className={`row-status-${row.status.toLowerCase()} ${row.is_edited ? "row-edited" : ""}`}
                  onClick={() => navigate(`#/rows/${row.id}`)}
                  style={{ cursor: "pointer" }}
                >
                  <td>
                    <span className="source-badge">
                      {SOURCE_ICONS[row.source_type]} {row.source_type}
                    </span>
                  </td>
                  <td>
                    <span className="scope-dot" style={{ background: SCOPE_COLORS[row.scope] }} />
                    S{row.scope}
                  </td>
                  <td className="td-desc">
                    <div className="desc-main">{row.description || "—"}</div>
                    <div className="desc-sub">{row.location}</div>
                  </td>
                  <td className="td-period">
                    <div>{row.period_start}</div>
                    {row.period_end !== row.period_start && <div className="period-end">→ {row.period_end}</div>}
                  </td>
                  <td className="td-num">
                    {fmt(row.activity_value)} {row.activity_unit}
                  </td>
                  <td className="td-num td-co2e">
                    {fmt(row.co2e_kg)}
                    {row.is_edited && <span className="edited-badge" title="Analyst-edited">✎</span>}
                  </td>
                  <td>
                    <span className="status-chip" style={{ background: STATUS_COLORS[row.status] + "22", color: STATUS_COLORS[row.status] }}>
                      {row.status}
                    </span>
                    {row.status === "FLAGGED" && row.flagged_reason && (
                      <div className="flag-reason">{row.flagged_reason.slice(0, 60)}…</div>
                    )}
                  </td>
                  <td onClick={e => e.stopPropagation()}>
                    <div className="action-btns">
                      {row.status !== "APPROVED" && row.status !== "LOCKED" && (
                        <button
                          className="btn-approve"
                          onClick={e => handleApprove(row.id, e)}
                          disabled={actionLoading === row.id + "_approve"}
                        >✓</button>
                      )}
                      {row.status !== "LOCKED" && (
                        <button
                          className="btn-flag"
                          onClick={e => handleFlag(row.id, e)}
                          disabled={actionLoading === row.id + "_flag"}
                        >⚑</button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="pagination">
          <button disabled={page === 1} onClick={() => setPage(p => p - 1)}>← Prev</button>
          <span>Page {page} of {totalPages} ({fmt(total, 0)} rows)</span>
          <button disabled={page === totalPages} onClick={() => setPage(p => p + 1)}>Next →</button>
        </div>
      )}
    </div>
  );
}
