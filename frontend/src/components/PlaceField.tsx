import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { suggestPlaces } from "../api/client";
import { COUNTRIES } from "../countries";
import type { PlaceSuggestion } from "../types/trip";

type PlaceFieldProps = {
  label: string;
  name: string;
  country: string;
  value: string;
  placeholder: string;
  error?: string;
  disabled: boolean;
  onCountryChange: (country: string) => void;
  onValueChange: (value: string) => void;
};

export default function PlaceField({
  label,
  name,
  country,
  value,
  placeholder,
  error,
  disabled,
  onCountryChange,
  onValueChange,
}: PlaceFieldProps) {
  const listId = useId();
  const [open, setOpen] = useState(false);
  const [suggestions, setSuggestions] = useState<PlaceSuggestion[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const lockedValue = useRef<string | null>(null);

  useEffect(() => {
    const query = value.trim();
    if (lockedValue.current === query) {
      return;
    }
    lockedValue.current = null;

    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      if (query.length < 2) {
        setSuggestions([]);
        setOpen(false);
        return;
      }
      suggestPlaces(query, country, controller.signal)
        .then((places) => {
          if (places.some((place) => place.label === query)) {
            lockedValue.current = query;
            setSuggestions([]);
            setOpen(false);
            return;
          }
          setSuggestions(places);
          setActiveIndex(0);
          setOpen(places.length > 0);
        })
        .catch((caught: unknown) => {
          if (caught instanceof DOMException && caught.name === "AbortError") {
            return;
          }
          setSuggestions([]);
        });
    }, 280);

    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [value, country]);

  useEffect(() => {
    function handlePointer(event: MouseEvent) {
      if (!wrapRef.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handlePointer);
    return () => document.removeEventListener("mousedown", handlePointer);
  }, []);

  function choose(place: PlaceSuggestion) {
    lockedValue.current = place.label;
    onValueChange(place.label);
    setSuggestions([]);
    setOpen(false);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (!open || suggestions.length === 0) {
      return;
    }
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((current) => (current + 1) % suggestions.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((current) =>
        current === 0 ? suggestions.length - 1 : current - 1,
      );
    } else if (event.key === "Enter") {
      event.preventDefault();
      const place = suggestions[activeIndex];
      if (place) {
        choose(place);
      }
    } else if (event.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div className="place-field" ref={wrapRef}>
      <span className="field-label">{label}</span>
      <div className="place-row">
        <label className="sr-only" htmlFor={`${name}-country`}>
          {label} country
        </label>
        <select
          id={`${name}-country`}
          name={`${name}-country`}
          value={country}
          disabled={disabled}
          onChange={(event) => onCountryChange(event.target.value)}
        >
          {COUNTRIES.map((item) => (
            <option key={item.code || "any"} value={item.code}>
              {item.name}
            </option>
          ))}
        </select>
        <label className="sr-only" htmlFor={`${name}-query`}>
          {label}
        </label>
        <input
          id={`${name}-query`}
          name={name}
          autoComplete="off"
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={
            open && suggestions[activeIndex]
              ? `${listId}-${activeIndex}`
              : undefined
          }
          placeholder={placeholder}
          value={value}
          disabled={disabled}
          aria-invalid={Boolean(error)}
          onFocus={() => setOpen(suggestions.length > 0)}
          onChange={(event) => onValueChange(event.target.value)}
          onKeyDown={handleKeyDown}
        />
      </div>
      {open && suggestions.length > 0 ? (
        <ul className="suggest-list" id={listId} role="listbox">
          {suggestions.map((place, index) => (
            <li key={`${place.label}-${place.lat}-${place.lon}`}>
              <button
                type="button"
                id={`${listId}-${index}`}
                role="option"
                aria-selected={index === activeIndex}
                className={index === activeIndex ? "is-active" : undefined}
                onMouseEnter={() => setActiveIndex(index)}
                onClick={() => choose(place)}
              >
                {place.label}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {error ? <span className="field-error">{error}</span> : null}
    </div>
  );
}
