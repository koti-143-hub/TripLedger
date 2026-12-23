/**
 * Tripora interactive form validation, live recalculation,
 * budget allocation visualizers, and directory filtering.
 */

(function () {
  "use strict";

  function formatINR(value) {
    const num = Number(value || 0);
    if (Number.isInteger(num)) {
      return "₹" + num.toLocaleString("en-IN");
    }
    return "₹" + num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // Client-side validation for the Homepage Trip Planning Form
  const tripForm = document.getElementById("tripPlannerForm");
  if (tripForm) {
    const errorBox = document.getElementById("plannerClientErrors");
    tripForm.addEventListener("submit", function (event) {
      const source = (tripForm.querySelector('[name="source"]').value || "").trim();
      const dest = (tripForm.querySelector('[name="destination"]').value || "").trim();
      const people = Number(tripForm.querySelector('[name="number_of_people"]').value);
      const days = Number(tripForm.querySelector('[name="number_of_days"]').value);
      const budget = Number(tripForm.querySelector('[name="budget"]').value);

      const errs = [];
      if (!source) errs.push("Please enter or select a source city.");
      if (!dest) errs.push("Please enter or select a destination city.");
      if (source && dest && source.toLowerCase() === dest.toLowerCase()) {
        errs.push("Source and destination must be different.");
      }
      if (!Number.isInteger(people) || people <= 0) {
        errs.push("Number of travellers must be a positive whole number (at least 1).");
      } else if (people > 30) {
        errs.push("Number of travellers cannot exceed 30.");
      }
      if (!Number.isInteger(days) || days <= 0) {
        errs.push("Trip duration must be at least 1 day.");
      } else if (days > 30) {
        errs.push("Trip duration cannot exceed 30 days.");
      }
      if (!Number.isFinite(budget) || budget <= 0) {
        errs.push("Total budget must be greater than zero.");
      } else if (budget > 10000000) {
        errs.push("Total budget cannot exceed INR 10,000,000.");
      }

      if (errs.length > 0) {
        event.preventDefault();
        if (errorBox) {
          errorBox.innerHTML = errs.map((e) => `<div>• ${escapeHtml(e)}</div>`).join("");
          errorBox.classList.remove("d-none");
          errorBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
        }
      } else if (errorBox) {
        errorBox.classList.add("d-none");
      }
    });
  }

  // Quick-fill destination buttons, Swap button, Mode tabs, Live Trip Preview & Autoscroll Carousel
  const sourceInput = document.getElementById("sourceInput");
  const destInput = document.getElementById("destinationInput");
  const peopleInput = document.getElementById("peopleInput");
  const daysInput = document.getElementById("daysInput");
  const budgetInput = document.getElementById("budgetInput");
  const roundTripInput = document.getElementById("roundTripInput");
  const swapBtn = document.getElementById("swapCitiesBtn");
  const routeHintEl = document.getElementById("routeMatchHint");
  const routesDataEl = document.getElementById("triporaRoutesData");

  const sumSource = document.getElementById("summarySource");
  const sumDest = document.getElementById("summaryDest");
  const sumMeta = document.getElementById("summaryCorridorMeta");
  const sumPeopleDays = document.getElementById("summaryPeopleDays");
  const sumBudgetText = document.getElementById("summaryBudgetText");
  const sumModePill = document.getElementById("summaryModePill");
  const sumSubmitBtn = document.getElementById("summarySubmitBtn");

  let storedRoutes = [];
  if (routesDataEl) {
    try {
      storedRoutes = JSON.parse(routesDataEl.textContent || "[]");
    } catch (e) {
      storedRoutes = [];
    }
  }

  function updateRouteMatchHint() {
    const rawSrc = sourceInput ? sourceInput.value.trim() : "";
    const rawDst = destInput ? destInput.value.trim() : "";
    const src = rawSrc.toLowerCase();
    const dst = rawDst.toLowerCase();
    const match = storedRoutes.find(
      (r) => String(r.source || "").toLowerCase() === src && String(r.destination || "").toLowerCase() === dst
    );

    if (sumSource) sumSource.textContent = rawSrc || "Select origin";
    if (sumDest) sumDest.textContent = rawDst || "Select destination";
    if (sumMeta) {
      sumMeta.textContent = match
        ? `~${match.distance} km · ${match.estimated_duration}`
        : "Custom / unstored city pair";
    }

    if (!routeHintEl || !sourceInput || !destInput) return;
    if (!src || !dst) {
      routeHintEl.textContent = "";
      routeHintEl.className = "small mb-3 text-muted";
      return;
    }
    if (match) {
      routeHintEl.textContent = `Stored corridor: ${match.source} → ${match.destination} · ~${match.distance} km (${match.estimated_duration})`;
      routeHintEl.className = "small mb-3 text-success fw-medium";
    } else if (src === dst) {
      routeHintEl.textContent = "Source and destination must be different cities.";
      routeHintEl.className = "small mb-3 text-danger";
    } else {
      routeHintEl.textContent = "No direct stored corridor for this pair — tap Swap or select a sample corridor below.";
      routeHintEl.className = "small mb-3 text-muted";
    }
  }

  function updateTripPreviewNumbers() {
    const p = peopleInput ? Math.max(1, parseInt(peopleInput.value || "4", 10) || 4) : 4;
    const d = daysInput ? Math.max(1, parseInt(daysInput.value || "3", 10) || 3) : 3;
    const b = budgetInput ? Math.max(0, Number(budgetInput.value || 0)) : 30000;
    const isRt = roundTripInput && roundTripInput.value === "1";

    if (sumPeopleDays) sumPeopleDays.textContent = `${p} traveller${p === 1 ? "" : "s"} · ${d} day${d === 1 ? "" : "s"}`;
    if (sumBudgetText) sumBudgetText.textContent = b > 0 ? formatINR(b) : "₹0";
    if (sumModePill) sumModePill.textContent = `${isRt ? "Round-trip" : "One-way"} · ${d}d`;
  }

  if (sourceInput && destInput) {
    sourceInput.addEventListener("input", updateRouteMatchHint);
    destInput.addEventListener("input", updateRouteMatchHint);
    updateRouteMatchHint();
  }
  if (peopleInput) peopleInput.addEventListener("input", updateTripPreviewNumbers);
  if (daysInput) daysInput.addEventListener("input", updateTripPreviewNumbers);
  if (budgetInput) budgetInput.addEventListener("input", updateTripPreviewNumbers);
  updateTripPreviewNumbers();

  document.querySelectorAll("[data-trip-mode]").forEach((tabBtn) => {
    tabBtn.addEventListener("click", function () {
      const modeVal = this.getAttribute("data-trip-mode") || "0";
      if (roundTripInput) roundTripInput.value = modeVal;
      document.querySelectorAll("[data-trip-mode]").forEach((b) => {
        b.classList.toggle("is-active", b === this);
      });
      updateTripPreviewNumbers();
    });
  });

  if (sumSubmitBtn && tripForm) {
    sumSubmitBtn.addEventListener("click", function () {
      if (typeof tripForm.requestSubmit === "function") {
        tripForm.requestSubmit();
      } else {
        tripForm.submit();
      }
    });
  }

  if (swapBtn && sourceInput && destInput) {
    swapBtn.addEventListener("click", function () {
      const prevSrc = sourceInput.value;
      sourceInput.value = destInput.value;
      destInput.value = prevSrc;
      const pressed = swapBtn.getAttribute("aria-pressed") === "true";
      swapBtn.setAttribute("aria-pressed", String(!pressed));
      updateRouteMatchHint();
      destInput.focus();
    });
  }

  function syncBudgetPresetChips() {
    if (!budgetInput) return;
    const currentVal = String(Math.round(Number(budgetInput.value || 0)));
    document.querySelectorAll("[data-budget-preset]").forEach((chip) => {
      chip.classList.toggle("is-active", chip.getAttribute("data-budget-preset") === currentVal);
    });
    updateTripPreviewNumbers();
  }

  if (budgetInput) {
    document.querySelectorAll("[data-budget-preset]").forEach((chip) => {
      chip.addEventListener("click", function () {
        budgetInput.value = this.getAttribute("data-budget-preset") || "";
        syncBudgetPresetChips();
      });
    });
    budgetInput.addEventListener("input", syncBudgetPresetChips);
    syncBudgetPresetChips();
  }

  document.querySelectorAll(".js-route-fill").forEach((btn) => {
    btn.addEventListener("click", function () {
      if (sourceInput) sourceInput.value = this.getAttribute("data-fill-source") || "";
      if (destInput) destInput.value = this.getAttribute("data-fill-destination") || "";
      updateRouteMatchHint();
    });
  });

  document.addEventListener("click", function (event) {
    const pickBtn = event.target.closest("[data-pick-destination]");
    if (!pickBtn) return;
    if (destInput) {
      destInput.value = pickBtn.getAttribute("data-pick-destination") || "";
      updateRouteMatchHint();
      const plannerSection = document.getElementById("plannerFormSection");
      if (plannerSection) {
        plannerSection.scrollIntoView({ behavior: "smooth" });
      }
      destInput.focus();
    }
  });

  // Popular Destinations Seamless Autoscroll Carousel
  const destViewport = document.getElementById("popularDestViewport");
  const destTrack = document.getElementById("popularDestTrack");
  if (destViewport && destTrack) {
    const prevBtn = document.getElementById("carouselPrevBtn");
    const nextBtn = document.getElementById("carouselNextBtn");
    const pauseBtn = document.getElementById("carouselPauseBtn");
    const pauseIcon = document.getElementById("carouselPauseIcon");
    const prefersReduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let userPaused = prefersReduced;
    let hoverPaused = false;
    let exactScroll = destViewport.scrollLeft;
    let lastTs = null;

    function updatePauseButton() {
      if (!pauseBtn || !pauseIcon) return;
      pauseBtn.setAttribute("aria-pressed", String(userPaused));
      pauseBtn.setAttribute("aria-label", userPaused ? "Resume autoscroll" : "Pause autoscroll");
      pauseIcon.innerHTML = userPaused
        ? '<polygon points="6 4 20 12 6 20 6 4"/>'
        : '<rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/>';
    }

    function stepAutoscroll(ts) {
      if (lastTs === null) lastTs = ts;
      const dt = Math.min(80, Math.max(0, ts - lastTs));
      lastTs = ts;
      if (!userPaused && !hoverPaused) {
        const halfWidth = destTrack.scrollWidth / 2;
        if (halfWidth > destViewport.clientWidth) {
          exactScroll += (dt / 1000) * 38;
          if (exactScroll >= halfWidth) {
            exactScroll -= halfWidth;
          }
          destViewport.scrollLeft = Math.round(exactScroll);
        }
      } else {
        exactScroll = destViewport.scrollLeft;
      }
      window.requestAnimationFrame(stepAutoscroll);
    }

    destViewport.addEventListener("mouseenter", () => { hoverPaused = true; });
    destViewport.addEventListener("mouseleave", () => { hoverPaused = false; exactScroll = destViewport.scrollLeft; });
    destViewport.addEventListener("focusin", () => { hoverPaused = true; });
    destViewport.addEventListener("focusout", () => { hoverPaused = false; exactScroll = destViewport.scrollLeft; });
    destViewport.addEventListener("touchstart", () => { hoverPaused = true; }, { passive: true });
    destViewport.addEventListener("touchend", () => {
      exactScroll = destViewport.scrollLeft;
      window.setTimeout(() => { hoverPaused = false; }, 1800);
    }, { passive: true });

    if (pauseBtn) {
      pauseBtn.addEventListener("click", function () {
        userPaused = !userPaused;
        exactScroll = destViewport.scrollLeft;
        updatePauseButton();
      });
    }

    if (prevBtn) {
      prevBtn.addEventListener("click", function () {
        const halfWidth = destTrack.scrollWidth / 2;
        let targetPos = destViewport.scrollLeft - 324;
        if (targetPos < 0 && halfWidth > destViewport.clientWidth) {
          targetPos = halfWidth + targetPos;
        }
        exactScroll = Math.max(0, targetPos);
        destViewport.scrollTo({ left: exactScroll, behavior: "smooth" });
      });
    }

    if (nextBtn) {
      nextBtn.addEventListener("click", function () {
        const halfWidth = destTrack.scrollWidth / 2;
        let currentPos = destViewport.scrollLeft;
        if (currentPos + 324 >= halfWidth && halfWidth > destViewport.clientWidth) {
          currentPos = currentPos - halfWidth;
          destViewport.scrollLeft = currentPos;
        }
        exactScroll = currentPos + 324;
        destViewport.scrollTo({ left: exactScroll, behavior: "smooth" });
      });
    }

    updatePauseButton();
    window.requestAnimationFrame(stepAutoscroll);
  }

  // Directory Filter Chips, Search & Sort Controls (/hotels, /restaurants, /places)
  const dirControls = document.getElementById("directoryControls");
  const dirGrid = document.getElementById("directoryGrid");
  if (dirControls && dirGrid) {
    let activeFilter = "all";
    const sortSelect = document.getElementById("directorySort");
    const searchInput = document.getElementById("directorySearch");
    const emptyState = document.getElementById("directoryEmptyState");
    const items = Array.from(dirGrid.querySelectorAll(".js-dir-item"));

    function applyDirectoryFilters() {
      const sortMode = sortSelect ? sortSelect.value : "priority";
      const query = searchInput ? (searchInput.value || "").trim().toLowerCase() : "";
      const sorted = [...items].sort((a, b) => {
        if (sortMode === "price-asc") {
          return Number(a.dataset.price || 0) - Number(b.dataset.price || 0);
        }
        if (sortMode === "rating-desc") {
          return Number(b.dataset.rating || 0) - Number(a.dataset.rating || 0);
        }
        return Number(a.dataset.priority || 99) - Number(b.dataset.priority || 99);
      });

      let visibleCount = 0;
      sorted.forEach((el) => {
        const tags = (el.dataset.tags || "").split(",").filter(Boolean);
        const matchesFilter = activeFilter === "all" || tags.includes(activeFilter);
        const matchesQuery = !query || (el.textContent || "").toLowerCase().includes(query);
        const visible = matchesFilter && matchesQuery;
        if (visible) visibleCount += 1;
        el.classList.toggle("d-none", !visible);
        dirGrid.appendChild(el);
      });
      if (emptyState) {
        emptyState.classList.toggle("d-none", visibleCount > 0);
      }
    }

    dirControls.querySelectorAll(".tl-filter-chip").forEach((chip) => {
      chip.addEventListener("click", function () {
        dirControls.querySelectorAll(".tl-filter-chip").forEach((c) => c.classList.remove("active"));
        this.classList.add("active");
        activeFilter = this.getAttribute("data-filter") || "all";
        applyDirectoryFilters();
      });
    });

    if (sortSelect) {
      sortSelect.addEventListener("change", applyDirectoryFilters);
    }
    if (searchInput) {
      searchInput.addEventListener("input", applyDirectoryFilters);
    }
  }

  // Dynamic AJAX Recalculation on Results Dashboard
  const resultsPage = document.getElementById("resultsDashboard");
  if (!resultsPage) return;

  if (document.getElementById("mobileBudgetBar")) {
    document.body.classList.add("has-mobile-budget-bar");
  }

  function renderTransportCards(transports, selectedTransportId, plan, roundTrip) {
    const row = document.getElementById("transportCardsRow");
    if (!row || !Array.isArray(transports) || !plan) return;
    const people = Number(plan.number_of_people);
    const mult = roundTrip ? 2 : 1;

    row.innerHTML = transports
      .map((t) => {
        const isSel = Number(t.transport_id) === Number(selectedTransportId);
        const isCar = t.transport_type === "Car";
        const base = isCar ? Number(t.price_per_vehicle) : Number(t.price_per_person) * people;
        const tCost = base * mult;
        const badgeClass =
          t.transport_type === "Train"
            ? "text-bg-dark"
            : t.transport_type === "Bus"
            ? "text-bg-secondary"
            : "text-bg-light border";
        const formulaSub = isCar
          ? `Stored vehicle rate${roundTrip ? " × 2" : ""}`
          : `${formatINR(t.price_per_person)} × ${people}${roundTrip ? " × 2" : ""}`;

        return `
          <div class="col-md-6">
            <div class="bt-option-card p-3 d-flex flex-column ${isSel ? "is-selected" : ""}" data-select-transport="${t.transport_id}">
              <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                <span class="badge ${badgeClass}">${escapeHtml(t.transport_type)}</span>
                <div class="text-end">
                  <div class="fw-bold tabular-nums">${formatINR(tCost)}</div>
                  <small class="text-muted">${formulaSub}</small>
                </div>
              </div>
              <h3 class="h6 fw-bold mb-2 bt-card-title">${escapeHtml(t.operator_name)}</h3>
              <div class="bt-route-track text-secondary mb-3 tabular-nums">
                <span class="fw-semibold text-dark">${escapeHtml(t.departure)}</span>
                <span class="bt-route-line"></span>
                <span class="text-muted" style="font-size:0.72rem;">${escapeHtml(t.duration)}</span>
                <span class="bt-route-line"></span>
                <span class="fw-semibold text-dark">${escapeHtml(t.arrival)}</span>
              </div>
              <form method="post" action="/recalculate" class="mt-auto">
                <input type="hidden" name="csrf_token" value="${escapeHtml(getCsrfToken())}">
                <input type="hidden" name="transport_id" value="${t.transport_id}">
                <button type="submit"
                        class="btn btn-sm w-100 ${isSel ? "btn-forest" : "btn-outline-forest"} js-recalc-btn"
                        data-selected-label="Selected"
                        data-default-label="Select ${escapeHtml(t.transport_type)}"
                        data-payload='{"transport_id": ${t.transport_id}}'>
                  ${isSel ? "Selected" : `Select ${escapeHtml(t.transport_type)}`}
                </button>
              </form>
            </div>
          </div>`;
      })
      .join("");
  }

  function renderHotelCards(hotels, selectedHotelId, plan, breakdown) {
    const row = document.getElementById("hotelCardsRow");
    if (!row || !Array.isArray(hotels) || !plan || !breakdown) return;
    const people = Number(plan.number_of_people);
    const nights = Number(breakdown.hotel_nights);

    row.innerHTML = hotels
      .map((h) => {
        const isSel = Number(h.hotel_id) === Number(selectedHotelId);
        const rooms = Math.ceil(people / Math.max(1, Number(h.persons_per_room)));
        const total = Number(h.price_per_night) * rooms * nights;
        return `
          <div class="col-md-4">
            <div class="bt-option-card d-flex flex-column ${isSel ? "is-selected" : ""}" data-select-hotel="${h.hotel_id}">
              <div class="bt-option-img">
                <img src="${escapeHtml(h.image)}" alt="${escapeHtml(h.hotel_name)} — ${escapeHtml(h.category)} stay">
              </div>
              <div class="p-3 d-flex flex-column flex-grow-1">
                <div class="bt-card-meta-row">
                  <span class="bt-meta-cat" title="${escapeHtml(h.category)}">${escapeHtml(h.category)}</span>
                  <span class="bt-rating-pill tabular-nums">★ ${escapeHtml(h.rating)}</span>
                </div>
                <h3 class="h6 fw-bold bt-card-title">${escapeHtml(h.hotel_name)}</h3>
                <div class="small text-secondary mb-2">${escapeHtml(h.location)}</div>
                <div class="small text-muted mb-3 flex-grow-1">
                  <div>${escapeHtml(h.facilities)}</div>
                  <div class="mt-1">Cap: ${h.persons_per_room} guests/room → <strong>${rooms} room(s)</strong></div>
                </div>
                <div class="pt-2 border-top mb-2 mt-auto">
                  <div class="fw-bold tabular-nums">${formatINR(total)} <span class="small fw-normal text-muted">total</span></div>
                  <div class="small text-muted tabular-nums">${formatINR(h.price_per_night)}/night × ${rooms} × ${nights}n</div>
                </div>
                <form method="post" action="/recalculate">
                  <input type="hidden" name="csrf_token" value="${escapeHtml(getCsrfToken())}">
                  <input type="hidden" name="hotel_id" value="${h.hotel_id}">
                  <button type="submit"
                          class="btn btn-sm w-100 ${isSel ? "btn-forest" : "btn-outline-forest"} js-recalc-btn"
                          data-selected-label="Selected Stay"
                          data-default-label="Select Hotel"
                          data-payload='{"hotel_id": ${h.hotel_id}}'>
                    ${isSel ? "Selected Stay" : "Select Hotel"}
                  </button>
                </form>
              </div>
            </div>
          </div>`;
      })
      .join("");
  }

  function renderRestaurantCards(restaurants, selectedRestaurantId, plan) {
    const row = document.getElementById("restaurantCardsRow");
    if (!row || !Array.isArray(restaurants) || !plan) return;
    const people = Number(plan.number_of_people);
    const days = Number(plan.number_of_days);

    row.innerHTML = restaurants
      .map((r) => {
        const isSel = Number(r.restaurant_id) === Number(selectedRestaurantId);
        const total = Number(r.price_per_person) * people * days;
        return `
          <div class="col-md-4">
            <div class="bt-option-card d-flex flex-column ${isSel ? "is-selected" : ""}" data-select-restaurant="${r.restaurant_id}">
              <div class="bt-option-img">
                <img src="${escapeHtml(r.image)}?v=20261223b" alt="${escapeHtml(r.restaurant_name)} — ${escapeHtml(r.cuisine)}">
              </div>
              <div class="p-3 d-flex flex-column flex-grow-1">
                <div class="bt-card-meta-row">
                  <span class="bt-meta-cat" title="${escapeHtml(r.cuisine)}">${escapeHtml(r.cuisine)}</span>
                  <span class="bt-rating-pill tabular-nums">★ ${escapeHtml(r.rating)}</span>
                </div>
                <h3 class="h6 fw-bold bt-card-title">${escapeHtml(r.restaurant_name)}</h3>
                <div class="small text-secondary mb-3 flex-grow-1">
                  <div>${escapeHtml(r.meal_type)}</div>
                  <div class="text-muted">${escapeHtml(r.location)}</div>
                </div>
                <div class="pt-2 border-top mb-2 mt-auto">
                  <div class="fw-bold tabular-nums">${formatINR(total)} <span class="small fw-normal text-muted">total</span></div>
                  <div class="small text-muted tabular-nums">${formatINR(r.price_per_person)}/person/day</div>
                </div>
                <form method="post" action="/recalculate">
                  <input type="hidden" name="csrf_token" value="${escapeHtml(getCsrfToken())}">
                  <input type="hidden" name="restaurant_id" value="${r.restaurant_id}">
                  <button type="submit"
                          class="btn btn-sm w-100 ${isSel ? "btn-forest" : "btn-outline-forest"} js-recalc-btn"
                          data-selected-label="Selected Dining"
                          data-default-label="Select Dining"
                          data-payload='{"restaurant_id": ${r.restaurant_id}}'>
                    ${isSel ? "Selected Dining" : "Select Dining"}
                  </button>
                </form>
              </div>
            </div>
          </div>`;
      })
      .join("");
  }

  function renderLocalCards(locals, selectedLocalId, plan) {
    const row = document.getElementById("localCardsRow");
    if (!row || !Array.isArray(locals) || !plan) return;
    const days = Number(plan.number_of_days);

    row.innerHTML = locals
      .map((l) => {
        const isSel = Number(l.local_transport_id) === Number(selectedLocalId);
        const lCost = (Number(l.minimum_fare) + Number(l.per_km_charge) * 15) * days;
        return `
          <div class="col-md-4">
            <div class="bt-option-card p-3 d-flex flex-column ${isSel ? "is-selected" : ""}" data-select-local="${l.local_transport_id}">
              <div class="fw-bold mb-1 bt-card-title">${escapeHtml(l.transport_type)}</div>
              <div class="small text-muted mb-3 flex-grow-1 tabular-nums">
                Base ${formatINR(l.minimum_fare)} + ${formatINR(l.per_km_charge)}/km
              </div>
              <div class="pt-2 border-top mb-2 mt-auto">
                <div class="fw-bold tabular-nums">${formatINR(lCost)} <span class="small fw-normal text-muted">est.</span></div>
              </div>
              <form method="post" action="/recalculate">
                <input type="hidden" name="csrf_token" value="${escapeHtml(getCsrfToken())}">
                <input type="hidden" name="local_transport_id" value="${l.local_transport_id}">
                <button type="submit"
                        class="btn btn-sm w-100 ${isSel ? "btn-forest" : "btn-outline-forest"} js-recalc-btn"
                        data-selected-label="Selected"
                        data-default-label="Choose"
                        data-payload='{"local_transport_id": ${l.local_transport_id}}'>
                  ${isSel ? "Selected" : "Choose"}
                </button>
              </form>
            </div>
          </div>`;
      })
      .join("");
  }

  function updateSummaryUI(data) {
    const b = data.breakdown;
    const plan = data.plan;

    // Update top header metadata
    if (plan) {
      const mPeople = document.getElementById("meta-people");
      const mDays = document.getElementById("meta-days");
      const mNights = document.getElementById("meta-nights");
      const mBudget = document.getElementById("meta-budget");
      if (mPeople) mPeople.textContent = plan.number_of_people;
      if (mDays) mDays.textContent = plan.number_of_days;
      if (mNights) mNights.textContent = b.hotel_nights;
      if (mBudget) mBudget.textContent = formatINR(b.budget);
    }

    const mapFields = {
      "cost-transport": b.transport_cost,
      "cost-hotel": b.hotel_cost,
      "cost-food": b.food_cost,
      "cost-places": b.place_cost,
      "cost-local": b.local_transport_cost,
      "cost-misc": b.misc_cost,
      "cost-total": b.total_cost,
      "cost-per-person": b.per_person_cost,
      "mobile-total": b.total_cost,
      "mobile-per-person": b.per_person_cost,
    };

    Object.entries(mapFields).forEach(([id, val]) => {
      const el = document.getElementById(id);
      if (el) el.textContent = formatINR(val);
    });

    const formulaIds = {
      "formula-transport": b.formulas.transport,
      "formula-hotel": b.formulas.hotel,
      "formula-food": b.formulas.food,
      "formula-places": b.formulas.places,
      "formula-local": b.formulas.local_transport,
      "formula-misc": b.formulas.misc,
    };
    Object.entries(formulaIds).forEach(([id, txt]) => {
      const el = document.getElementById(id);
      if (el) el.textContent = txt;
    });

    // Update Category Allocation Bar & Percentages
    if (b.allocations) {
      const segs = {
        hotel: b.allocations.hotel_pct,
        food: b.allocations.food_pct,
        transport: b.allocations.transport_pct,
        local: b.allocations.local_pct,
        places: b.allocations.places_pct,
        misc: b.allocations.misc_pct,
      };
      Object.entries(segs).forEach(([key, pct]) => {
        const segEl = document.getElementById(`seg-${key}`);
        const pctEl = document.getElementById(`pct-${key}`);
        if (segEl) segEl.style.width = `${pct}%`;
        if (pctEl) pctEl.textContent = pct;
      });
    }

    const banner = document.getElementById("budgetStatusBanner");
    const statusTitle = document.getElementById("budgetStatusTitle");
    const statusDetail = document.getElementById("budgetStatusDetail");
    const mobileStatus = document.getElementById("mobile-status");
    const altSection = document.getElementById("cheaperAlternativesBox");
    const usedPctEl = document.getElementById("budgetUsedPct");
    const meterFillEl = document.getElementById("budgetMeterFill");

    if (usedPctEl && meterFillEl) {
      const rawPct = b.budget > 0 ? Math.round((Number(b.total_cost) / Number(b.budget)) * 100) : 100;
      const fillPct = Math.min(100, Math.max(0, rawPct));
      usedPctEl.textContent = `${rawPct}%`;
      meterFillEl.style.width = `${fillPct}%`;
      meterFillEl.classList.remove("affordable", "over-budget");
      meterFillEl.classList.add(b.is_affordable ? "affordable" : "over-budget");
    }

    if (banner && statusTitle && statusDetail) {
      banner.classList.remove("affordable", "over-budget");
      if (b.is_affordable) {
        banner.classList.add("affordable");
        statusTitle.textContent = "Within Budget — Affordable Plan";
        statusDetail.textContent = `Remaining balance: ${formatINR(b.remaining_budget)} out of ${formatINR(b.budget)}`;
      } else {
        banner.classList.add("over-budget");
        statusTitle.textContent = "Exceeds Budget";
        statusDetail.textContent = `Exceeded by ${formatINR(b.exceeded_amount)} above your ${formatINR(b.budget)} budget`;
      }
    }

    if (mobileStatus) {
      mobileStatus.innerHTML = b.is_affordable
        ? `<span class="text-success fw-semibold">Affordable · ${formatINR(b.remaining_budget)} left</span>`
        : `<span class="text-danger fw-semibold">Over budget by ${formatINR(b.exceeded_amount)}</span>`;
    }

    if (altSection) {
      if (b.is_affordable) {
        altSection.classList.add("d-none");
      } else {
        altSection.classList.remove("d-none");
        const autoFitContainer = document.getElementById("autoFitContainer");
        const autoFitBtn = document.getElementById("autoFitBtn");
        if (autoFitContainer && autoFitBtn && data.auto_fit) {
          autoFitContainer.classList.remove("d-none");
          autoFitBtn.textContent = data.auto_fit.fits_budget
            ? `Auto-Fit Within Budget (${formatINR(data.auto_fit.total_cost)})`
            : `Switch to Lowest-Cost Plan (${formatINR(data.auto_fit.total_cost)})`;
        }
        renderAlternatives(data.alternatives);
      }
    }

    const rtToggleEl = document.getElementById("roundTripToggle");
    if (rtToggleEl) {
      const isRt = Boolean(b.round_trip);
      rtToggleEl.checked = isRt;
      if (isRt) {
        rtToggleEl.setAttribute("checked", "");
      } else {
        rtToggleEl.removeAttribute("checked");
      }
    }

    if (data.selected_transport && Array.isArray(data.all_transports)) {
      renderTransportCards(data.all_transports, data.selected_transport.transport_id, plan, b.round_trip);
    }
    if (data.selected_hotel && Array.isArray(data.default_hotels)) {
      renderHotelCards(data.default_hotels, data.selected_hotel.hotel_id, plan, b);
    }
    if (data.selected_restaurant && Array.isArray(data.default_restaurants)) {
      renderRestaurantCards(data.default_restaurants, data.selected_restaurant.restaurant_id, plan);
    }
    if (data.selected_local && Array.isArray(data.all_local_transports)) {
      renderLocalCards(data.all_local_transports, data.selected_local.local_transport_id, plan);
    }

    const itinContainer = document.getElementById("itineraryContainer");
    if (itinContainer && Array.isArray(data.itinerary)) {
      itinContainer.innerHTML = data.itinerary
        .map(
          (day) => `
          <div class="bt-itinerary-day mb-3">
            <div class="bt-day-card">
              <div class="d-flex align-items-center gap-2 mb-2">
                <span class="badge text-bg-dark">Day ${day.day}</span>
                <h5 class="h6 fw-bold mb-0">${escapeHtml(day.title)}</h5>
              </div>
              <ul class="mb-0 ps-3 small text-secondary">
                ${day.activities.map((a) => `<li class="mb-1">${escapeHtml(a)}</li>`).join("")}
              </ul>
            </div>
          </div>`
        )
        .join("");
    }

    if (typeof window.updateBudgetTripMap === "function" && data.map_payload) {
      window.updateBudgetTripMap(data.map_payload);
    }
  }

  function renderAlternatives(alts) {
    const listEl = document.getElementById("alternativesList");
    if (!listEl || !alts) return;

    const buttons = [];
    (alts.hotels || []).slice(0, 2).forEach((h) => {
      buttons.push(`
        <button type="button" class="btn btn-sm btn-outline-forest text-start d-flex justify-content-between align-items-center w-100 mb-2 js-recalc-btn"
                data-payload='${JSON.stringify({ hotel_id: h.hotel_id })}'>
          <span><strong>Hotel:</strong> ${escapeHtml(h.hotel_name)} (${formatINR(h.computed_cost)})</span>
          <span class="badge bg-success-subtle text-success">Save ${formatINR(h.savings)}</span>
        </button>`);
    });
    (alts.transports || []).slice(0, 2).forEach((t) => {
      buttons.push(`
        <button type="button" class="btn btn-sm btn-outline-forest text-start d-flex justify-content-between align-items-center w-100 mb-2 js-recalc-btn"
                data-payload='${JSON.stringify({ transport_id: t.transport_id })}'>
          <span><strong>${escapeHtml(t.transport_type)}:</strong> ${escapeHtml(t.operator_name)} (${formatINR(t.computed_cost)})</span>
          <span class="badge bg-success-subtle text-success">Save ${formatINR(t.savings)}</span>
        </button>`);
    });
    (alts.restaurants || []).slice(0, 2).forEach((r) => {
      buttons.push(`
        <button type="button" class="btn btn-sm btn-outline-forest text-start d-flex justify-content-between align-items-center w-100 mb-2 js-recalc-btn"
                data-payload='${JSON.stringify({ restaurant_id: r.restaurant_id })}'>
          <span><strong>Dining:</strong> ${escapeHtml(r.restaurant_name)} (${formatINR(r.computed_cost)})</span>
          <span class="badge bg-success-subtle text-success">Save ${formatINR(r.savings)}</span>
        </button>`);
    });
    (alts.local_transports || []).slice(0, 1).forEach((l) => {
      buttons.push(`
        <button type="button" class="btn btn-sm btn-outline-forest text-start d-flex justify-content-between align-items-center w-100 mb-2 js-recalc-btn"
                data-payload='${JSON.stringify({ local_transport_id: l.local_transport_id })}'>
          <span><strong>Local:</strong> ${escapeHtml(l.transport_type)} (${formatINR(l.computed_cost)})</span>
          <span class="badge bg-success-subtle text-success">Save ${formatINR(l.savings)}</span>
        </button>`);
    });

    listEl.innerHTML =
      buttons.length > 0
        ? buttons.join("")
        : '<p class="small text-muted mb-0">You are already on the lowest-cost options available in the database. Consider removing paid attractions or increasing your budget.</p>';
  }

  async function sendRecalculation(payload) {
    try {
      const resp = await fetch("/api/recalculate", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": getCsrfToken(),
        },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok) {
        return { ok: false, error: data.error || "Unable to recalculate." };
      }
      updateSummaryUI(data);
      return { ok: true };
    } catch (err) {
      console.error("Recalculation error:", err);
      return { ok: false, error: "Network error while recalculating." };
    }
  }

  document.addEventListener("click", function (event) {
    const btn = event.target.closest(".js-recalc-btn");
    if (!btn) return;
    event.preventDefault();
    const raw = btn.getAttribute("data-payload");
    if (!raw) return;
    try {
      const payload = JSON.parse(raw);
      sendRecalculation(payload);
    } catch (e) {
      console.error("Invalid payload", e);
    }
  });

  // Round-Trip Toggle handler
  const rtToggle = document.getElementById("roundTripToggle");
  if (rtToggle) {
    rtToggle.addEventListener("change", function () {
      sendRecalculation({ round_trip: this.checked });
    });
  }

  // Inline Parameter Adjuster handler
  const inlineForm = document.getElementById("inlineParamsForm");
  if (inlineForm) {
    const inlineErr = document.getElementById("inlineParamsError");
    inlineForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      const people = Number(document.getElementById("inlinePeople").value);
      const days = Number(document.getElementById("inlineDays").value);
      const budget = Number(document.getElementById("inlineBudget").value);
      if (!Number.isInteger(people) || people <= 0 || people > 30 || !Number.isInteger(days) || days <= 0 || days > 30 || !Number.isFinite(budget) || budget <= 0 || budget > 10000000) {
        if (inlineErr) {
          inlineErr.textContent = "Please enter travellers (1–30), days (1–30), and a positive budget up to INR 10,000,000.";
          inlineErr.classList.remove("d-none");
        }
        return;
      }
      if (inlineErr) inlineErr.classList.add("d-none");
      const result = await sendRecalculation({
        number_of_people: people,
        number_of_days: days,
        budget: budget,
      });
      if (!result.ok && inlineErr) {
        inlineErr.textContent = result.error;
        inlineErr.classList.remove("d-none");
      }
    });
  }
})();
