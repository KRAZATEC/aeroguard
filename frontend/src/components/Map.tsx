import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";
import { Crosshair } from "lucide-react";
import type { Props } from "../types";
const points: Record<string, [number, number]> = {
  Z01: [157, 286],
  Z02: [156, 140],
  Z03: [397, 100],
  Z04: [516, 204],
  Z05: [662, 286],
};
const rect = (
  x: number,
  y: number,
  w: number,
  h: number,
  fill: string,
  stroke = "none",
) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" stroke="${stroke}" rx="2"/>`;
function building(x: number, y: number, w: number, h: number) {
  return (
    rect(x + 8, y + 10, w, h, "#091621") +
    rect(x, y, w, h, "url(#roof)", "#45627b") +
    rect(x + 4, y + 4, w - 8, h - 8, "none", "#334b60") +
    Array.from({ length: Math.floor(w / 30) }, (_, i) =>
      rect(x + 10 + i * 29, y + 10, 12, 6, "#172b3c", "#354f62"),
    ).join("")
  );
}
export function Property({ frames, zones, open }: Props) {
  const node = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const map = L.map(node.current!, {
      crs: L.CRS.Simple,
      minZoom: -2,
      maxZoom: 2,
      zoomSnap: 0.05,
      attributionControl: false,
      zoomControl: false,
      scrollWheelZoom: false,
    });
    const bounds: L.LatLngBoundsExpression = [
      [0, 0],
      [350, 760],
    ];
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 760 350");
    const roads =
      "M0 286H760 M156 350V22H663V350 M0 32H760 M277 32V286 M278 202H663";
    svg.innerHTML = `<defs><pattern id="grid" width="19" height="19" patternUnits="userSpaceOnUse">${rect(0, 0, 19, 19, "#0c1d2c", "#152939")}</pattern><pattern id="roof" width="7" height="7" patternUnits="userSpaceOnUse">${rect(0, 0, 7, 7, "#273f53", "#23394d")}</pattern></defs>${rect(0, 0, 760, 350, "url(#grid)")}
<path d="${roads}" fill="none" stroke="#293d4d" stroke-width="25"/><path d="${roads}" fill="none" stroke="#192e40" stroke-width="22"/><path d="${roads}" fill="none" stroke="#445668" stroke-dasharray="8 7"/>
${building(306, 62, 196, 103)}${building(527, 60, 102, 105)}${building(316, 223, 115, 35)}${building(18, 64, 82, 64)}${building(34, 171, 74, 72)}${building(686, 76, 88, 139)}
${Array.from({ length: 13 }, (_, i) => rect(184, 62 + i * 15, 26, 10, i % 3 ? "#284154" : "#172938", "#365368") + rect(225, 62 + i * 15, 26, 10, i % 4 ? "#172938" : "#284154", "#365368")).join("")}
${Array.from({ length: 8 }, (_, i) => rect(470 + i * 20, 225, 13, 32, "#2c475b", "#476177")).join("")}
<path d="M126 300V47H641V272H184V300Z" stroke="#30cada" fill="#17cde6" fill-opacity=".025" stroke-opacity=".55" stroke-dasharray="6 5"/>
<rect x="296" y="51" width="217" height="125" rx="6" stroke="#ff7966" fill="#ff694e" fill-opacity=".10" stroke-dasharray="5 4"/>`;
    L.svgOverlay(svg, bounds).addTo(map);
    function fit() {
      map.fitBounds(bounds, { animate: false });
    }
    const resize = new ResizeObserver(() => {
      map.invalidateSize();
      fit();
    });
    resize.observe(node.current!);
    fit();
    L.control.zoom({ position: "bottomright" }).addTo(map);
    const coord = (k: string): L.LatLngTuple => [
      350 - points[k][1],
      points[k][0],
    ];
    const trail = frames.map((f) => f.zone_id).filter((k) => points[k]);
    L.polyline(trail.map(coord), {
      color: "#44e0ef",
      weight: 2,
      dashArray: "5 6",
    }).addTo(map);
    Object.keys(points).forEach((k) => {
      const f = frames.filter((f) => f.zone_id === k).at(-1);
      const marker = L.marker(coord(k), {
        icon: L.divIcon({
          className: "pin",
          iconSize: [10, 10],
          html: `<i class="${k === trail.at(-1) ? "here" : ""}"></i><span>${zones[k]}</span>`,
        }),
      }).addTo(map);
      if (f) marker.on("click", () => open(f.frame_id));
    });
    return () => {
      resize.disconnect();
      map.remove();
    };
  }, [frames, zones, open]);
  return (
    <div className="site">
      <div ref={node} className="map" />
      <small>
        <Crosshair size={14} /> Estate schematic
      </small>
    </div>
  );
}
