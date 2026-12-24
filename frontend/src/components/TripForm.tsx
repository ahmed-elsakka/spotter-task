import { useEffect, useState } from "react";
import { defaultDeparture } from "../lib/format";
import type { useEndpoints } from "../lib/useEndpoints";
import type { Endpoint, TripRequest } from "../types";
import { PlaceInput } from "./PlaceInput";

const INTERVALS = [10, 25, 50];
const ENDPOINTS: { key: Endpoint; label: string }[] = [
  { key: "origin", label: "Origin" },
  { key: "destination", label: "Destination" },
];

interface Props {
  endpoints: ReturnType<typeof useEndpoints>;
  onSubmit: (trip: TripRequest) => void;
  loading: boolean;
}

export function TripForm({ endpoints, onSubmit, loading }: Props) {
  const { places, setPlace, picking, setPicking, status } = endpoints;
  const { origin, destination } = places;
  const [departure, setDeparture] = useState(defaultDeparture);
  const [load, setLoad] = useState("42000");
  const [interval, setIntervalMiles] = useState(25);
  const [problem, setProblem] = useState("");
  const slow = useSlow(loading);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!origin || !destination) {
      setProblem(`Choose the ${origin ? "destination" : "origin"} from the suggestions or on the map.`);
      return;
    }
    // The country decides the size of truck to route.
    if (origin.country === undefined || destination.country === undefined) {
      setProblem("Still finding the address you picked. Try again in a moment.");
      return;
    }
    setProblem("");
    onSubmit({ origin, destination, departure, load_lb: Number(load), interval_miles: interval });
  }

  return (
    <form className="trip" onSubmit={submit}>
      {ENDPOINTS.map(({ key, label }) => (
        <PlaceInput
          key={key}
          label={label}
          value={places[key]}
          onChange={(place) => setPlace(key, place)}
          picking={picking === key}
          onTogglePicking={() => setPicking(picking === key ? null : key)}
          pickStatus={status[key]}
        />
      ))}
      <div className="field">
        <label htmlFor="departure">Departure (origin time)</label>
        <input
          id="departure"
          type="datetime-local"
          required
          value={departure}
          onChange={(event) => setDeparture(event.target.value)}
        />
      </div>
      <div className="field">
        <label htmlFor="load">Load weight (lb)</label>
        <input
          id="load"
          type="number"
          inputMode="numeric"
          required
          min={0}
          max={80000}
          step={1}
          value={load}
          onChange={(event) => setLoad(event.target.value)}
        />
      </div>
      <fieldset className="field interval">
        <legend>Check weather every</legend>
        <div className="segmented">
          {INTERVALS.map((option) => (
            <label key={option}>
              <input
                type="radio"
                name="interval"
                checked={interval === option}
                onChange={() => setIntervalMiles(option)}
              />
              <span>{option} mi</span>
            </label>
          ))}
        </div>
      </fieldset>
      <button className="primary" disabled={loading}>
        {loading ? "Checking routes…" : "Compare routes"}
      </button>
      <p className="form-status" role="status">
        {problem || (slow && "Still working. The server may be waking up, which can take a minute.")}
      </p>
    </form>
  );
}

function useSlow(active: boolean, delay = 8000) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!active) return;
    const timer = setTimeout(() => setSlow(true), delay);
    return () => {
      clearTimeout(timer);
      setSlow(false);
    };
  }, [active, delay]);
  return slow;
}
