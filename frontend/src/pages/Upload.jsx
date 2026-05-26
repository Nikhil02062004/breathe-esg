import { useState, useRef } from "react";
import { apiUpload } from "../App";

const SOURCES = [
  {
    type: "SAP",
    icon: "⚙",
    label: "SAP Fuel & Procurement",
    scope: "Scope 1 — Direct emissions",
    color: "#ef4444",
    description: "IDoc flat file / CSV export from SAP MIGO or ME2M transaction. Expects German or English headers (MENGE, MEINS, BUDAT, WERKS).",
    accepts: ".csv,.txt",
    fields: [],
  },
  {
    type: "UTILITY",
    icon: "⚡",
    label: "Utility Electricity",
    scope: "Scope 2 — Purchased electricity",
    color: "#f59e0b",
    description: "Green Button / utility portal CSV export. Billing periods are prorated to calendar months automatically.",
    accepts: ".csv",
    fields: [
      { name: "country", label: "Country (for grid factor)", type: "select",
        options: ["UK", "US", "IN", "DE", "AU"], default: "UK" }
    ],
  },
  {
    type: "TRAVEL",
    icon: "✈",
    label: "Corporate Travel (Concur)",
    scope: "Scope 3 — Business travel",
    color: "#6366f1",
    description: "Concur Standard Accounting Extract (SAE) CSV. Handles flights, hotels, car rentals. Missing flight distances computed via IATA codes + haversine.",
    accepts: ".csv",
    fields: [],
  },
];

export default function Upload() {
  const [selected, setSelected] = useState(null);
  const [file, setFile] = useState(null);
  const [extraFields, setExtraFields] = useState({});
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const fileRef = useRef();

  const source = SOURCES.find(s => s.type === selected);

  const handleUpload = async () => {
    if (!file || !selected) return;
    setUploading(true);
    setResult(null);
    setError("");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("source_type", selected);
    if (source?.fields) {
      source.fields.forEach(f => {
        fd.append(f.name, extraFields[f.name] || f.default || "");
      });
    }
    try {
      const r = await apiUpload("/api/ingestion/upload/", fd);
      const data = await r.json();
      if (r.ok) setResult(data);
      else setError(data.error || "Upload failed");
    } catch (e) {
      setError("Network error: " + e.message);
    }
    setUploading(false);
  };

  const reset = () => {
    setFile(null);
    setResult(null);
    setError("");
    setExtraFields({});
    if (fileRef.current) fileRef.current.value = "";
  };

  return (
    <div className="upload-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Upload Emissions Data</h1>
          <p className="page-sub">Choose a source type, upload the file, and we'll normalize it automatically</p>
        </div>
      </div>

      {/* Source selector */}
      <div className="source-cards">
        {SOURCES.map(s => (
          <div
            key={s.type}
            className={`source-card ${selected === s.type ? "selected" : ""}`}
            onClick={() => { setSelected(s.type); reset(); }}
            style={selected === s.type ? { borderColor: s.color } : {}}
          >
            <div className="sc-icon" style={{ background: s.color + "18", color: s.color }}>{s.icon}</div>
            <div className="sc-label">{s.label}</div>
            <div className="sc-scope">{s.scope}</div>
          </div>
        ))}
      </div>

      {source && (
        <div className="upload-panel">
          <div className="upload-info">
            <h3>{source.icon} {source.label}</h3>
            <p>{source.description}</p>
          </div>

          {/* Extra fields */}
          {source.fields.map(f => (
            <div key={f.name} className="form-group">
              <label>{f.label}</label>
              {f.type === "select" ? (
                <select
                  value={extraFields[f.name] || f.default}
                  onChange={e => setExtraFields(ef => ({ ...ef, [f.name]: e.target.value }))}
                >
                  {f.options.map(o => <option key={o} value={o}>{o}</option>)}
                </select>
              ) : (
                <input
                  type="text"
                  value={extraFields[f.name] || ""}
                  onChange={e => setExtraFields(ef => ({ ...ef, [f.name]: e.target.value }))}
                />
              )}
            </div>
          ))}

          {/* File drop zone */}
          <div
            className={`drop-zone ${file ? "has-file" : ""}`}
            onClick={() => fileRef.current?.click()}
            onDragOver={e => e.preventDefault()}
            onDrop={e => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) setFile(f); }}
          >
            <input
              ref={fileRef}
              type="file"
              accept={source.accepts}
              style={{ display: "none" }}
              onChange={e => setFile(e.target.files[0])}
            />
            {file ? (
              <div className="file-selected">
                <span className="file-icon">📄</span>
                <span className="file-name">{file.name}</span>
                <span className="file-size">{(file.size / 1024).toFixed(1)} KB</span>
                <button className="remove-file" onClick={e => { e.stopPropagation(); reset(); }}>×</button>
              </div>
            ) : (
              <div className="drop-prompt">
                <div className="drop-icon">⬆</div>
                <div className="drop-text">Drop your {source.accepts} file here, or click to browse</div>
              </div>
            )}
          </div>

          {error && <div className="upload-error">{error}</div>}

          {result && (
            <div className="upload-result">
              <div className={`result-status ${result.status.toLowerCase()}`}>
                {result.status === "COMPLETED" ? "✓" : "⚠"} {result.status}
              </div>
              <div className="result-stats">
                <span><strong>{result.rows_created}</strong> rows created</span>
                <span><strong>{result.rows_skipped}</strong> skipped (duplicates)</span>
                {result.errors > 0 && <span className="result-errors"><strong>{result.errors}</strong> errors</span>}
              </div>
              {result.error_log?.length > 0 && (
                <details className="error-log-details">
                  <summary>View parse errors ({result.error_log.length})</summary>
                  <ul>
                    {result.error_log.map((e, i) => (
                      <li key={i}>Row {e.row}: {e.error}</li>
                    ))}
                  </ul>
                </details>
              )}
              <a href="#/" className="btn-primary" style={{ display: "inline-block", marginTop: 12 }}>
                View in Dashboard →
              </a>
            </div>
          )}

          {!result && (
            <button
              className="btn-primary upload-btn"
              onClick={handleUpload}
              disabled={!file || uploading}
            >
              {uploading ? "Uploading & parsing…" : `Upload ${source.label}`}
            </button>
          )}

          {/* Sample CSV format hint */}
          <details className="format-hint">
            <summary>Expected CSV format for {source.type}</summary>
            <SampleFormat type={source.type} />
          </details>
        </div>
      )}
    </div>
  );
}

