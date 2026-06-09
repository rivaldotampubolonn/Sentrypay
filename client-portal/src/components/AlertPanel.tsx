import { FraudAlert } from "../hooks/useNexusSocket";

interface AlertPanelProps {
  alerts: FraudAlert[];
}

export const AlertPanel = ({ alerts }: AlertPanelProps): JSX.Element => {
  return (
    <section className="rounded-xl border border-alert-700/30 bg-slate-950/50 p-5 backdrop-blur-sm">
      <h2 className="font-heading text-xl text-red-200">Live Fraud Alerts</h2>
      <p className="mt-1 text-sm text-slate-300">Real-time suspicious transaction detections from the gateway.</p>

      <div className="mt-4 space-y-3">
        {alerts.length === 0 ? (
          <p className="rounded-lg border border-slate-700 bg-slate-900/70 p-4 text-sm text-slate-400">
            No active fraud alerts.
          </p>
        ) : (
          alerts.map((alert) => (
            <article
              key={alert.transactionId}
              className="rounded-lg border border-alert-500/40 bg-alert-700/20 p-4 animate-pulseSoft"
            >
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-red-100">{alert.merchant}</h3>
                <span className="text-sm text-red-200">Risk {(alert.fraudProbability * 100).toFixed(1)}%</span>
              </div>
              <p className="mt-2 text-sm text-red-100/90">Transaction: {alert.transactionId}</p>
              <p className="mt-1 text-sm text-red-100/90">Amount: ${alert.amount.toFixed(2)}</p>
              <p className="mt-1 text-xs uppercase tracking-wide text-red-200/90">
                {alert.riskReasons.join(" | ")}
              </p>
            </article>
          ))
        )}
      </div>
    </section>
  );
};
