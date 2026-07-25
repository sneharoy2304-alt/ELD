import { useEffect } from "react";
import {
  CircleMarker,
  MapContainer,
  Polyline,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet";
import { LatLngBounds } from "leaflet";
import type { Stop, TripPlan } from "../types/trip";
import { STOP_COLOR, STOP_LABEL, fmtClock } from "../lib/duty";

interface Props {
  plan: TripPlan;
  hovered: number | null;
  onHover: (seq: number | null) => void;
}

function FitBounds({ geometry }: { geometry: [number, number][] }) {
  const map = useMap();
  useEffect(() => {
    if (geometry.length) {
      const b = new LatLngBounds(geometry as [number, number][]);
      map.fitBounds(b, { padding: [30, 30] });
    }
  }, [geometry, map]);
  return null;
}

export default function RouteMap({ plan, hovered, onHover }: Props) {
  const geometry = plan.route.geometry;
  const center: [number, number] = geometry.length
    ? geometry[Math.floor(geometry.length / 2)]
    : [39.5, -98.35];

  return (
    <MapContainer center={center} zoom={5} scrollWheelZoom className="h-full w-full">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FitBounds geometry={geometry} />
      <Polyline positions={geometry} pathOptions={{ color: "#0f2540", weight: 4, opacity: 0.8 }} />
      {plan.stops.map((s: Stop) => {
        const active = hovered === s.sequence;
        return (
          <CircleMarker
            key={s.sequence}
            center={s.coords}
            radius={active ? 11 : 7}
            pathOptions={{
              color: "#fff",
              weight: 2,
              fillColor: STOP_COLOR[s.kind],
              fillOpacity: 1,
            }}
            eventHandlers={{
              mouseover: () => onHover(s.sequence),
              mouseout: () => onHover(null),
            }}
          >
            <Tooltip direction="top" offset={[0, -6]} permanent={active}>
              <div className="text-xs">
                <div className="font-semibold">{STOP_LABEL[s.kind]}</div>
                <div>{s.label}</div>
                <div className="text-slate-500">
                  {fmtClock(s.arrive_at)} · mi {s.miles_from_start.toFixed(0)}
                </div>
              </div>
            </Tooltip>
          </CircleMarker>
        );
      })}
    </MapContainer>
  );
}