function SampleFormat({ type }) {
  const samples = {
    SAP: `BELNR,BUDAT,WERKS,MATNR,MAKTX,MENGE,MEINS
4900001234,20240108,1000,FUEL-001,Diesel Automotive,1500,L
4900001235,20240115,1000,FUEL-001,Diesel Automotive,800,L
4900001236,20240122,1001,FUEL-002,Gasoil Industrial,2100,L`,
    UTILITY: `ACCOUNT_NUMBER,BILL_START_DATE,BILL_END_DATE,CONSUMPTION_KWH,FACILITY_NAME
ACC001,2024-01-01,2024-01-31,18500,London HQ
ACC001,2024-02-15,2024-03-14,17200,London HQ
ACC002,2024-01-01,2024-01-31,9200,Manchester Depot`,
    TRAVEL: `REPORT_ID,EXPENSE_TYPE,TRANSACTION_DATE,AIRPORT_FROM,AIRPORT_TO,TRAVEL_CLASS,DISTANCE,DISTANCE_UNIT,NIGHTS,DEPART_CITY,ARRIVE_CITY,EMPLOYEE_NAME
EXP2024001,AIR,2024-01-10,LHR,JFK,ECONOMY,,,, John Smith
EXP2024002,HOTEL,2024-01-10,,,,,,3,New York,New York,John Smith
EXP2024003,CAR,2024-01-15,,,,,480,KM,,Manchester,Jane Doe`,
  };
  return (
    <pre className="format-pre">{samples[type]}</pre>
  );
}
