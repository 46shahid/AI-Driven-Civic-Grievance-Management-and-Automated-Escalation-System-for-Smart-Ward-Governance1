import React, { useEffect, useMemo, useState } from "react";
import { MapContainer, Marker, Rectangle, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { LocateFixed } from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { EmptyState } from "./ui";

export const DEFAULT_CENTER: [number, number] = [17.385, 78.4867];

const Tiles = () => (
  <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
);

const pin = L.divIcon({
  className: "", iconSize: [28, 36], iconAnchor: [14, 35],
  html: '<svg width="28" height="36" viewBox="0 0 28 36"><path d="M14 35C10 27 2 22 2 13.5a12 12 0 0 1 24 0C26 22 18 27 14 35Z" fill="#4f46e5" stroke="#fff" stroke-width="2"/><circle cx="14" cy="13.5" r="4.5" fill="#fff"/></svg>',
});

const Follow: React.FC<{ at: [number, number] }> = ({ at }) => {
  const map = useMap();
  useEffect(() => { map.setView(at, map.getZoom()); }, [map, at[0], at[1]]);
  return null;
};
const OnClick: React.FC<{ onPick: (lat: number, lon: number) => void }> = ({ onPick }) => {
  useMapEvents({ click: (e) => onPick(e.latlng.lat, e.latlng.lng) });
  return null;
};

export const PlaceMap: React.FC<{ latitude: number; longitude: number }> = ({ latitude, longitude }) => (
  <div className="h-64 overflow-hidden rounded-xl border border-line">
    <MapContainer center={[latitude, longitude]} zoom={15} scrollWheelZoom={false} className="h-full w-full">
      <Tiles /><Marker position={[latitude, longitude]} icon={pin} title="Reported place" keyboard={false} />
    </MapContainer>
  </div>
);

export const LocationPicker: React.FC<{ latitude: number; longitude: number; onChange: (lat: number, lon: number) => void }> = ({ latitude, longitude, onChange }) => {
  const [message, setMessage] = useState("");
  const locate = () => {
    if (!navigator.geolocation) return setMessage("This browser cannot share your location. Pick the place on the map.");
    setMessage("Finding your location…");
    navigator.geolocation.getCurrentPosition(
      (p) => { onChange(p.coords.latitude, p.coords.longitude); setMessage(""); },
      () => setMessage("Your location was not shared. Pick the place on the map instead."),
    );
  };
  const coordinate = (label: string, value: number, limit: number, set: (v: number) => void) => (
    <label className="text-[13px] text-muted">{label}
      <input className="input mt-1 tabular-nums" type="number" step="0.0001" min={-limit} max={limit} value={Number(value.toFixed(5))}
        onChange={(e) => { const v = e.target.valueAsNumber; if (Math.abs(v) <= limit) set(v); }} />
    </label>
  );
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">Select the exact place on the map.</p>
        <button type="button" onClick={locate} className="btn-secondary"><LocateFixed className="h-4 w-4" /> Use my location</button>
      </div>
      <div className="h-80 overflow-hidden rounded-xl border border-line">
        <MapContainer center={[latitude, longitude]} zoom={14} className="h-full w-full">
          <Tiles /><Marker position={[latitude, longitude]} icon={pin} title="Selected place" keyboard={false} /><OnClick onPick={onChange} /><Follow at={[latitude, longitude]} />
        </MapContainer>
      </div>
      <p role="status" className="mt-2 text-[13px] text-muted">{message}</p>
      <div className="mt-1 grid max-w-sm grid-cols-2 gap-3">
        {coordinate("Latitude", latitude, 90, (v) => onChange(v, longitude))}
        {coordinate("Longitude", longitude, 180, (v) => onChange(latitude, v))}
      </div>
    </div>
  );
};

export interface MapPoint { id: number; title: string; category: string; priority: string | null; status: string; latitude: number; longitude: number }

// One hue, more complaints = further from the map background.
const RAMP = { light: ["#a5b4fc", "#818cf8", "#6366f1", "#4338ca", "#1e1b4b"], dark: ["#4338ca", "#6366f1", "#818cf8", "#a5b4fc", "#e0e7ff"] };

