import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import L from "leaflet";

const RATING_COLORS = {
  "Highly Accessible": "#2f855a",
  "Partially Accessible": "#b7791f",
  "Not Accessible": "#b42318",
  Unverified: "#5b6b7c",
};

export default function MapView({
  places = [],
  center = [12.9716, 77.5946],
  zoom = 12,
  height = 440,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerRef = useRef(null);
  const navigate = useNavigate();

  useEffect(() => {
    if (containerRef.current && !mapRef.current) {
      const map = L.map(containerRef.current, {
        scrollWheelZoom: true,
        keyboard: true,
        center,
        zoom,
      });
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution:
          '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(map);
      mapRef.current = map;
    }
    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
        layerRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (!layerRef.current) {
      layerRef.current = L.layerGroup().addTo(map);
    }
    layerRef.current.clearLayers();

    const bounds = [];
    places.forEach((place) => {
      const rating = place.score?.rating || "Unverified";
      const color = RATING_COLORS[rating] || RATING_COLORS.Unverified;
      const icon = L.divIcon({
        className: "ac-marker",
        html: `<span style="background:${color}"></span>`,
        iconSize: [22, 22],
        iconAnchor: [11, 11],
        popupAnchor: [0, -12],
      });
      const marker = L.marker([place.latitude, place.longitude], {
        icon,
        title: place.name,
        alt: `${place.name}, ${rating}`,
      }).addTo(layerRef.current);

      const popup = document.createElement("div");
      popup.className = "map-popup";
      const title = document.createElement("strong");
      title.textContent = place.name;
      const meta = document.createElement("span");
      const categoryName =
        typeof place.category === "string" ? place.category : place.category?.name;
      const score =
        place.score?.score !== null && place.score?.score !== undefined
          ? `${place.score.score}/100`
          : "Not yet verified";
      meta.textContent = `${categoryName || "Public place"} - ${rating} (${score})`;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "map-popup-link";
      button.textContent = "View details";
      button.addEventListener("click", () => navigate(`/places/${place.id}`));
      popup.append(title, meta, button);
      marker.bindPopup(popup);
      bounds.push([place.latitude, place.longitude]);
    });

    if (bounds.length === 1) {
      map.setView(bounds[0], 15);
    } else if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [32, 32] });
    }
  }, [places, navigate]);

  return (
    <div
      ref={containerRef}
      className="map-canvas"
      style={{ height }}
      role="region"
      aria-label="Map showing public places with colour-coded accessibility ratings"
    />
  );
}

export function MapLegend() {
  return (
    <ul className="map-legend" aria-label="Marker colour legend">
      <li>
        <span className="legend-dot" style={{ background: RATING_COLORS["Highly Accessible"] }} />
        Highly accessible
      </li>
      <li>
        <span
          className="legend-dot"
          style={{ background: RATING_COLORS["Partially Accessible"] }}
        />
        Partially accessible
      </li>
      <li>
        <span className="legend-dot" style={{ background: RATING_COLORS["Not Accessible"] }} />
        Not accessible
      </li>
      <li>
        <span className="legend-dot" style={{ background: RATING_COLORS.Unverified }} />
        Unverified
      </li>
    </ul>
  );
}
