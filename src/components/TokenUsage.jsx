import { BarChart3 } from 'lucide-react';

function TokenUsage({ tokenUsage }) {
  if (!tokenUsage) return null;

  const {
    total_tokens = 0,
    input_tokens = 0,
    output_tokens = 0,
    actual_total_tokens = 0,
    estimated_total_tokens = 0,
    turns = [],
  } = tokenUsage;

  const hasEstimated = estimated_total_tokens > 0;
  const hasActual = actual_total_tokens > 0;

  return (
    <div className="token-usage-section">
      <div className="panel token-panel">
        <div className="panel-heading">
          <div>
            <h3>Token Usage</h3>
            <p>LLM token consumption for this negotiation</p>
          </div>
          <BarChart3 size={20} />
        </div>

        <div className="token-summary-grid">
          <div className="token-stat">
            <span className="token-label">Total Tokens</span>
            <strong className="token-value">{total_tokens.toLocaleString()}</strong>
          </div>
          <div className="token-stat">
            <span className="token-label">Input Tokens</span>
            <strong className="token-value">{input_tokens.toLocaleString()}</strong>
          </div>
          <div className="token-stat">
            <span className="token-label">Output Tokens</span>
            <strong className="token-value">{output_tokens.toLocaleString()}</strong>
          </div>
        </div>

        <div className="token-accuracy-note">
          {hasActual && hasEstimated && (
            <p className="token-mixed">
              ⚠️ Mixed data: {actual_total_tokens.toLocaleString()} actual + {estimated_total_tokens.toLocaleString()} estimated tokens.
              Estimated values are approximate (based on text length).
            </p>
          )}
          {hasActual && !hasEstimated && (
            <p className="token-actual">✅ All token counts are from actual API usage metadata.</p>
          )}
          {!hasActual && hasEstimated && (
            <p className="token-estimated">⚠️ All token counts are estimated (API metadata unavailable). These are approximate values.</p>
          )}
        </div>

        {turns.length > 0 && (
          <div className="token-turns">
            <h4>Turn-wise Breakdown</h4>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Turn</th>
                    <th>Call Type</th>
                    <th>Input</th>
                    <th>Output</th>
                    <th>Total</th>
                    <th>Source</th>
                  </tr>
                </thead>
                <tbody>
                  {turns.map((t, idx) => (
                    <tr key={idx}>
                      <td>{t.turn}</td>
                      <td>{t.call_type}</td>
                      <td>{t.input_tokens.toLocaleString()}</td>
                      <td>{t.output_tokens.toLocaleString()}</td>
                      <td>{t.total_tokens.toLocaleString()}</td>
                      <td>
                        <span className={t.is_estimated ? 'token-badge estimated' : 'token-badge actual'}>
                          {t.is_estimated ? 'Estimated' : 'Actual'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default TokenUsage;
