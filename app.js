let allEvents = new Array(), activeCat = "all";
const $ = (id) => document.getElementById(id);
const tzSelect = $("tz-select"), statusSelect = $("status-select"), hideLong = $("hide-long"), searchInput = $("search-input");

const TZ_OFFSETS = {
  "Asia/Jakarta": "+07:00", "Asia/Makassar": "+08:00", "Asia/Hong_Kong": "+08:00",
  "Asia/Taipei": "+08:00", "Asia/Singapore": "+08:00", "Asia/Manila": "+08:00",
  "Asia/Tokyo": "+09:00", "Asia/Seoul": "+09:00", "America/New_York": "-05:00",
  "America/Los_Angeles": "-08:00", "Europe/London": "+00:00", "UTC": "+00:00"
};

const FALLBACK_DEX = {
  bulbasaur: 1, charmander: 4, squirtle: 7, pikachu: 25, machop: 66, slowpoke: 79,
  gengar: 94, goldeen: 118, lapras: 131, eevee: 133, snorlax: 143, mewtwo: 150,
  hoothoot: 163, remoraid: 223, lugia: 249, treecko: 252, torchic: 255, mudkip: 258,
  wurmple: 265, shroomish: 285, plusle: 311, minun: 312, kyogre: 382, groudon: 383,
  rayquaza: 384, stunky: 434, lucario: 448, finneon: 456, froslass: 478, dialga: 483,
  palkia: 484, roggenrola: 524, tornadus: 641, thundurus: 642, landorus: 645,
  meltan: 808, inteleon: 818, falinks: 870, zacian: 888, charcadet: 935
};
let DEX_MAP = Object.assign({}, FALLBACK_DEX, JSON.parse(localStorage.getItem("pogo_dex_map") || "{}"));

const SPRITE_BASE = atob("aHR0cHM6Ly9yYXcuZ2l0aHVidXNlcmNvbnRlbnQuY29tL1Bva2VBUEkvc3ByaXRlcy9tYXN0ZXIvc3ByaXRlcy9wb2tlbW9uLw==");
const ITEM_BASE = atob("aHR0cHM6Ly9yYXcuZ2l0aHVidXNlcmNvbnRlbnQuY29tL1Bva2VBUEkvc3ByaXRlcy9tYXN0ZXIvc3ByaXRlcy9pdGVtcy9wb2tlLWJhbGwucG5n");
const POKEAPI_LIST = atob("aHR0cHM6Ly9wb2tlYXBpLmNvL2FwaS92Mi9wb2tlbW9uLXNwZWNpZXM/bGltaXQ9MTA1MA==");

async function loadFullDex() {
  if (Object.keys(DEX_MAP).length > 900) return;
  try {
    const res = await fetch(POKEAPI_LIST);
    const data = await res.json();
    const map = Object.assign({}, FALLBACK_DEX);
    data.results.forEach((p, idx) => { map[p.name.replace(/-/g, " ")] = idx + 1; });
    DEX_MAP = map;
    localStorage.setItem("pogo_dex_map", JSON.stringify(map));
    renderEvents();
  } catch (e) { console.warn("Dex load fallback", e); }
}

function getSpriteUrl(title) {
  const words = title.toLowerCase().replace(/[^a-z0-9\s-]/g, " ").split(/\s+/);
  for (let i = 0; i < words.length; i++) {
    const twoWord = (words[i] + " " + (words[i + 1] || "")).trim();
    if (DEX_MAP[twoWord]) return SPRITE_BASE + DEX_MAP[twoWord] + ".png";
    if (DEX_MAP[words[i]] && words[i].length > 2) return SPRITE_BASE + DEX_MAP[words[i]] + ".png";
  }
  if (title.toLowerCase().includes("new year") || title.toLowerCase().includes("pikachu")) return SPRITE_BASE + "25.png";
  return ITEM_BASE;
}

const COORD_RE = /^-?\d{1,2}\.\d+\s*,\s*-?\d{1,3}\.\d+$/;
function hasRealCoords(ev) { return (ev.locations || new Array()).some((l) => COORD_RE.test((l.coords || "").trim())); }

