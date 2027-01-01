let allEvents = [];
const $ = (id) => document.getElementById(id);
const tzSelect = $("tz-select"), filterSelect = $("filter-select"), searchInput = $("search-input");
const eventsGrid = $("events-grid"), eventCount = $("event-count"), clockDisplay = $("clock-display");

const TZ_OFFSETS = {
  "Asia/Jakarta": "+07:00", "Asia/Makassar": "+08:00", "Asia/Hong_Kong": "+08:00",
  "Asia/Taipei": "+08:00", "Asia/Singapore": "+08:00", "Asia/Tokyo": "+09:00",
  "Asia/Seoul": "+09:00", "America/New_York": "-05:00", "America/Los_Angeles": "-08:00",
};

function copyText(text, btn, label) {
  const ta = Object.assign(document.createElement("textarea"), { value: text, style: "position:fixed;opacity:0" });
  document.body.appendChild(ta);
  ta.select();
  document.execCommand("copy");
  document.body.removeChild(ta);
  btn.textContent = "Copied!";
  btn.classList.add("bg-emerald-600", "text-white");
  setTimeout(() => { btn.textContent = label; btn.classList.remove("bg-emerald-600", "text-white"); }, 1400);
}

function copyCoords(coords, btn) { copyText(coords, btn, "Copy Coords"); }

function formatTz(iso, tz) {
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  if (tz === "LOCAL") return iso.replace("T", " ").replace("Z", "") + " (Local)";
  try {
    return new Intl.DateTimeFormat("en-GB", { timeZone: tz, month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false, timeZoneName: "short" }).format(d);
  } catch { return iso; }
}

function fmtDur(ms) {
  const m = Math.max(0, Math.floor(ms / 60000)), d = Math.floor(m / 1440), h = Math.floor((m % 1440) / 60);
  return (d > 0 ? d + "d " : "") + h + "h " + (m % 60) + "m";
}

