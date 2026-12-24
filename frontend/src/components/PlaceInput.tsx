import { useEffect, useId, useRef, useState } from "react";
import { searchPlaces } from "../lib/api";
import type { Place } from "../types";

interface Props {
  label: string;
  value: Place | null;
  onChange: (place: Place | null) => void;
  picking: boolean;
  onTogglePicking: () => void;
  /** Progress or problem with a point picked on the map. */
  pickStatus: string;
}

/** A search box with suggestions, plus a button to pick the place on the map instead. */
export function PlaceInput({ label, value, onChange, picking, onTogglePicking, pickStatus }: Props) {
  const id = useId();
  const [text, setText] = useState(value?.label ?? "");
  const [options, setOptions] = useState<Place[]>([]);
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState("");
  const typed = useRef(false);

  useEffect(() => {
    if (!typed.current || text.trim().length < 2) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const found = await searchPlaces(text.trim(), controller.signal);
        setOptions(found);
        setActive(0);
        setStatus(found.length ? "" : "No places match. Try adding the country.");
      } catch (error) {
        if (!controller.signal.aborted) setStatus((error as Error).message);
      }
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text]);

  // Runs for a chosen suggestion and for a place picked on the map.
  useEffect(() => {
    if (!value) return;
    typed.current = false;
    setText(value.label);
    setOptions([]);
    setOpen(false);
    setStatus("");
  }, [value]);

  // A failed pick clears the value: do not leave its coordinates looking like an accepted place.
  useEffect(() => {
    if (!value && !typed.current) setText("");
  }, [value]);

  function onKeyDown(event: React.KeyboardEvent) {
    if (!open || !options.length) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActive((active + step + options.length) % options.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      onChange(options[active]);
    } else if (event.key === "Escape") {
      setOpen(false);
    }
  }

  const expanded = open && options.length > 0;
  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <div className="place-row">
        <input
          id={id}
          role="combobox"
          aria-expanded={expanded}
          aria-controls={`${id}-list`}
          aria-activedescendant={expanded ? `${id}-${active}` : undefined}
          aria-autocomplete="list"
          autoComplete="off"
          placeholder="Search city, address or postcode"
          required
          value={text}
          onChange={(event) => {
            typed.current = true;
            setText(event.target.value);
            setOptions([]);
            setStatus("");
            setOpen(true);
            onChange(null);
          }}
          onFocus={(event) => {
            setOpen(true);
            event.target.select();
          }}
          onBlur={() => {
            setOpen(false);
            // Leaving the field with a match on screen accepts the highlighted one.
            if (!value && options.length) onChange(options[active]);
          }}
          onKeyDown={onKeyDown}
        />
        <button
          type="button"
          className="pick"
          aria-pressed={picking}
          aria-label={`Pick the ${label.toLowerCase()} on the map`}
          onClick={onTogglePicking}
        >
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <path d="M10 1.5a6 6 0 0 0-6 6c0 4.3 6 11 6 11s6-6.7 6-11a6 6 0 0 0-6-6Zm0 8.3a2.3 2.3 0 1 1 0-4.6 2.3 2.3 0 0 1 0 4.6Z" />
          </svg>
          Map
        </button>
      </div>
      {expanded && (
        <ul id={`${id}-list`} role="listbox" aria-label={label}>
          {options.map((place, index) => (
            <li
              key={`${place.label}${place.lat}${place.lon}`}
              id={`${id}-${index}`}
              role="option"
              aria-selected={index === active}
              onPointerEnter={() => setActive(index)}
              onPointerDown={(event) => {
                event.preventDefault();
                onChange(place);
              }}
            >
              {place.label}
            </li>
          ))}
        </ul>
      )}
      <p className="field-status" role="status">
        {status || pickStatus}
      </p>
    </div>
  );
}