function copyText(text, btn, label) {
  const ta = Object.assign(document.createElement("textarea"), { value: text, style: "position:fixed;opacity:0" });
  document.body.appendChild(ta); ta.select(); document.execCommand("copy"); document.body.removeChild(ta);
  btn.textContent = "Copied!"; btn.classList.add("btn-primary");
  setTimeout(() => { btn.textContent = label; btn.classList.remove("btn-primary"); }, 1400);
}
function copyCoords(c, btn) { copyText(c, btn, "Copy Coords"); }

function prefillModal(evId) {
  const ev = allEvents.find((x) => x.id === evId);
  if (!ev) return;
  $("ev-title").value = ev.title.replace(/^\[.*?\]\s*/, "");
  $("ev-region").value = ev.region || "";
  $("ev-desc").value = ev.description || "";
  $("ev-start").value = ev.start_utc.replace("T", " ").slice(0, 16);
  $("ev-end").value = ev.end_utc.replace("T", " ").slice(0, 16);
  $("ev-locs").value = "";
  $("event-modal").classList.remove("hidden");
}
function parseEventDate(iso, eventTz) {
  if (eventTz === "LOCAL") {
    const clean = iso.replace("Z", "");
    const off = TZ_OFFSETS[tzSelect.value] || "+08:00";
    return new Date(clean + off);
  }
  return new Date(iso);
}

function formatTz(iso, displayTz, eventTz) {
  const d = parseEventDate(iso, eventTz);
  if (isNaN(d)) return iso;
  if (displayTz === "LOCAL") return iso.replace("T", " ").replace("Z", "").slice(0, 16) + " Local";
  try {
    return new Intl.DateTimeFormat("en-GB", { timeZone: displayTz, month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false, timeZoneName: "short" }).format(d);
  } catch { return iso; }
}

function fmtDur(ms) {
  const m = Math.max(0, Math.floor(ms / 60000)), d = Math.floor(m / 1440), h = Math.floor((m % 1440) / 60);
  return (d > 0 ? d + "d " : "") + h + "h " + (m % 60) + "m";
}

function getStatus(sIso, eIso, eventTz) {
  const now = Date.now(), s = parseEventDate(sIso, eventTz).getTime(), e = parseEventDate(eIso, eventTz).getTime();
  if (now < s) return { state: "upcoming", label: "Starts in " + fmtDur(s - now), cls: "b-upcoming", durDays: (e - s) / 86400000, sortKey: s };
  if (now <= e) return { state: "active", label: "Ends in " + fmtDur(e - now), cls: "b-active", durDays: (e - s) / 86400000, sortKey: e };
  return { state: "ended", label: "Ended", cls: "", durDays: 0, sortKey: 0 };
}

function matchesCategory(ev, cat) {
  if (cat === "all") return true;
  if (cat === "coords") return hasRealCoords(ev) || ev.is_regional || (ev.id && ev.id.startsWith("manual-"));
  const text = (ev.title + " " + ev.category).toLowerCase();
  if (cat === "community-day") return text.includes("community day");
  if (cat === "spotlight") return text.includes("spotlight");
  if (cat === "raid") return /raid|max battle|dynamax|gigantamax/.test(text);
  if (cat === "hatch-research") return /hatch|research|timed/.test(text);
  if (cat === "gbl") return /battle league|gbl|cup/.test(text);
  return true;
}

