import { latLngBounds } from "leaflet";
import { AttributionControl, CircleMarker, MapContainer, TileLayer, Tooltip } from "react-leaflet";

import type { CollectionPoint } from "@/api/queries";

/** Map of the collection points (Leaflet + OpenStreetMap). Clicking a point selects it. */
export function PointsMap({
  points,
  selectedId,
  onSelect,
}: {
  points: CollectionPoint[];
  selectedId?: number | null;
  onSelect?: (id: number) => void;
}) {
  if (points.length === 0) return null;
  const bounds = latLngBounds(points.map((p) => [Number(p.latitude), Number(p.longitude)]));

  return (
    <div className="h-64 overflow-hidden rounded-label border border-ligne-forte" aria-hidden>
      <MapContainer bounds={bounds.pad(0.25)} scrollWheelZoom={false} attributionControl={false} className="h-full w-full">
        <AttributionControl prefix='<a href="https://leafletjs.com">Leaflet</a>' />
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {points.map((point) => {
          const selected = point.id === selectedId;
          return (
            <CircleMarker
              key={point.id}
              center={[Number(point.latitude), Number(point.longitude)]}
              radius={selected ? 11 : 8}
              pathOptions={{
                color: "#33203A",
                weight: 2,
                fillColor: selected ? "#F4B400" : "#1E6B47",
                fillOpacity: 1,
              }}
              eventHandlers={{ click: () => onSelect?.(point.id) }}
            >
              <Tooltip direction="top" offset={[0, -8]}>
                {point.name}
              </Tooltip>
            </CircleMarker>
          );
        })}
      </MapContainer>
    </div>
  );
}
