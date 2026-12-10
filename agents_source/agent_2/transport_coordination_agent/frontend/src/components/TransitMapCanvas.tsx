"use client";

import React, { useEffect, useMemo, useRef } from "react";
import {
  AdvancedMarker,
  Map,
  useMap,
  useMapsLibrary,
} from "@vis.gl/react-google-maps";
import type { CoordinationPlan, TransitLeg } from "@/types/nammarelay";

interface Props {
  plan: CoordinationPlan | null;
  showPlanB: boolean;
}

const BENGALURU_CENTER = { lat: 12.9716, lng: 77.5946 };

const MODE_COLOR: Record<TransitLeg["mode"], string> = {
  METRO: "#7E3AF2",
  TRAIN: "#141923",
  BUS: "#4F78BD",
  AUTO_OR_FEEDER: "#E5B324",
  WALK: "#169B6A",
};

function LegPolylinesLayer({
  legs,
}: {
  legs: TransitLeg[];
}) {
  const map = useMap();
  const geometryLib = useMapsLibrary("geometry");
  const polylinesRef = useRef<google.maps.Polyline[]>([]);

  const legSignature = useMemo(
    () =>
      legs
        .map(
          (l) =>
            `${l.leg_index}:${l.mode}:${l.from_coords?.lat ?? 0},${l.from_coords?.lng ?? 0}->${l.to_coords?.lat ?? 0},${l.to_coords?.lng ?? 0}:${l.polyline?.slice(0, 12) ?? ""}`
        )
        .join("|"),
    [legs]
  );

  useEffect(() => {
    polylinesRef.current.forEach((p) => p.setMap(null));
    polylinesRef.current = [];

    if (!map || legs.length === 0) return;

    const bounds = new google.maps.LatLngBounds();
    const created: google.maps.Polyline[] = [];

    legs.forEach((leg) => {
      let path: google.maps.LatLngLiteral[] = [];
      if (leg.polyline && geometryLib?.encoding) {
        try {
          const decoded = geometryLib.encoding.decodePath(leg.polyline);
          path = decoded.map((pt) => ({ lat: pt.lat(), lng: pt.lng() }));
        } catch {
          path = [];
        }
      }
      if (path.length === 0 && leg.from_coords && leg.to_coords) {
        path = [
          { lat: leg.from_coords.lat, lng: leg.from_coords.lng },
          { lat: leg.to_coords.lat, lng: leg.to_coords.lng },
        ];
      }
      if (path.length === 0) return;

      path.forEach((pt) => bounds.extend(pt));

      const color = MODE_COLOR[leg.mode] || "#4F78BD";
      const isWalk = leg.mode === "WALK";
      const poly = new google.maps.Polyline({
        path,
        strokeColor: color,
        strokeOpacity: isWalk ? 0 : 0.92,
        strokeWeight: isWalk ? 3 : 5,
        icons: isWalk
          ? [
              {
                icon: {
                  path: "M 0,-1 0,1",
                  strokeOpacity: 1,
                  scale: 3,
                  strokeColor: color,
                },
                offset: "0",
                repeat: "12px",
              },
            ]
          : undefined,
        map,
      });
      created.push(poly);
    });

    polylinesRef.current = created;
    if (!bounds.isEmpty()) {
      map.fitBounds(bounds, 56);
    }

    return () => {
      created.forEach((p) => p.setMap(null));
      polylinesRef.current = [];
    };
  }, [map, geometryLib, legSignature, legs]);

  return null;
}

/**
 * Google Maps Platform interactive map using @vis.gl/react-google-maps,
 * AdvancedMarkerElement, mapId, and mandatory internalUsageAttributionIds.
 */
export function TransitMapCanvas({ plan, showPlanB }: Props) {
  const activeLegs = useMemo(() => {
    if (!plan) return [];
    return showPlanB && plan.plan_b_legs.length > 0 ? plan.plan_b_legs : plan.primary_legs;
  }, [plan, showPlanB]);

  return (
    <div className="relative w-full h-[380px] sm:h-[430px] rounded-2xl overflow-hidden border border-slate-200 bg-slate-100">
      <Map
        mapId="DEMO_MAP_ID"
        defaultCenter={BENGALURU_CENTER}
        defaultZoom={12}
        gestureHandling="greedy"
        disableDefaultUI={false}
        internalUsageAttributionIds={["gmp_git_agentskills_v1"]}
        className="w-full h-full"
      >
        <LegPolylinesLayer legs={activeLegs} />

        {plan?.origin && (
          <AdvancedMarker
            position={{ lat: plan.origin.lat, lng: plan.origin.lng }}
            title={`Origin: ${plan.origin.name}`}
          >
            <div className="px-2.5 py-1 rounded-full bg-ink text-white text-[11px] font-bold shadow-md border-2 border-white">
              START · {plan.origin.name.slice(0, 18)}
            </div>
          </AdvancedMarker>
        )}

        {plan?.destination && (
          <AdvancedMarker
            position={{ lat: plan.destination.lat, lng: plan.destination.lng }}
            title={`Destination: ${plan.destination.name}`}
          >
            <div className="px-2.5 py-1 rounded-full bg-safeMint text-white text-[11px] font-bold shadow-md border-2 border-white">
              END · {plan.destination.name.slice(0, 18)}
            </div>
          </AdvancedMarker>
        )}

        {activeLegs
          .filter((l) => l.to_coords && l.leg_index < activeLegs.length)
          .map((leg) => (
            <AdvancedMarker
              key={`xfer-${leg.leg_index}`}
              position={{ lat: leg.to_coords!.lat, lng: leg.to_coords!.lng }}
              title={`Transfer: ${leg.to_stop}`}
            >
              <div className="px-2 py-0.5 rounded-lg bg-white text-ink text-[10px] font-bold shadow border border-steel">
                {leg.mode} → {leg.to_stop.slice(0, 14)}
              </div>
            </AdvancedMarker>
          ))}

        {plan?.osm_audits.map((audit, idx) => (
          <AdvancedMarker
            key={`osm-${idx}`}
            position={{ lat: audit.lat, lng: audit.lng }}
            title={`OSM Gate Audit: ${audit.recommended_exit}`}
          >
            <div className="px-2 py-0.5 rounded-md bg-amberSignal text-ink text-[10px] font-bold shadow border border-white">
              OSM Gate · {audit.bus_stops_count} bays
            </div>
          </AdvancedMarker>
        ))}
      </Map>

      {/* Floating Legend */}
      <div className="absolute bottom-3 left-3 flex flex-wrap gap-2 bg-white/95 backdrop-blur-sm px-3 py-1.5 rounded-xl border border-slate-200 text-[11px] font-medium text-ink shadow-sm">
        <span className="inline-flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-[#7E3AF2]" /> Metro
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-[#141923]" /> Rail
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-[#4F78BD]" /> BMTC
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-[#E5B324]" /> Feeder
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-[#169B6A]" /> Walk
        </span>
      </div>
    </div>
  );
}
