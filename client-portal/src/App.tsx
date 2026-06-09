import { AlertPanel } from "./components/AlertPanel";
import { useNexusSocket } from "./hooks/useNexusSocket";

const App = (): JSX.Element => {
  const { connected, alerts, accepted, faceEvents } = useNexusSocket();

  return (
    <main className="min-h-screen bg-grid">
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-8">
        <header className="mb-8 rounded-2xl border border-nexus-200/30 bg-slate-950/60 p-6 shadow-2xl backdrop-blur-sm">
          <p className="text-xs uppercase tracking-[0.2em] text-nexus-200">SentryPay-Nexus Ecosystem</p>
          <h1 className="mt-2 font-heading text-3xl text-white sm:text-4xl">Real-Time Fraud Defense Command Center</h1>
          <div className="mt-4 flex items-center gap-3 text-sm">
            <span className={`inline-block h-2.5 w-2.5 rounded-full ${connected ? "bg-emerald-400" : "bg-red-400"}`} />
            <span className="text-slate-200">{connected ? "Socket Connected" : "Socket Disconnected"}</span>
          </div>
        </header>

        <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
          <AlertPanel alerts={alerts} />

          <div className="space-y-6">
            <section className="rounded-xl border border-nexus-700/30 bg-slate-950/50 p-5 backdrop-blur-sm">
              <h2 className="font-heading text-xl text-sky-100">Accepted Transactions</h2>
              <p className="mt-1 text-sm text-slate-300">Latest clean transactions approved by the inference engine.</p>
              <ul className="mt-4 space-y-2 text-sm text-slate-200">
                {accepted.length === 0 ? (
                  <li className="rounded-lg border border-slate-700 bg-slate-900/70 p-3 text-slate-400">No accepted transactions yet.</li>
                ) : (
                  accepted.map((txId) => (
                    <li key={txId} className="rounded-lg border border-slate-700 bg-slate-900/70 p-3">
                      {txId}
                    </li>
                  ))
                )}
              </ul>
            </section>

            <section className="rounded-xl border border-emerald-700/30 bg-slate-950/50 p-5 backdrop-blur-sm">
              <h2 className="font-heading text-xl text-emerald-100">Face Verification Feed</h2>
              <ul className="mt-4 space-y-2 text-sm text-slate-200">
                {faceEvents.length === 0 ? (
                  <li className="rounded-lg border border-slate-700 bg-slate-900/70 p-3 text-slate-400">No face verification events.</li>
                ) : (
                  faceEvents.map((event, index) => (
                    <li key={`${event.timestamp}-${index}`} className="rounded-lg border border-slate-700 bg-slate-900/70 p-3">
                      {event.verified ? "VERIFIED" : "DENIED"} | Score {(event.similarityScore * 100).toFixed(1)}%
                    </li>
                  ))
                )}
              </ul>
            </section>
          </div>
        </div>
      </div>
    </main>
  );
};

export default App;
