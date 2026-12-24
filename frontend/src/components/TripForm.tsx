import { useEffect, useState } from "react";
import { defaultDeparture } from "../lib/format";
import type { Place, TripRequest } from "../types";
import { PlaceInput } from "./PlaceInput";

const INTERVALS = [10, 25, 50];
const CHICAGO: Place = { label: "Chicago, IL", lat: 41.87819, lon: -87.62979 };
const DENVER: Place = { label: "Denver, CO", lat: 39.73924, lon: -104.99025 };

interface Props {
  onSubmit: (trip: TripRequest) => void;
  loading: boolean;
}

export function TripForm({ onSubmit, loading }: Props) {
  const [origin, setOrigin] = useState<Place | null>(CHICAGO);
  const [destination, setDestination] = useState<Place | null>(DENVER);
  const [departure, setDeparture] = useState(defaultDeparture);
  const [load, setLoad] = useState("42000");
  const [interval, setIntervalMiles] = useState(25);
  const [problem, setProblem] = useState("");
  const slow = useSlow(loading);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!origin || !destination) {
      setProblem(`Choose the ${origin ? "destination" : "origin"} from the list of suggestions.`);
      return;
    }
    setProblem("");
    onSubmit({ origin, destination, departure, load_lb: Number(load), interval_miles: interval });
  }

  return (
    <form className="trip" onSubmit={submit}>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
      <PlaceInput label="Destination" value={destination} onChange={setDestination} />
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
