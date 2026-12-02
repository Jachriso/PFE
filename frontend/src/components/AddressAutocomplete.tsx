import { MapPin } from "lucide-react";
import { useEffect, useState } from "react";

import { Input } from "@/components/ui/form";

export type Address = {
  address_line: string;
  postal_code: string;
  city: string;
  latitude: string;
  longitude: string;
};

type Feature = {
  properties: { label: string; name: string; postcode: string; city: string };
  geometry: { coordinates: [number, number] };
};

// Address search of the Géoplateforme (IGN), the successor of api-adresse.data.gouv.fr.
const GEOCODER = "https://data.geopf.fr/geocodage/search";

/** Address field with suggestions. If the service does not answer, the field works as a plain input. */
export function AddressAutocomplete({
  id,
  value,
  onChange,
  onSelect,
}: {
  id: string;
  value: string;
  onChange: (value: string) => void;
  onSelect: (address: Address) => void;
}) {
  const [suggestions, setSuggestions] = useState<Feature[]>([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open || value.trim().length < 4) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const url = `${GEOCODER}?q=${encodeURIComponent(value)}&limit=5&autocomplete=1`;
        const response = await fetch(url, { signal: controller.signal });
        const data = (await response.json()) as { features?: Feature[] };
        setSuggestions(data.features ?? []);
      } catch {
        setSuggestions([]);
      }
    }, 300);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [value, open]);

  const visible = open && value.trim().length >= 4 ? suggestions : [];

  return (
    <div className="relative">
      <Input
        id={id}
        value={value}
        autoComplete="street-address"
        onChange={(event) => {
          onChange(event.target.value);
          setOpen(true);
        }}
        onBlur={() => window.setTimeout(() => setOpen(false), 150)}
      />
      {visible.length > 0 && (
        <ul
          className="absolute inset-x-0 top-full z-20 mt-1 overflow-hidden rounded-control border border-ligne-forte bg-papier shadow-lg"
          aria-label="Adresses proposées"
        >
          {visible.map((feature) => (
            <li key={feature.properties.label}>
              <button
                type="button"
                className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm hover:bg-basilic-clair focus-visible:bg-basilic-clair"
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => {
                  const [lon, lat] = feature.geometry.coordinates;
                  onSelect({
                    address_line: feature.properties.name,
                    postal_code: feature.properties.postcode,
                    city: feature.properties.city,
                    latitude: lat.toFixed(6),
                    longitude: lon.toFixed(6),
                  });
                  setOpen(false);
                }}
              >
                <MapPin className="size-4 shrink-0 text-basilic" aria-hidden />
                {feature.properties.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
