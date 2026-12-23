/**
 * Google Maps Platform integration for BudgetTrip.
 * Displays source-to-destination route and markers for selected hotel,
 * restaurant, and tourist places. Renders a structured fallback when API
 * credentials are not configured.
 */

(function () {
  "use strict";

  let mapInstance = null;
  let activeMarkers = [];
  let directionsRenderer = null;
  let fallbackPolyline = null;

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderFallbackMap(container, payload) {
    if (!container || !payload) return;
    const src = payload.source;
    const dest = payload.destination;
    const gmapsLink = `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(src.name + ", India")}&destination=${encodeURIComponent(dest.name + ", India")}`;

    const markerRows = (payload.markers || [])
      .map((m) => {
        const badgeLabel = {
          source: "Origin",
          destination: "Destination",
          hotel: "Hotel",
          restaurant: "Dining",
          place: "Attraction",
        }[m.kind] || "Stop";

        return `
          <div class="d-flex justify-content-between align-items-start py-2 border-bottom">
            <div>
              <span class="bt-badge-ref me-2">${escapeHtml(badgeLabel)}</span>
              <strong class="small">${escapeHtml(m.title)}</strong>
              <div class="small text-muted">${escapeHtml(m.subtitle)}</div>
            </div>
            <span class="small text-muted tabular-nums text-nowrap ms-2">${Number(m.lat).toFixed(3)}, ${Number(m.lng).toFixed(3)}</span>
          </div>`;
      })
      .join("");

    container.innerHTML = `
      <div class="bt-map-fallback">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <div>
            <div class="bt-eyebrow">Route & Location Overview</div>
            <h4 class="h6 mb-0">${escapeHtml(src.name)} to ${escapeHtml(dest.name)}</h4>
          </div>
          <a href="${gmapsLink}" target="_blank" rel="noopener noreferrer" class="btn btn-sm btn-outline-forest">
            Open Route in Google Maps ↗
          </a>
        </div>

        <div class="bt-corridor-line mb-3">
          <div class="small fw-semibold">${escapeHtml(src.name)}</div>
          <div class="bt-corridor-track"></div>
          <div class="small fw-semibold text-nowrap">${escapeHtml(payload.distance_km)} km · ${escapeHtml(payload.estimated_duration)}</div>
          <div class="bt-corridor-track"></div>
          <div class="small fw-semibold">${escapeHtml(dest.name)}</div>
        </div>

        <div class="mb-3">
          ${markerRows}
        </div>

        <div class="small text-muted bg-light border rounded px-3 py-2">
          <strong>Route Map Note:</strong> Displaying curated corridor coordinates and distance. Enable Google Maps API credentials in your deployment configuration to view live interactive directions.
        </div>
      </div>`;
  }

  function clearGoogleMarkers() {
    activeMarkers.forEach((m) => m.setMap(null));
    activeMarkers = [];
    if (fallbackPolyline) {
      fallbackPolyline.setMap(null);
      fallbackPolyline = null;
    }
  }

  function populateGoogleMap(payload) {
    if (!mapInstance || !window.google || !window.google.maps) return;
    clearGoogleMarkers();

    const bounds = new google.maps.LatLngBounds();
    const infoWindow = new google.maps.InfoWindow();

    const colors = {
      source: "#1B4332",
      destination: "#B85D43",
      hotel: "#2D5A43",
      restaurant: "#8F5B1E",
      place: "#1F2421",
    };

    (payload.markers || []).forEach((item) => {
      const pos = { lat: Number(item.lat), lng: Number(item.lng) };
      bounds.extend(pos);
      const marker = new google.maps.Marker({
        position: pos,
        map: mapInstance,
        title: item.title,
        icon: {
          path: google.maps.SymbolPath.CIRCLE,
          scale: item.kind === "source" || item.kind === "destination" ? 9 : 7,
          fillColor: colors[item.kind] || "#1B4332",
          fillOpacity: 0.95,
          strokeColor: "#FAF7F2",
          strokeWeight: 2,
        },
      });
      marker.addListener("click", () => {
        infoWindow.setContent(
          `<div style="font-family: DM Sans, sans-serif; max-width: 220px;">
            <strong style="color:#1F2421;">${escapeHtml(item.title)}</strong>
            <div style="font-size:12px; color:#5A625C; margin-top:4px;">${escapeHtml(item.subtitle)}</div>
          </div>`
        );
        infoWindow.open(mapInstance, marker);
      });
      activeMarkers.push(marker);
    });

    const originPos = { lat: Number(payload.source.lat), lng: Number(payload.source.lng) };
    const destPos = { lat: Number(payload.destination.lat), lng: Number(payload.destination.lng) };

    const directionsService = new google.maps.DirectionsService();
    if (!directionsRenderer) {
      directionsRenderer = new google.maps.DirectionsRenderer({
        suppressMarkers: true,
        polylineOptions: { strokeColor: "#1B4332", strokeWeight: 4, strokeOpacity: 0.85 },
      });
      directionsRenderer.setMap(mapInstance);
    }

    directionsService.route(
      {
        origin: originPos,
        destination: destPos,
        travelMode: google.maps.TravelMode.DRIVING,
      },
      (result, status) => {
        if (status === "OK") {
          directionsRenderer.setDirections(result);
        } else {
          // Graceful straight-corridor polyline if Directions API is not enabled on key
          fallbackPolyline = new google.maps.Polyline({
            path: [originPos, destPos],
            geodesic: true,
            strokeColor: "#1B4332",
            strokeOpacity: 0.8,
            strokeWeight: 3,
          });
          fallbackPolyline.setMap(mapInstance);
          mapInstance.fitBounds(bounds);
        }
      }
    );

    if (!bounds.isEmpty()) {
      mapInstance.fitBounds(bounds);
    }
  }

  window.initBudgetTripMap = function () {
    const container = document.getElementById("tripMap");
    const payload = window.BUDGETTRIP_MAP_DATA;
    if (!container || !payload) return;

    if (!window.google || !window.google.maps) {
      renderFallbackMap(container, payload);
      return;
    }

    mapInstance = new google.maps.Map(container, {
      center: { lat: Number(payload.destination.lat), lng: Number(payload.destination.lng) },
      zoom: 7,
      mapTypeControl: false,
      streetViewControl: false,
    });
    populateGoogleMap(payload);
  };

  window.updateBudgetTripMap = function (newPayload) {
    window.BUDGETTRIP_MAP_DATA = newPayload;
    const container = document.getElementById("tripMap");
    if (!container) return;

    if (mapInstance && window.google && window.google.maps) {
      populateGoogleMap(newPayload);
    } else {
      renderFallbackMap(container, newPayload);
    }
  };

  // Initialize fallback immediately on DOM ready when no Google Maps key is loaded
  document.addEventListener("DOMContentLoaded", function () {
    const container = document.getElementById("tripMap");
    const payload = window.BUDGETTRIP_MAP_DATA;
    if (container && payload && !payload.has_api_key) {
      renderFallbackMap(container, payload);
    }
  });

  // Handle Google Maps Auth Failure gracefully
  window.gm_authFailure = function () {
    const container = document.getElementById("tripMap");
    if (container && window.BUDGETTRIP_MAP_DATA) {
      renderFallbackMap(container, window.BUDGETTRIP_MAP_DATA);
    }
  };
})();