function renderEvents() {
  const tz = tzSelect.value, stFilter = statusSelect.value, q = searchInput.value.trim().toLowerCase();
  const list = allEvents
    .map((ev) => ({ ev, st: getStatus(ev.start_utc, ev.end_utc, ev.local_timezone) }))
    .filter(({ ev, st }) => {
      if (st.state === "ended") return false;
      if (hideLong.checked && st.durDays > 14 && !hasRealCoords(ev)) return false;
      if (stFilter !== "all" && st.state !== stFilter) return false;
      if (!matchesCategory(ev, activeCat)) return false;
      if (q) {
        const locs = (ev.locations || new Array()).map((l) => l.name + " " + l.coords).join(" ");
        if (!(ev.title + " " + ev.region + " " + ev.category + " " + ev.description + " " + locs).toLowerCase().includes(q)) return false;
      }
      return true;
    })
    .sort((a, b) => {
      const aPin = hasRealCoords(a.ev) ? 0 : (a.ev.is_regional ? 1 : 2);
      const bPin = hasRealCoords(b.ev) ? 0 : (b.ev.is_regional ? 1 : 2);
      if (aPin !== bPin) return aPin - bPin;
      if (a.st.state !== b.st.state) return a.st.state === "active" ? -1 : 1;
      return a.st.sortKey - b.st.sortKey;
    });

  $("event-count").textContent = "Showing " + list.length + " events";
  if (!list.length) {
    $("events-grid").innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:2rem;color:#94a3b8;background:#0f172a;border-radius:0.75rem;border:1px solid #1e293b;">No matching events found.</div>';
    return;
  }

  $("events-grid").innerHTML = list.map(({ ev, st }) => {
    const validLocs = (ev.locations || new Array()).filter((l) => COORD_RE.test((l.coords || "").trim()));
    const isPinned = validLocs.length > 0;
    const sprite = getSpriteUrl(ev.title);
    const locsHtml = isPinned
      ? '<div class="coords-box"><div class="coords-title">Coordinates (' + validLocs.length + ')</div>' +
        validLocs.map((l) => '<div class="coord-row"><div class="coord-info"><strong>' + l.name + '</strong> <span class="mono" style="color:#94a3b8">' + l.coords + '</span></div><button onclick="copyCoords(\'' + l.coords + '\', this)">Copy Coords</button></div>').join("") + '</div>'
      : '<div style="margin-top:0.4rem;"><button onclick="prefillModal(\'' + ev.id + '\')" style="font-size:0.7rem;padding:0.25rem 0.5rem;">+ Add Coords</button></div>';
    const linkHtml = ev.link ? '<a href="' + ev.link + '" target="_blank" rel="noopener">Details &rarr;</a>' : "";

    return '<article class="' + (isPinned ? "has-coords" : "") + '"><div>' +
      '<div class="card-top"><span class="badge ' + st.cls + '">' + st.label + '</span><span class="meta">' + (ev.region || "Global") + ' &bull; ' + (ev.source || "Community") + '</span></div>' +
      '<div class="title-row"><img class="poke-sprite" src="' + sprite + '" alt="" loading="lazy" /><h2>' + ev.title + '</h2></div>' +
      '<div class="desc">' + (ev.description || "") + '</div>' +
      '<div class="time-grid"><div class="time-box"><div class="t-lbl">Venue (' + ev.local_timezone + ')</div><div class="mono">' + formatTz(ev.start_utc, ev.local_timezone || "UTC", ev.local_timezone) + '</div><div class="mono" style="color:#94a3b8">to ' + formatTz(ev.end_utc, ev.local_timezone || "UTC", ev.local_timezone) + '</div></div>' +
      '<div class="time-box user-tz"><div class="t-lbl">Your Selected Time</div><div class="mono">' + formatTz(ev.start_utc, tz, ev.local_timezone) + '</div><div class="mono" style="color:#6ee7b7">to ' + formatTz(ev.end_utc, tz, ev.local_timezone) + '</div></div></div>' +
      locsHtml + '</div><div class="card-foot"><span>' + (ev.category || "Event") + '</span>' + linkHtml + '</div></article>';
  }).join("");
}

function updateClock() {
  $("clock-display").textContent = "Selected: " + new Intl.DateTimeFormat("en-GB", { timeZone: tzSelect.value, hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false, timeZoneName: "short" }).format(new Date());
}

document.querySelectorAll(".pill").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".pill").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeCat = btn.dataset.cat;
    renderEvents();
  });
});

$("open-modal-btn").addEventListener("click", () => $("event-modal").classList.remove("hidden"));
$("close-modal-btn").addEventListener("click", () => $("event-modal").classList.add("hidden"));

$("json-gen-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const title = $("ev-title").value.trim(), region = $("ev-region").value.trim(), tz = $("ev-tz").value, off = TZ_OFFSETS[tz] || "+00:00";
  const locations = $("ev-locs").value.trim() ? $("ev-locs").value.trim().split("\n").map((l) => { const p = l.split("|").map((s) => s.trim()); return { name: p.at(0) || "Spot", coords: p.at(1) || "" }; }) : new Array();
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
  catch (err) { $("event-count").textContent = "Failed to load data/events.json"; }
  renderEvents(); updateClock();
  setInterval(() => { renderEvents(); updateClock(); }, 30000);
}

[tzSelect, statusSelect, hideLong].forEach((el) => el.addEventListener("change", () => { renderEvents(); updateClock(); }));
searchInput.addEventListener("input", renderEvents);
loadFullDex();
init();