function getStatus(sIso, eIso) {
  const now = Date.now(), s = new Date(sIso).getTime(), e = new Date(eIso).getTime();
  if (now < s) return { state: "upcoming", label: "Starts in " + fmtDur(s - now), badge: "bg-amber-500/20 text-amber-300 border-amber-500/40" };
  if (now <= e) return { state: "active", label: "Ends in " + fmtDur(e - now), badge: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40" };
  return { state: "ended", label: "Ended", badge: "bg-slate-700/40 text-slate-400 border-slate-600/40" };
}

function renderEvents() {
  const tz = tzSelect.value, filter = filterSelect.value, q = searchInput.value.trim().toLowerCase();
  const list = allEvents.filter((ev) => {
    const st = getStatus(ev.start_utc, ev.end_utc);
    if (st.state === "ended") return false;
    if (filter === "coords" && !(ev.locations && ev.locations.length)) return false;
    if (filter === "active" && st.state !== "active") return false;
    if (filter === "upcoming" && st.state !== "upcoming") return false;
    if (q) {
      const locs = (ev.locations || []).map((l) => l.name + " " + l.coords).join(" ");
      if (!(ev.title + " " + ev.region + " " + ev.category + " " + ev.description + " " + locs).toLowerCase().includes(q)) return false;
    }
    return true;
  });

  eventCount.textContent = "Showing " + list.length + " active or upcoming events";
  if (!list.length) {
    eventsGrid.innerHTML = '<div class="col-span-full text-center py-12 text-slate-400 bg-slate-900/50 rounded-xl border border-slate-800">No matching active or upcoming events found.</div>';
    return;
  }

  eventsGrid.innerHTML = list.map((ev) => {
    const st = getStatus(ev.start_utc, ev.end_utc);
    const locsHtml = ev.locations && ev.locations.length ? '<div class="mt-3 pt-3 border-t border-slate-800 space-y-1.5"><div class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Coordinates (' + ev.locations.length + ')</div>' +
      ev.locations.map((l) => '<div class="flex items-center justify-between gap-2 bg-slate-950/70 px-2.5 py-1.5 rounded-lg border border-slate-800/80 text-xs"><div class="truncate"><span class="text-slate-200 font-medium">' + l.name + '</span><span class="text-slate-400 font-mono ml-1.5">' + l.coords + '</span></div><button onclick="copyCoords(\'' + l.coords + '\', this)" class="shrink-0 bg-slate-800 hover:bg-slate-700 text-emerald-300 border border-slate-700 px-2 py-1 rounded text-[11px] font-medium transition">Copy Coords</button></div>').join("") + '</div>' : "";
    const linkHtml = ev.link ? '<a href="' + ev.link + '" target="_blank" rel="noopener" class="text-xs text-emerald-400 hover:underline">Source Details &rarr;</a>' : "";

    return '<article class="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col justify-between shadow-sm"><div>' +
      '<div class="flex items-start justify-between gap-2 mb-2"><span class="text-[11px] px-2 py-0.5 rounded-full border ' + st.badge + ' font-medium">' + st.label + '</span><span class="text-[11px] text-slate-400">' + (ev.region || "Global") + ' &bull; ' + (ev.source || "Community") + '</span></div>' +
      '<h2 class="text-base font-semibold text-slate-100 leading-snug">' + ev.title + '</h2><p class="text-xs text-slate-400 mt-1">' + (ev.description || "") + '</p>' +
      '<div class="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">' +
      '<div class="bg-slate-950/60 p-2 rounded-lg border border-slate-800/80"><div class="text-[10px] uppercase text-slate-500">Venue Local (' + ev.local_timezone + ')</div><div class="text-slate-200 font-mono mt-0.5">' + formatTz(ev.start_utc, ev.local_timezone || "UTC") + '</div><div class="text-slate-400 font-mono">to ' + formatTz(ev.end_utc, ev.local_timezone || "UTC") + '</div></div>' +
      '<div class="bg-emerald-950/20 p-2 rounded-lg border border-emerald-900/40"><div class="text-[10px] uppercase text-emerald-400">Your Selected Time</div><div class="text-emerald-200 font-mono mt-0.5">' + formatTz(ev.start_utc, tz) + '</div><div class="text-emerald-300/80 font-mono">to ' + formatTz(ev.end_utc, tz) + '</div></div>' +
      '</div>' + locsHtml + '</div><div class="mt-3 pt-2 flex items-center justify-between text-[11px] text-slate-500"><span>' + (ev.category || "Event") + '</span>' + linkHtml + '</div></article>';
  }).join("");
}

function updateClock() {
  clockDisplay.textContent = "Selected Time: " + new Intl.DateTimeFormat("en-GB", { timeZone: tzSelect.value, hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false, timeZoneName: "short" }).format(new Date());
}

[$("open-modal-btn"), $("open-modal-btn-desktop")].forEach((b) => b && b.addEventListener("click", () => $("event-modal").classList.remove("hidden")));
$("close-modal-btn").addEventListener("click", () => $("event-modal").classList.add("hidden"));

$("json-gen-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const title = $("ev-title").value.trim(), region = $("ev-region").value.trim(), tz = $("ev-tz").value;
  const off = TZ_OFFSETS[tz] || "+00:00";
  const locations = $("ev-locs").value.trim() ? $("ev-locs").value.trim().split("\n").map((l) => { const p = l.split("|").map((s) => s.trim()); return { name: p[0] || "Spot", coords: p[1] || "" }; }) : [];
  const obj = {
    id: "manual-" + title.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 28) + "-" + Date.now().toString().slice(-4),
    title, category: "Local / Community Event", region, description: $("ev-desc").value.trim() || "Community-spotted local event.",
    start_utc: new Date($("ev-start").value.trim().replace(" ", "T") + ":00" + off).toISOString().replace(".000Z", "Z"),
    end_utc: new Date($("ev-end").value.trim().replace(" ", "T") + ":00" + off).toISOString().replace(".000Z", "Z"),
    local_timezone: tz, source: "Threads / Manual", locations
  };
  $("json-output").textContent = JSON.stringify(obj, null, 2);
  $("json-output-box").classList.remove("hidden");
  allEvents.unshift(obj);
  renderEvents();
});

$("copy-json-btn").addEventListener("click", () => copyText($("json-output").textContent, $("copy-json-btn"), "Copy JSON"));

async function init() {
  try { allEvents = await (await fetch("data/events.json?t=" + Date.now())).json(); }
  catch (err) { eventCount.textContent = "Failed to load data/events.json"; console.error(err); }
  renderEvents(); updateClock();
  setInterval(() => { renderEvents(); updateClock(); }, 30000);
}

tzSelect.addEventListener("change", () => { renderEvents(); updateClock(); });
filterSelect.addEventListener("change", renderEvents);
searchInput.addEventListener("input", renderEvents);
init();
