import { useEffect, useId, useRef, useState } from "react";
import { searchPlaces } from "../lib/api";
import type { Place } from "../types";

interface Props {
  label: string;
  value: Place | null;
  onChange: (place: Place | null) => void;
}

/** A combobox: typing searches, and only a chosen suggestion counts as a value. */
export function PlaceInput({ label, value, onChange }: Props) {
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
        setStatus(found.length ? "" : "No US places match. Try a city and state.");
      } catch (error) {
        if (!controller.signal.aborted) setStatus((error as Error).message);
      }
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text]);

  function choose(place: Place) {
    typed.current = false;
    setText(place.label);
    setOptions([]);
    setOpen(false);
    setStatus("");
    onChange(place);
  }

  function onKeyDown(event: React.KeyboardEvent) {
    if (!open || !options.length) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActive((active + step + options.length) % options.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      choose(options[active]);
    } else if (event.key === "Escape") {
      setOpen(false);
    }
  }

  const expanded = open && options.length > 0;
  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        role="combobox"
        aria-expanded={expanded}
        aria-controls={`${id}-list`}
        aria-activedescendant={expanded ? `${id}-${active}` : undefined}
        aria-autocomplete="list"
        autoComplete="off"
        placeholder="City, address or ZIP"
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
          if (!value && options.length) choose(options[active]);
        }}
        onKeyDown={onKeyDown}
      />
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
                choose(place);
              }}
            >
              {place.label}
            </li>
          ))}
        </ul>
      )}
      <p className="field-status" role="status">
        {status}
      </p>
    </div>
  );
}