function bin(points: MapPoint[]) {
  const lats = points.map((p) => p.latitude), lons = points.map((p) => p.longitude);
  const bounds = L.latLngBounds([Math.min(...lats), Math.min(...lons)], [Math.max(...lats), Math.max(...lons)]);
  const size = Math.max(0.004, (bounds.getNorth() - bounds.getSouth()) / 8, (bounds.getEast() - bounds.getWest()) / 10);
  const cells = new Map<string, { bounds: [[number, number], [number, number]]; count: number; categories: Record<string, number> }>();
  for (const p of points) {
    const y = Math.floor(p.latitude / size), x = Math.floor(p.longitude / size), key = `${y}:${x}`;
    const cell = cells.get(key) || { bounds: [[y * size, x * size], [(y + 1) * size, (x + 1) * size]], count: 0, categories: {} };
    cell.count++; cell.categories[p.category] = (cell.categories[p.category] || 0) + 1;
    cells.set(key, cell);
  }
  return { bounds: bounds.pad(0.05), cells: [...cells.values()].sort((a, b) => b.count - a.count) };
}

const FitTo: React.FC<{ bounds: L.LatLngBounds }> = ({ bounds }) => {
  const map = useMap();
  useEffect(() => { map.fitBounds(bounds, { maxZoom: 15 }); }, [map, bounds]);
  return null;
};

/** Number of complaints in each map square. */
export const HeatMap: React.FC<{ points: MapPoint[] }> = ({ points }) => {
  const { dark } = useTheme();
  const [category, setCategory] = useState("");
  const categories = useMemo(() => [...new Set(points.map((p) => p.category))].sort((a, b) => a.localeCompare(b)), [points]);
  const shown = useMemo(() => points.filter((p) => !category || p.category === category), [points, category]);
  const grid = useMemo(() => (shown.length ? bin(shown) : null), [shown]);
  if (!grid) return <EmptyState title="No locations to show" />;
  const ramp = RAMP[dark ? "dark" : "light"];
  const max = grid.cells[0].count;
  const step = (n: number) => (max === 1 ? 2 : Math.round(((n - 1) / (max - 1)) * 4));
  const top = (c: Record<string, number>) => Object.entries(c).sort((a, b) => b[1] - a[1]).slice(0, 3);

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <label className="flex items-center gap-2 text-[13px] text-muted">Category{" "}
          <select className="input w-auto" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All</option>{categories.map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
        <div className="flex items-center gap-2 text-xs tabular-nums text-muted">
          <span>1</span>
          {max > 1 && <><span aria-hidden className="flex overflow-hidden rounded">{(max < 5 ? Array.from({ length: max }, (_, i) => ramp[step(i + 1)]) : ramp).map((c) => <span key={c} className="h-3 w-6" style={{ background: c }} />)}</span><span>{max}</span></>}
          <span>complaints per square</span>
        </div>
      </div>
      <div className="h-[420px] overflow-hidden rounded-xl border border-line">
        <MapContainer bounds={grid.bounds} scrollWheelZoom={false} className="h-full w-full">
          <Tiles /><FitTo bounds={grid.bounds} />
          {grid.cells.map((c) => (
            <Rectangle key={`${c.bounds[0]}|${dark}|${c.count}`} bounds={c.bounds} pathOptions={{ color: dark ? "#111630" : "#ffffff", weight: 1, fillColor: ramp[step(c.count)], fillOpacity: 0.8 }}>
              <Tooltip sticky><strong>{c.count} {c.count === 1 ? "complaint" : "complaints"}</strong>{top(c.categories).map(([k, n]) => <div key={k}>{k}: {n}</div>)}</Tooltip>
            </Rectangle>
          ))}
        </MapContainer>
      </div>
      <details className="mt-3 text-[13px]">
        <summary className="w-fit cursor-pointer rounded text-muted hover:text-ink">View busiest squares as table</summary>
        <div className="overflow-x-auto"><table className="mt-2 w-full text-left">
          <thead><tr className="border-b border-line text-muted"><th scope="col" className="py-1.5 font-medium">Centre (latitude, longitude)</th><th scope="col" className="font-medium">Main categories</th><th scope="col" className="text-right font-medium">Complaints</th></tr></thead>
          <tbody>{grid.cells.slice(0, 10).map((c, i) => (
            <tr key={i} className="border-b border-line last:border-0"><td className="py-1.5 tabular-nums">{((c.bounds[0][0] + c.bounds[1][0]) / 2).toFixed(4)}, {((c.bounds[0][1] + c.bounds[1][1]) / 2).toFixed(4)}</td><td>{top(c.categories).map(([k]) => k).join(", ")}</td><td className="text-right tabular-nums">{c.count}</td></tr>
          ))}</tbody>
        </table></div>
      </details>
    </div>
  );
};
