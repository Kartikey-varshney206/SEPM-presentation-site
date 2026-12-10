"use client";

import React, { useEffect, useRef, useState } from "react";
import { useMapsLibrary } from "@vis.gl/react-google-maps";
import { MapPin, X } from "lucide-react";
import type { GeoPoint } from "@/types/nammarelay";

interface Props {
  label: string;
  placeholder: string;
  value: string;
  onChangeText: (text: string) => void;
  onSelectPoint: (point: GeoPoint | null) => void;
  dotColorClass?: string;
}

interface SuggestionItem {
  id: string;
  label: string;
  prediction: google.maps.places.PlacePrediction;
}

const BENGALURU_BIAS = {
  center: { lat: 12.9716, lng: 77.5946 },
  radius: 38000,
};

/**
 * Modern Places API (New) autocomplete input using AutocompleteSuggestion + AutocompleteSessionToken.
 * Debounced (>=300ms), deduplicated, and halts cleanly on API errors without automatic retries.
 */
export function PlacesAutocompleteInput({
  label,
  placeholder,
  value,
  onChangeText,
  onSelectPoint,
  dotColorClass = "bg-steel",
}: Props) {
  const placesLib = useMapsLibrary("places");
  const [suggestions, setSuggestions] = useState<SuggestionItem[]>([]);
  const [open, setOpen] = useState(false);

  const sessionTokenRef = useRef<google.maps.places.AutocompleteSessionToken | null>(null);
  const lastQueryRef = useRef<string>("");
  const latchedFailureRef = useRef<boolean>(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  useEffect(() => {
    const trimmed = value.trim();
    if (!placesLib || !trimmed || trimmed.length < 2 || latchedFailureRef.current) {
      setSuggestions([]);
      return;
    }
    if (trimmed === lastQueryRef.current) {
      return;
    }

    const timer = window.setTimeout(async () => {
      try {
        if (!sessionTokenRef.current) {
          sessionTokenRef.current = new placesLib.AutocompleteSessionToken();
        }
        lastQueryRef.current = trimmed;
        const { suggestions: raw } =
          await placesLib.AutocompleteSuggestion.fetchAutocompleteSuggestions({
            input: trimmed,
            sessionToken: sessionTokenRef.current,
            locationBias: BENGALURU_BIAS,
            includedRegionCodes: ["IN"],
          });

        const mapped: SuggestionItem[] = (raw || [])
          .filter((item) => item.placePrediction)
          .slice(0, 5)
          .map((item, idx) => {
            const pred = item.placePrediction!;
            return {
              id: pred.placeId || `pred-${idx}`,
              label: pred.text?.toString() || "",
              prediction: pred,
            };
          });
        setSuggestions(mapped);
        setOpen(mapped.length > 0);
      } catch {
        // Halt cleanly without retry loops per Google Maps Platform guardrails
        latchedFailureRef.current = true;
        setSuggestions([]);
      }
    }, 320);

    return () => window.clearTimeout(timer);
  }, [placesLib, value]);

  const handleChoose = async (item: SuggestionItem) => {
    setOpen(false);
    setSuggestions([]);
    lastQueryRef.current = item.label;
    onChangeText(item.label);

    try {
      const place = item.prediction.toPlace();
      await place.fetchFields({
        fields: ["displayName", "formattedAddress", "location", "id"],
      });
      sessionTokenRef.current = null;
      if (place.location) {
        onSelectPoint({
          lat: place.location.lat(),
          lng: place.location.lng(),
          name: place.displayName || item.label,
          address: place.formattedAddress || item.label,
          place_id: place.id || null,
        });
      }
    } catch {
      onSelectPoint(null);
    }
  };

  return (
    <div ref={containerRef} className="relative">
      <label className="block text-xs font-semibold uppercase tracking-wider text-slatecopy mb-1.5">
        {label}
      </label>
      <div className="relative flex items-center">
        <span className={`absolute left-3 w-2.5 h-2.5 rounded-full ${dotColorClass}`} />
        <input
          type="text"
          value={value}
          onChange={(e) => {
            latchedFailureRef.current = false;
            onSelectPoint(null);
            onChangeText(e.target.value);
          }}
          onFocus={() => {
            if (suggestions.length > 0) setOpen(true);
          }}
          placeholder={placeholder}
          className="w-full pl-8 pr-8 py-2.5 text-sm bg-canvas border border-slate-200 rounded-xl text-ink placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-steel/30 focus:border-steel transition"
        />
        {value && (
          <button
            type="button"
            aria-label={`Clear ${label}`}
            onClick={() => {
              onChangeText("");
              onSelectPoint(null);
              setSuggestions([]);
              lastQueryRef.current = "";
            }}
            className="absolute right-2.5 text-slate-400 hover:text-ink"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {open && suggestions.length > 0 && (
        <ul className="absolute z-30 mt-1.5 w-full bg-white border border-slate-200 rounded-xl shadow-lg overflow-hidden">
          {suggestions.map((s) => (
            <li key={s.id}>
              <button
                type="button"
                onClick={() => handleChoose(s)}
                className="w-full text-left px-3.5 py-2.5 text-xs sm:text-sm text-ink hover:bg-steel-soft flex items-start gap-2.5 transition"
              >
                <MapPin className="w-4 h-4 text-steel shrink-0 mt-0.5" />
                <span className="line-clamp-2">{s.label}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
