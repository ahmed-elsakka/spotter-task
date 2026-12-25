import { useCallback, useEffect, useRef, useState } from "react";
import { CheckpointList } from "./components/CheckpointList";
import { MapPanel } from "./components/MapPanel";
import { RecommendationSign } from "./components/RecommendationSign";
import { RouteCard } from "./components/RouteCard";
import { TripForm } from "./components/TripForm";
import { createPlan, fetchCorridor, wakeServer } from "./lib/api";
import { useEndpoints } from "./lib/useEndpoints";
import type { Corridor, Plan, TripRequest } from "./types";

const message = (error: unknown) => (error instanceof Error ? error.message : "Something went wrong.");

export function App() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [corridor, setCorridor] = useState<Corridor | null>(null);
  const [corridorError, setCorridorError] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [focused, setFocused] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const endpoints = useEndpoints();
  const running = useRef<AbortController | null>(null);
  const answer = useRef<HTMLDivElement>(null);

  useEffect(() => {
    wakeServer();
    return () => running.current?.abort();
  }, []);

  const loadCorridor = useCallback(async (from: Plan, signal: AbortSignal) => {
    setCorridorError("");
    try {
      setCorridor(await fetchCorridor(from.routes, signal));
    } catch (problem) {
      if (!signal.aborted) setCorridorError(message(problem));
    }
  }, []);

  async function submit(trip: TripRequest) {
    running.current?.abort();
    const { signal } = (running.current = new AbortController());
    setLoading(true);
    setError("");
    try {
      const next = await createPlan(trip, signal);
      setPlan(next);
      setCorridor(null);
      setFocused(null);
      setSelectedId(next.recommendation.route_id);
      setLoading(false);
      requestAnimationFrame(() => answer.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
      // The routes are usable already, so the heatmap loads after them.
      await loadCorridor(next, signal);
    } catch (problem) {
      if (signal.aborted) return;
      setError(message(problem));
      setLoading(false);
    }
  }

  const select = useCallback((id: string) => {
    setSelectedId(id);
    setFocused(null);
  }, []);

  const selected = plan?.routes.find((route) => route.id === selectedId);

  return (
    <div className="app">
      <aside className="panel">
        <header className="masthead">
          <h1>Weather-Aware Truck Routing</h1>
          <p>Three routes, checked against the forecast for when your truck gets there.</p>
        </header>
        <TripForm endpoints={endpoints} onSubmit={submit} loading={loading} />
        {error && (
          <p className="alert" role="alert">
            {error}
          </p>
        )}
        {plan && selected && (
          <div className="answer" ref={answer} aria-busy={loading}>
            {plan.data_mode === "demo" && (
              <p className="alert alert-demo">
                <strong>Demo data.</strong> These routes and this weather are invented. Do not use them to plan a trip.
              </p>
            )}
            <RecommendationSign plan={plan} />
            {plan.notices.map((notice) => (
              <p className="notice" key={notice}>
                {notice}
              </p>
            ))}
          </div>
        )}
        {plan && selected && (
          <div className="results" aria-busy={loading}>
            <section aria-label="Routes" className="routes">
              {plan.routes.map((route) => (
                <RouteCard
                  key={route.id}
                  route={route}
                  recommended={plan.recommendation.can_travel && route.id === plan.recommendation.route_id}
                  selected={route.id === selectedId}
                  onSelect={select}
                />
              ))}
            </section>
            <CheckpointList route={selected} interval={plan.interval_miles} focused={focused} onFocus={setFocused} />
            <p className="footnote">
              Arrival times are driving time only and leave out required rest breaks. Risk uses sustained wind, with
              gusts shown for reference. Check official alerts before you leave.
            </p>
          </div>
        )}
      </aside>
      <MapPanel
        endpoints={endpoints}
        loading={loading}
        plan={plan}
        corridor={corridor}
        corridorError={corridorError}
        onRetryCorridor={() => plan && running.current && loadCorridor(plan, running.current.signal)}
        selectedId={selectedId}
        onSelect={select}
        focused={focused}
        onFocus={setFocused}
      />
    </div>
  );
}
