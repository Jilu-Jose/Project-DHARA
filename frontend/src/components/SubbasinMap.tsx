import { useEffect, useMemo, useRef } from 'react';
import L from 'leaflet';
import { GeoJSON, MapContainer, TileLayer, ZoomControl, useMap } from 'react-leaflet';
import type { ForecastItem, SubbasinCollection, SubbasinFeature } from '../api/types';
import { levelStyle } from '../lib/levels';
import { formatPct } from '../lib/format';

interface Props {
  collection: SubbasinCollection;
  items?: ForecastItem[];
  selectedId?: number | null;
  onSelect?: (id: number) => void;
  interactive?: boolean;
  showLabels?: boolean;
  className?: string;
  ariaLabel?: string;
  /** set of ids to dim (filtered out) */
  dimIds?: Set<number>;
}

function boundsOf(c: SubbasinCollection): L.LatLngBounds | null {
  if (!c.features.length) return null;
  const b = L.geoJSON(c as unknown as GeoJSON.FeatureCollection).getBounds();
  return b.isValid() ? b : null;
}

function FitBounds({ collection, padding }: { collection: SubbasinCollection; padding: number }) {
  const map = useMap();
  const b = useMemo(() => boundsOf(collection), [collection]);
  useEffect(() => {
    if (b) map.fitBounds(b, { padding: [padding, padding] });
    const t = window.setTimeout(() => map.invalidateSize(), 150);
    return () => window.clearTimeout(t);
  }, [map, b, padding]);
  return null;
}

/** Collision-aware permanent labels: greedy by priority, only those that do not overlap earlier ones. */
function Labels({ collection, byId, minZoom = 8 }: { collection: SubbasinCollection; byId: Map<number, ForecastItem>; minZoom?: number }) {
  const map = useMap();
  const layer = useRef<L.LayerGroup>(L.layerGroup());

  useEffect(() => {
    const g = layer.current;
    g.addTo(map);
    const draw = () => {
      g.clearLayers();
      if (map.getZoom() < minZoom) return;
      const size = map.getSize();
      const placed: { x1: number; y1: number; x2: number; y2: number }[] = [];
      const ordered = [...collection.features].sort(
        (a, b) => (byId.get(b.properties.id)?.probability ?? -1) - (byId.get(a.properties.id)?.probability ?? -1),
      );
      for (const f of ordered) {
        const c = f.properties.centroid;
        const center = c ? L.latLng(c[1], c[0]) : L.geoJSON(f as unknown as GeoJSON.Feature).getBounds().getCenter();
        const p = map.latLngToContainerPoint(center);
        const it = byId.get(f.properties.id);
        const text = `${f.properties.name}${it?.probability != null ? ` ${formatPct(it.probability)}` : ''}`;
        const w = text.length * 6.4 + 14, h = 20;
        const box = { x1: p.x - w / 2 - 4, y1: p.y - h / 2 - 3, x2: p.x + w / 2 + 4, y2: p.y + h / 2 + 3 };
        if (box.x1 < 4 || box.y1 < 4 || box.x2 > size.x - 4 || box.y2 > size.y - 4) continue;
        if (placed.some((q) => box.x1 < q.x2 && box.x2 > q.x1 && box.y1 < q.y2 && box.y2 > q.y1)) continue;
        placed.push(box);
        const esc = text.replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch] as string));
        g.addLayer(L.marker(center, {
          interactive: false, keyboard: false,
          icon: L.divIcon({ className: 'dhara-maplabel', html: `<span style="display:inline-block;transform:translate(-50%,-50%);white-space:nowrap;background:rgba(255,255,255,.92);color:#1F2A24;font:600 11px Inter,sans-serif;padding:2px 6px;border-radius:5px;box-shadow:0 1px 3px rgba(0,0,0,.15)">${esc}</span>`, iconSize: [0, 0] }),
        }));
      }
    };
    draw();
    map.on('zoomend moveend resize', draw);
    return () => { map.off('zoomend moveend resize', draw); g.clearLayers(); g.remove(); };
  }, [map, collection, byId, minZoom]);
  return null;
}

export function SubbasinMap({ collection, items, selectedId, onSelect, interactive = true, showLabels = true, className = '', ariaLabel = 'Map of sub-basins coloured by alert level', dimIds }: Props) {
  const byId = useMemo(() => new Map((items ?? []).map((i) => [i.subbasin_id, i])), [items]);
  const bounds = useMemo(() => boundsOf(collection), [collection]);
  const center: [number, number] = bounds ? [bounds.getCenter().lat, bounds.getCenter().lng] : [32.05, 77.2];

  const styleFor = (f: SubbasinFeature) => {
    const it = byId.get(f.properties.id);
    const s = levelStyle(it?.level ?? 0);
    const sel = f.properties.id === selectedId;
    const dim = dimIds?.has(f.properties.id);
    return {
      color: sel ? '#1F2A24' : s.color,
      weight: sel ? 3.5 : it?.level === 2 ? 2.5 : 1.8,
      fillColor: s.fill,
      fillOpacity: dim ? 0.08 : s.fillOpacity,
      opacity: dim ? 0.35 : 1,
    } as L.PathOptions;
  };

  return (
    <div className={className} role="region" aria-label={ariaLabel}>
      <MapContainer
        center={center} zoom={9} minZoom={7} maxZoom={13}
        className="h-full w-full"
        zoomControl={false} zoomSnap={0.25} zoomDelta={0.5} dragging={interactive} scrollWheelZoom={interactive} doubleClickZoom={interactive}
        touchZoom={interactive} boxZoom={interactive} keyboard={interactive} attributionControl={interactive}
        style={{ background: '#EAF1EA' }}
      >
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" opacity={0.85} />
        {interactive && <ZoomControl position="bottomright" />}
        <FitBounds collection={collection} padding={interactive ? 30 : 8} />
        {collection.features.map((f) => {
          const it = byId.get(f.properties.id);
          const key = `${f.properties.id}-${it?.level ?? 'x'}-${f.properties.id === selectedId ? 's' : ''}-${dimIds?.has(f.properties.id) ? 'd' : ''}`;
          return (
            <GeoJSON
              key={key}
              data={f as unknown as GeoJSON.Feature}
              style={() => styleFor(f)}
              interactive={interactive}
              eventHandlers={interactive ? { click: () => onSelect?.(f.properties.id) } : undefined}
              onEachFeature={(_ft, layer) => {
                if (!interactive) return;
                const lvl = levelStyle(it?.level ?? 0).label;
                layer.bindTooltip(`${f.properties.name} - ${lvl}${it?.probability != null ? ` (${formatPct(it.probability)})` : ''}`, { sticky: true, className: 'dhara-tip', direction: 'top' });
              }}
            />
          );
        })}
        {showLabels && <Labels collection={collection} byId={byId} />}
      </MapContainer>
    </div>
  );
}
