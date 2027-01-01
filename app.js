let allEvents = [];

const tzSelect = document.getElementById("tz-select");
const filterSelect = document.getElementById("filter-select");
const searchInput = document.getElementById("search-input");
const eventsGrid = document.getElementById("events-grid");
const eventCount = document.getElementById("event-count");
const clockDisplay = document.getElementById("clock-display");

const TZ_OFFSETS = {
  "Asia/Jakarta": "+07:00",
  "Asia/Makassar": "+08:00",
  "Asia/Hong_Kong": "+08:00",
  "Asia/Taipei": "+08:00",
  "Asia/Singapore": "+08:00",
  "Asia/Tokyo": "+09:00",
  "Asia/Seoul": "+09:00",
  "America/New_York": "-05:00",
  "America/Los_Angeles": "-08:00",
};

function formatInTimezone(isoString, timeZone) {
  const date = new Date(isoString);
  if (isNaN(date.getTime())) return isoString;

  if (timeZone === "LOCAL") {
    return `${isoString.replace("T", " ").replace("Z", "")} (Your Local Time)`;
  }

  try {
    return new Intl.DateTimeFormat("en-GB", {
      timeZone,
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
      timeZoneName: "short",
    }).format(date);
  } catch {
    return isoString;
  }
}

function getEventStatus(startIso, endIso) {
  const now = Date.now();
  const start = new Date(startIso).getTime();
  const end = new Date(endIso).getTime();

  if (now < start) {
    return { state: "upcoming", label: `Starts in ${formatDuration(start - now)}`, badge: "bg-amber-500/20 text-amber-300 border-amber-500/40" };
  }
  if (now >= start && now <= end) {
    return { state: "active", label: `Ends in ${formatDuration(end - now)}`, badge: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40" };
  }
  return { state: "ended", label: "Ended", badge: "bg-slate-700/40 text-slate-400 border-slate-600/40" };
}

function formatDuration(ms) {
  const totalMins = Math.max(0, Math.floor(ms / 60000));
  const days = Math.floor(totalMins / 1440);
  const hours = Math.floor((totalMins % 1440) / 60);
  const mins = totalMins % 60;
  if (days > 0) return `${days}d ${hours}h ${mins}m`;
  return `${hours}h ${mins}m`;
}

function copyCoords(coords, btn) {
  navigator.clipboard.writeText(coords).then(() => {
    const original = btn.textContent;
    btn.textContent = "Copied!";
    btn.classList.add("bg-emerald-600", "text-white");
    setTimeout(() => {
      btn.textContent = original;
      btn.classList.remove("bg-emerald-600", "text-white");
    }, 1400);
  });
}

function renderEvents() {
  const userTz = tzSelect.value;
  const filter = filterSelect.value;
  const query = searchInput.value.trim().toLowerCase();

  const filtered = allEvents.filter((ev) => {
    const status = getEventStatus(ev.start_utc, ev.end_utc);
    if (status.state === "ended") return false;
    if (filter === "coords" && (!ev.locations || ev.locations.length === 0)) return false;
    if (filter === "active" && status.state !== "active") return false;
    if (filter === "upcoming" && status.state !== "upcoming") return false;

    if (query) {
      const locText = (ev.locations || []).map((l) => `${l.name} ${l.coords}`).join(" ");
      const haystack = `${ev.title} ${ev.region} ${ev.category} ${ev.description} ${locText}`.toLowerCase();
      if (!haystack.includes(query)) return false;
    }
    return true;
  });

  eventCount.textContent = `Showing ${filtered.length} active or upcoming events`;

  if (filtered.length === 0) {
    eventsGrid.innerHTML = `<div class="col-span-full text-center py-12 text-slate-400 bg-slate-900/50 rounded-xl border border-slate-800">No matching active or upcoming events found.</div>`;
    return;
  }

  eventsGrid.innerHTML = filtered
    .map((ev) => {
      const status = getEventStatus(ev.start_utc, ev.end_utc);
      const localStart = formatInTimezone(ev.start_utc, ev.local_timezone || "UTC");
      const localEnd = formatInTimezone(ev.end_utc, ev.local_timezone || "UTC");
      const userStart = formatInTimezone(ev.start_utc, userTz);
      const userEnd = formatInTimezone(ev.end_utc, userTz);

      const locationsHtml =
        ev.locations && ev.locations.length > 0
          ? `<div class="mt-3 pt-3 border-t border-slate-800 space-y-1.5">
              <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Coordinates (${ev.locations.length})</div>
              ${ev.locations
                .map(
                  (loc) => `
                <div class="flex items-center justify-between gap-2 bg-slate-950/70 px-2.5 py-1.5 rounded-lg border border-slate-800/80 text-xs">
                  <div class="truncate">
                    <span class="text-slate-200 font-medium">${loc.name}</span>
                    <span class="text-slate-400 font-mono ml-1.5">${loc.coords}</span>
                  </div>
                  <button
                    onclick="copyCoords('${loc.coords}', this)"
                    class="shrink-0 bg-slate-800 hover:bg-slate-700 text-emerald-300 border border-slate-700 px-2 py-1 rounded text-[11px] font-medium transition"
                  >
                    Copy Coords
                  </button>
                </div>`
                )
                .join("")}
            </div>`
          : "";

      const linkHtml = ev.link
        ? `<a href="${ev.link}" target="_blank" rel="noopener" class="text-xs text-emerald-400 hover:underline">Source Details &rarr;</a>`
        : "";

      return `
        <article class="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col justify-between shadow-sm">
          <div>
            <div class="flex items-start justify-between gap-2 mb-2">
              <span class="text-[11px] px-2 py-0.5 rounded-full border ${status.badge} font-medium">${status.label}</span>
              <span class="text-[11px] text-slate-400">${ev.region || "Global"} • ${ev.source || "Community"}</span>
            </div>
            <h2 class="text-base font-semibold text-slate-100 leading-snug">${ev.title}</h2>
            <p class="text-xs text-slate-400 mt-1">${ev.description || ""}</p>

            <div class="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
              <div class="bg-slate-950/60 p-2 rounded-lg border border-slate-800/80">
                <div class="text-[10px] uppercase text-slate-500">Venue Local Time (${ev.local_timezone})</div>
                <div class="text-slate-200 font-mono mt-0.5">${localStart}</div>
                <div class="text-slate-400 font-mono">to ${localEnd}</div>
              </div>
              <div class="bg-emerald-950/20 p-2 rounded-lg border border-emerald-900/40">
                <div class="text-[10px] uppercase text-emerald-400">Your Selected Time</div>
                <div class="text-emerald-200 font-mono mt-0.5">${userStart}</div>
                <div class="text-emerald-300/80 font-mono">to ${userEnd}</div>
              </div>
            </div>

            ${locationsHtml}
          </div>

          <div class="mt-3 pt-2 flex items-center justify-between text-[11px] text-slate-500">
            <span>${ev.category || "Event"}</span>
            ${linkHtml}
          </div>
        </article>
      `;
    })
    .join("");
}

function updateClock() {
  const userTz = tzSelect.value;
  const nowStr = new Intl.DateTimeFormat("en-GB", {
    timeZone: userTz,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
    timeZoneName: "short",
  }).format(new Date());
  clockDisplay.textContent = `Selected Time: ${nowStr}`;
}

// Modal & JSON Generator Logic
const modal = document.getElementById("event-modal");
const openBtns = [document.getElementById("open-modal-btn"), document.getElementById("open-modal-btn-desktop")];
const closeBtn = document.getElementById("close-modal-btn");
const form = document.getElementById("json-gen-form");
const outputBox = document.getElementById("json-output-box");
const outputPre = document.getElementById("json-output");
const copyJsonBtn = document.getElementById("copy-json-btn");

openBtns.forEach((b) => b && b.addEventListener("click", () => modal.classList.remove("hidden")));
closeBtn.addEventListener("click", () => modal.classList.add("hidden"));

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const title = document.getElementById("ev-title").value.trim();
  const region = document.getElementById("ev-region").value.trim();
  const tz = document.getElementById("ev-tz").value;
  const startRaw = document.getElementById("ev-start").value.trim().replace(" ", "T");
  const endRaw = document.getElementById("ev-end").value.trim().replace(" ", "T");
  const desc = document.getElementById("ev-desc").value.trim();
  const locsRaw = document.getElementById("ev-locs").value.trim();

  const offset = TZ_OFFSETS[tz] || "+00:00";
  const startUtc = new Date(`${startRaw}:00${offset}`).toISOString().replace(".000Z", "Z");
  const endUtc = new Date(`${endRaw}:00${offset}`).toISOString().replace(".000Z", "Z");

  const locations = locsRaw
    ? locsRaw.split("\n").map((line) => {
        const [name, coords] = line.split("|").map((s) => s.trim());
        return { name: name || "Event Spot", coords: coords || "" };
      })
    : [];

  const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 28);
  const newObj = {
    id: `manual-${slug}-${Date.now().toString().slice(-4)}`,
    title,
    category: "Local / Community Event",
    region,
    description: desc || "Community-spotted local Pokémon GO event.",
    start_utc: startUtc,
    end_utc: endUtc,
    local_timezone: tz,
    source: "Threads / Manual",
    locations,
  };

  outputPre.textContent = JSON.stringify(newObj, null, 2);
  outputBox.classList.remove("hidden");

  allEvents.unshift(newObj);
  renderEvents();
});

copyJsonBtn.addEventListener("click", () => {
  navigator.clipboard.writeText(outputPre.textContent).then(() => {
    copyJsonBtn.textContent = "Copied!";
