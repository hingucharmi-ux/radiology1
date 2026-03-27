import { FileText, RefreshCw } from 'lucide-react'

function formatDate(value) {
  if (!value) {
    return 'Unknown date'
  }

  return new Date(value).toLocaleString()
}

function Sidebar({ reports, selectedReportId, onSelectReport, onRefresh, isLoading, error }) {
  return (
    <aside className="panel sidebar-panel">
      <div className="panel-heading sidebar-heading">
        <div>
          <p className="panel-kicker">Past Reports</p>
          <h2>Recent studies</h2>
        </div>
        <button type="button" className="icon-button" onClick={onRefresh} disabled={isLoading}>
          <RefreshCw size={16} className={isLoading ? 'spin' : ''} />
        </button>
      </div>

      {error ? <p className="panel-error">{error}</p> : null}

      <div className="sidebar-list">
        {reports.length ? (
          reports.map((report) => (
            <button
              key={report.id}
              type="button"
              className={`report-list-item ${selectedReportId === report.id ? 'active' : ''}`}
              onClick={() => onSelectReport(report.id)}
            >
              <div className="report-list-icon">
                <FileText size={16} />
              </div>
              <div className="report-list-copy">
                <strong>{report.title}</strong>
                <span>{report.status}</span>
                <small>{formatDate(report.updated_at)}</small>
              </div>
            </button>
          ))
        ) : (
          <div className="sidebar-empty">
            {isLoading ? 'Loading reports...' : 'No reports found for this account yet.'}
          </div>
        )}
      </div>
    </aside>
  )
}

export default Sidebar
