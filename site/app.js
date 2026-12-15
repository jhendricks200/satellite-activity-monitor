// Facility Change Monitor. Reads data.json (written by build_site.py) and fills the page.
// Plain HTML, CSS and JavaScript, no libraries.

const $ = (id) => document.getElementById(id);
const MONTHS = ["January", "February", "March", "April", "May", "June", "July",
  "August", "September", "October", "November", "December"];
const SHORT_MONTHS = MONTHS.map((name) => name.slice(0, 3));
const VIEWS = ["overview", "monitor", "model", "scorecard", "validation", "method"];

// Real center coordinates and exact displayed image ground width (km) from sites.json & build_site.py.
const SITE_GEO = {
  alabuga: { lat: "55.82°N", lon: "52.03°E", widthKm: 8.90 },
  tuapse_refinery: { lat: "44.10°N", lon: "39.10°E", widthKm: 3.60 },
  shahroud_missile: { lat: "36.22°N", lon: "55.31°E", widthKm: 5.00 },
  eaton_fire: { lat: "34.20°N", lon: "118.09°W", widthKm: 20.43 },
  palisades_fire: { lat: "34.08°N", lon: "118.59°W", widthKm: 21.46 },
  yelabuga_control: { lat: "55.76°N", lon: "52.06°E", widthKm: 5.07 },
  solar_orion: { lat: "31.06°N", lon: "96.88°W", widthKm: 13.47 },
  solar_gemini: { lat: "36.45°N", lon: "114.77°W", widthKm: 7.56 },
};

function monthName(month) {
  const [year, number] = month.split("-");
  return `${MONTHS[Number(number) - 1]} ${year}`;
}
const shortMonth = (month) => `${SHORT_MONTHS[Number(month.slice(5)) - 1]} ${month.slice(0, 4)}`;
const number = (value, digits = 0) =>
  value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
const percent = (share, digits = 0) => `${number(share * 100, digits)}%`;
const scenesAndDates = (site) => `${number(site.scenes_used)} satellite scenes` +
  (site.dates_used === site.scenes_used ? "" : ` on ${number(site.dates_used)} dates`);

function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

function svgEl(tag, attributes = {}, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function table(headers, rows) {
  const head = el("thead", {}, el("tr", {}, ...headers.map((h) => el("th", {}, h))));
  const body = el("tbody", {}, ...rows.map((row) => el("tr", {}, ...row.map((cell) =>
    cell instanceof Node ? cell : el("td", {}, String(cell))))));
  return el("div", { class: "table-wrap" }, el("table", {}, head, body));
}

const win = (text) => el("td", { class: "win nowrap" }, text);
const nowrapCell = (text) => el("td", { class: "nowrap" }, text);
function f1Cell(value, isWinner = false) {
  const td = el("td", { class: `metric-bar nowrap${isWinner ? " win" : ""}` }, number(value, 3));
  td.style.setProperty("--bar", `${Math.round(Math.max(0, Math.min(1, value)) * 84)}%`);
  return td;
}

// ---- Dark / Light Theme Toggle -------------------------------------------
function initTheme() {
  const btn = $("theme-toggle");
  const label = $("theme-label");
  function sync() {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    btn.setAttribute("aria-pressed", String(isDark));
    label.textContent = isDark ? "Light" : "Dark";
  }
  btn.addEventListener("click", () => {
    const nextDark = document.documentElement.getAttribute("data-theme") !== "dark";
    if (nextDark) document.documentElement.setAttribute("data-theme", "dark");
    else document.documentElement.removeAttribute("data-theme");
    try { localStorage.setItem("fcm-theme", nextDark ? "dark" : "light"); } catch {}
    sync();
  });
  sync();
}

// ---- Multi-View Tabbed Router (eliminates endless vertical scroll) -------
const viewRefreshers = [];
function initRouter() {
  const sections = [...document.querySelectorAll("section.view")];
  const navLinks = [...document.querySelectorAll(".mast-nav a[data-nav]")];

  function activate(viewName, pushHash = false) {
    const target = VIEWS.includes(viewName) ? viewName : "overview";
    sections.forEach((sec) => { sec.hidden = sec.dataset.view !== target; });
    navLinks.forEach((a) => {
      if (a.dataset.nav === target) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    if (pushHash && location.hash !== `#${target}`) {
      try { history.pushState(null, "", `#${target}`); } catch { location.hash = target; }
    }
    window.scrollTo({ top: 0, behavior: "instant" });
    hideTip();
    requestAnimationFrame(() => viewRefreshers.forEach((fn) => fn()));
  }

  document.addEventListener("click", (event) => {
    const link = event.target.closest("a[data-nav]");
    if (!link) return;
    event.preventDefault();
    activate(link.dataset.nav, true);
  });

  window.addEventListener("hashchange", () => {
    const hash = location.hash.replace(/^#/, "");
    activate(hash || "overview", false);
  });

  const initial = location.hash.replace(/^#/, "");
  activate(VIEWS.includes(initial) ? initial : "overview", false);
}

// ---- Cartographic Scale Bar + North Arrow --------------------------------
function buildScaleHud(widthKm, renderedPx) {
  const candidates = [0.5, 1, 2, 5, 10];
  let chosen = candidates[0];
  for (const km of candidates) {
    const px = (km / widthKm) * renderedPx;
    if (px >= 56 && px <= 120) { chosen = km; break; }
    if (px < 56) chosen = km;
  }
  const barPx = Math.max(36, Math.min(120, Math.round((chosen / widthKm) * renderedPx)));
  const label = chosen < 1 ? `${chosen * 1000} m` : `${chosen} km`;
  const wrap = el("span", { class: "scale-bar-wrap" },
    el("span", {}, label),
    el("span", { class: "scale-bar-line", style: `width:${barPx}px` }),
  );
  const northSvg = svgEl("svg", { viewBox: "0 0 10 12", width: "9", height: "11", "aria-hidden": "true" });
  northSvg.append(svgEl("path", { d: "M5 1L8.5 10L5 8L1.5 10Z", fill: "currentColor" }));
  const north = el("span", { class: "scale-north" }, "N", northSvg);
  return [wrap, north];
}

// ---- Before/after viewer with pointer capture & keyboard range sync ------
function makeViewer(figure, size, layerNames, siteKey) {
  const stage = el("div", { class: "stage" });
  stage.style.aspectRatio = `${size[0]} / ${size[1]}`;
  stage.style.width = `min(100%, calc((100vh - var(--mast-h) - 84px) * ${size[0] / size[1]}))`;

  const before = el("img", { alt: "", width: size[0], height: size[1], draggable: "false" });
  const after = el("img", { alt: "", width: size[0], height: size[1], draggable: "false" });
  const layers = Object.fromEntries(layerNames.map((name) =>
    [name, el("img", { class: "layer-img", alt: "", width: size[0], height: size[1], draggable: "false" })]));
  const afterSide = el("div", { class: "after-side" }, after, ...Object.values(layers));

  const knobSvg = svgEl("svg", { viewBox: "0 0 16 16", width: "16", height: "16", "aria-hidden": "true" });
  knobSvg.append(
    svgEl("path", { d: "M5.5 4.5 2 8l3.5 3.5M10.5 4.5 14 8l-3.5 3.5", fill: "none", stroke: "currentColor", "stroke-width": "1.6", "stroke-linecap": "round", "stroke-linejoin": "round" }),
  );
  const divider = el("div", { class: "divider" }, el("span", { class: "divider-knob" }, knobSvg));
  const leftTag = el("span", { class: "tag left" });
  const rightTag = el("span", { class: "tag right" });

  const geo = SITE_GEO[siteKey];
  const hud = el("div", { class: "stage-hud", "aria-hidden": "true" });
  const scaleEl = el("div", { class: "scale-hud" });
  if (geo) {
    hud.append(el("span", { class: "stage-coords" }, `${geo.lat}, ${geo.lon}`), scaleEl);
  }

  const slider = el("input", {
    type: "range", min: "0", max: "100", value: "30", step: "0.5",
    "aria-label": "Move the divider between the earlier and the later picture",
  });

  let split = 30;
  function applySplit(pct) {
    split = Math.max(0, Math.min(100, pct));
    slider.value = String(split);
    afterSide.style.clipPath = `inset(0 0 0 ${split}%)`;
    const width = stage.clientWidth;
    if (width > 0) divider.style.transform = `translate3d(${(split / 100) * width - 1}px, 0, 0)`;
  }

  function updateScale() {
    const width = stage.clientWidth;
    if (!width) return;
    if (geo) scaleEl.replaceChildren(...buildScaleHud(geo.widthKm, width));
    applySplit(split);
  }

  let dragging = false;
  let activePointerId = null;
  function setFromClientX(clientX) {
    const rect = stage.getBoundingClientRect();
    if (rect.width <= 0) return;
    applySplit(((clientX - rect.left) / rect.width) * 100);
  }
  const onMove = (event) => {
    if (!dragging || (activePointerId !== null && event.pointerId !== activePointerId)) return;
    setFromClientX(event.clientX);
  };
  const endDrag = () => {
    if (!dragging) return;
    dragging = false;
    stage.classList.remove("dragging");
    if (activePointerId !== null) {
      try { if (stage.hasPointerCapture(activePointerId)) stage.releasePointerCapture(activePointerId); } catch {}
    }
    activePointerId = null;
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", endDrag);
    window.removeEventListener("pointercancel", endDrag);
  };
  stage.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 && event.pointerType === "mouse") return;
    dragging = true;
    activePointerId = event.pointerId;
    try { stage.setPointerCapture(event.pointerId); } catch {}
    stage.classList.add("dragging");
    setFromClientX(event.clientX);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", endDrag);
    window.addEventListener("pointercancel", endDrag);
    event.preventDefault();
  });
  slider.addEventListener("input", () => applySplit(Number(slider.value)));

  stage.append(before, afterSide, divider, leftTag, rightTag, hud, slider);
  const caption = el("figcaption", {}, "Drag across the picture to compare, or use arrow keys when focused. Sentinel-2 imagery, 10 metres a pixel.");
  figure.replaceChildren(stage, caption);

  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(updateScale).observe(stage);
  }
  viewRefreshers.push(updateScale);
  requestAnimationFrame(updateScale);

  return {
    show({ beforeImage, beforeLabel, afterImage, afterLabel, layerImages = {}, alt }) {
      before.src = beforeImage;
      after.src = afterImage;
      before.alt = alt || "";
      leftTag.textContent = beforeLabel;
      rightTag.textContent = afterLabel;
      for (const [name, image] of Object.entries(layers)) {
        if (layerImages[name]) image.src = layerImages[name];
        image.classList.toggle("hidden", !layerImages[name]);
      }
      requestAnimationFrame(updateScale);
    },
    setLayerVisible(name, visible) { layers[name].style.display = visible ? "" : "none"; },
    setLayerOpacity(name, opacity) {
      layers[name].style.display = opacity === 0 ? "none" : "";
      layers[name].style.opacity = String(opacity);
    },
  };
}

// ---- Linked facts strip (switches directly to target view) ---------------
function renderTiles(data) {
  const site = data.monitored[0];
  const july2026 = site.frames.find((f) => f.month === "2026-07") || site.frames[site.frames.length - 1];
  const eaton = data.checked.find((s) => s.key === "eaton_fire");
  const control = data.checked.find((s) => s.key === "yelabuga_control");
  const desert = data.monitored.find((s) => s.key === "shahroud_missile");
  const network = data.comparison_b.eaton_fire.network;
  const farms = data.versions.solar.all_four_farms;
  const solarRuns = [
    farms["V3 Prithvi tiny"].f1,
    farms["V4 Prithvi 100M"].f1,
    ...Object.values(data.versions.on_card).map((run) => run.track_s.all_test_pixels["own weights"].f1),
  ];
  const tiles = [
    [number(site.scenes_used), `satellite scenes of Alabuga since ${site.before.month.slice(0, 4)}. ${number(july2026.hectares_so_far, 1)} ha detected by July 2026 (${number(site.flagged_hectares, 1)} ha through ${monthName(site.last_month)})`, "monitor", ""],
    [number(eaton.truth_check.f1, 2), "F1 at a blind wildfire test, scored pixel by pixel against the official perimeter", "validation", "tone-good"],
    [`${number(control.flagged_percent, 2)}%`, "of the no-change control town flagged across 54 monthly pictures (1% pre-set limit)", "scorecard", "tone-good"],
    ["Rejected", `A trained neural network scored F1 ${number(network.f1, 2)} on the same blind fire test, so it was excluded`, "model", "tone-miss"],
    [`${number(desert.flagged_hectares)} ha`, "flagged at Shahroud, a bare-desert site where imagery shows new buildings. Kept on the page as a known miss", "scorecard", "tone-miss"],
    [`${number(Math.min(...solarRuns), 2)} to ${number(Math.max(...solarRuns), 2)}`, `F1 on four unseen solar farms across ${solarRuns.length} fine-tuned Prithvi runs, versus ${number(farms["V1, cropland filter off"].f1, 2)} for the simple detector`, "model", ""],
  ];
  $("tiles").replaceChildren(...tiles.map(([big, what, view, tone]) =>
    el("div", { class: `fact ${tone}`.trim() },
      el("a", { class: "fact-link", href: `#${view}`, "data-nav": view },
        el("dt", {}, el("span", {}, big), el("span", { class: "fact-arrow", "aria-hidden": "true" }, "→")),
        el("dd", {}, what),
      ),
    )));
}

// ---- Opening cover: native-scale playback + cartographic HUD -------------
function renderCover(site) {
  const sameMonth = site.frames.filter((frame) => frame.month.slice(5) === site.before.month.slice(5));
  const steps = [{ month: site.before.month, image: site.before.image }, ...sameMonth];
  const pictures = steps.map((step, i) => {
    const alt = i ? "" : `Satellite pictures of ${site.name}, every ${monthName(step.month).split(" ")[0]} from ${steps[0].month.slice(0, 4)} to ${steps[steps.length - 1].month.slice(0, 4)}`;
    const layer = el("div", { class: "cover-frame" },
      el("img", { src: step.image, alt, width: site.size[0], height: site.size[1] }));
    if (step.overlay) layer.append(el("img", { src: step.overlay, alt: "", width: site.size[0], height: site.size[1] }));
    return layer;
  });
  const pictureBox = $("cover-picture");
  pictureBox.prepend(...pictures);
  const geo = SITE_GEO[site.key];
  $("cover-place").textContent = site.name;
  $("cover-credit").textContent = geo
    ? `${geo.lat}, ${geo.lon} · Sentinel-2, 10 m/px`
    : "Sentinel-2 imagery, 10 metres a pixel";

  function updateCoverScale() {
    if (!geo) return;
    const rect = pictureBox.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const imgRatio = site.size[0] / site.size[1];
    const boxRatio = rect.width / rect.height;
    const renderedImgWidth = boxRatio > imgRatio ? rect.height * imgRatio : rect.width;
    $("cover-scale").replaceChildren(...buildScaleHud(geo.widthKm, renderedImgWidth));
  }
  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(updateCoverScale).observe(pictureBox);
  }
  viewRefreshers.push(updateCoverScale);
  requestAnimationFrame(updateCoverScale);

  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

  let shown = 0;
  let timer = null;
  const playButton = el("button", { type: "button", class: "cover-play" }, "Play");
  const yearButtons = steps.map((step, i) => {
    const button = el("button", { type: "button", "aria-pressed": "false" }, step.month.slice(0, 4));
    button.addEventListener("click", () => { stop(); show(i); });
    return button;
  });
  $("cover-years").replaceChildren(playButton, ...yearButtons);

  function show(index) {
    shown = index;
    const step = steps[index];
    pictures.forEach((picture, i) => picture.classList.toggle("on", i <= index));
    yearButtons.forEach((button, i) => button.setAttribute("aria-pressed", i === index));
    $("cover-year").textContent = step.month.slice(0, 4);
    $("cover-readout").textContent = index
      ? `${number(step.hectares_so_far, 1)} hectares changed since ${monthName(steps[0].month)} (estimated)`
      : "The reference picture. Change is measured from here.";
    const pct = steps.length > 1 ? (index / (steps.length - 1)) * 100 : 100;
    $("cover-progress").style.width = `${pct}%`;
    if (!timer) playButton.textContent = index === steps.length - 1 ? "Replay" : "Play";
  }
  function stop() {
    clearInterval(timer);
    timer = null;
    playButton.textContent = shown === steps.length - 1 ? "Replay" : "Play";
  }
  function play() {
    if (shown === steps.length - 1) show(0);
    playButton.textContent = "Pause";
    timer = setInterval(() => {
      show(shown + 1);
      if (shown === steps.length - 1) stop();
    }, 1400);
  }
  playButton.addEventListener("click", () => (timer ? stop() : play()));

  if (reducedMotion.matches) { show(steps.length - 1); return; }
  show(0);
  const loading = [...pictureBox.querySelectorAll("img")].map((image) => image.decode().catch(() => {}));
  Promise.all(loading).then(play);
}

// ---- Monitored sites -----------------------------------------------------
function renderMonitored(sites) {
  let viewer;
  let currentSite = sites[0];
  let currentFrameIndex = 0;
  let overlayOpacity = 1;
  let playTimer = null;

  const playBtn = $("monitor-play");
  function stopPlay() {
    clearInterval(playTimer);
    playTimer = null;
    playBtn.textContent = "Play";
  }
  function startPlay() {
    if (currentFrameIndex >= currentSite.frames.length - 1) showFrame(currentSite, 0);
    playBtn.textContent = "Pause";
    playTimer = setInterval(() => {
      if (currentFrameIndex + 1 >= currentSite.frames.length) { stopPlay(); return; }
      showFrame(currentSite, currentFrameIndex + 1);
    }, 1300);
  }
  playBtn.addEventListener("click", () => (playTimer ? stopPlay() : startPlay()));

  function showFrame(site, index) {
    currentFrameIndex = index;
    const frame = site.frames[index];
    viewer.show({
      beforeImage: site.before.image, beforeLabel: monthName(site.before.month),
      afterImage: frame.image, afterLabel: monthName(frame.month),
      layerImages: { change: frame.overlay },
      alt: `Satellite pictures of ${site.name}: ${monthName(site.before.month)} and ${monthName(frame.month)}`,
    });
    viewer.setLayerOpacity("change", overlayOpacity);
    $("monitor-readout").textContent =
      `${number(frame.hectares_so_far, 1)} hectares changed by ${monthName(frame.month)} (estimated)`;
    [...$("monitor-frames").children].forEach((button, i) => button.setAttribute("aria-pressed", i === index));
    $("monitor-scenes").replaceChildren(...frame.scenes.map((id) => el("li", {}, id)));
    renderTimeline(site, frame.month, (clickedMonth) => {
      stopPlay();
      let target = site.frames.findIndex((f) => f.month >= clickedMonth);
      if (target < 0) target = site.frames.length - 1;
      showFrame(site, target);
    });
  }

  function showSite(siteIndex) {
    stopPlay();
    const site = sites[siteIndex];
    currentSite = site;
    [...$("monitor-tabs").children].forEach((tab, i) => tab.setAttribute("aria-selected", i === siteIndex));
    $("monitor-name").textContent = site.name;
    $("monitor-what").textContent = site.what;
    viewer = makeViewer($("monitor-viewer"), site.size, ["change"], site.key);
    $("monitor-frames").replaceChildren(...site.frames.map((frame, index) => {
      const button = el("button", { type: "button" }, shortMonth(frame.month));
      button.addEventListener("click", () => { stopPlay(); showFrame(site, index); });
      return button;
    }));
    $("monitor-winter").textContent = site.skips_winter
      ? "Snow hides the ground from November to March (shaded gaps), so change over winter is dated to April."
      : "Every month of the year is used at this site.";
    $("monitor-sources").replaceChildren(...site.sources.map((source) =>
      el("li", {}, el("a", { href: source.url, rel: "noopener" }, source.title), `. ${source.by}, ${source.date}.`)));
    $("monitor-table").replaceChildren(table(["Estimated month", "Hectares"],
      site.timeline.filter((row) => row.hectares > 0).map((row) => [monthName(row.month), number(row.hectares, 1)])));
    const sameSeason = site.frames.map((frame) => frame.month.slice(5)).lastIndexOf(site.before.month.slice(5));
    showFrame(site, sameSeason >= 0 ? sameSeason : site.frames.length - 1);
  }

  $("monitor-tabs").replaceChildren(...sites.map((site, index) => {
    const tab = el("button", { type: "button", role: "tab" }, site.name.split(",")[0]);
    tab.addEventListener("click", () => showSite(index));
    return tab;
  }));

  const modeButtons = [...$("monitor-overlay-mode").querySelectorAll("button")];
  modeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      overlayOpacity = Number(btn.dataset.opacity);
      modeButtons.forEach((b) => b.setAttribute("aria-pressed", b === btn));
      viewer.setLayerOpacity("change", overlayOpacity);
    });
  });

  showSite(0);
}

// ---- Timeline: one bar per observed month, snow gaps + clickable jump ----
function renderTimeline(site, uptoMonth, onSelectMonth) {
  const rows = site.timeline;
  if (site.flagged_hectares === 0) {
    $("monitor-chart").replaceChildren(el("p", { class: "empty" },
      "The detector flagged nothing at this site. The scorecard explains why."));
    return;
  }
  const width = 520, height = 200, left = 32, bottom = 36, top = 22;
  const barSpace = (width - left) / rows.length;
  const barWidth = Math.max(3, barSpace - 2);
  const peak = Math.max(...rows.map((row) => row.hectares));
  const step = peak > 100 ? 50 : peak > 40 ? 20 : peak > 10 ? 10 : peak > 4 ? 2 : 1;
  const topValue = Math.ceil(peak / step) * step;
  const y = (value) => top + (height - top - bottom) * (1 - value / topValue);
  const svg = svgEl("svg", {
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": "Bar chart of hectares of change by estimated month. Click any month to jump to its frame. The same numbers are in the table below.",
  });
  const add = (tag, attributes, text) => {
    const node = svgEl(tag, attributes, text);
    svg.append(node);
    return node;
  };

  for (let value = 0; value <= topValue; value += step) {
    add("line", { class: "grid", x1: left, x2: width, y1: y(value), y2: y(value) });
    add("text", { x: left - 6, y: y(value) + 4, "text-anchor": "end" }, value);
  }

  let snowLabelPlaced = false;
  if (site.skips_winter) {
    rows.forEach((row, index) => {
      if (index === 0) return;
      const prev = rows[index - 1].month;
      const prevNum = Number(prev.slice(0, 4)) * 12 + Number(prev.slice(5));
      const curNum = Number(row.month.slice(0, 4)) * 12 + Number(row.month.slice(5));
      if (curNum - prevNum > 1) {
        const xGap = left + index * barSpace - 2;
        add("rect", { class: "snow-band", x: xGap, y: top, width: 4, height: height - top - bottom });
        if (!snowLabelPlaced) {
          add("text", { class: "snow-label", x: xGap + 4, y: top - 7 }, "Shaded vertical gaps: Nov-Mar snow");
          snowLabelPlaced = true;
        }
      }
    });
  }

  let cursorX = null;
  rows.forEach((row, index) => {
    const x = left + index * barSpace + 1;
    const barTop = y(row.hectares);
    if (row.month <= uptoMonth) cursorX = x + barWidth + 1;
    const hit = add("rect", {
      class: "hit", x: x - 1, y: top, width: barSpace, height: height - top - bottom, tabindex: "0",
      role: "button",
      "aria-label": `${monthName(row.month)}: ${number(row.hectares, 1)} hectares. Click to jump near this month.`,
    });
    const labelText = `${monthName(row.month)}: ${number(row.hectares, 1)} ha`;
    hit.addEventListener("pointermove", (event) => showTip(event.clientX, event.clientY, labelText));
    hit.addEventListener("pointerleave", hideTip);
    hit.addEventListener("focus", () => {
      const box = hit.getBoundingClientRect();
      showTip(box.x + box.width / 2, box.y + 4, labelText);
    });
    hit.addEventListener("blur", hideTip);
    hit.addEventListener("click", () => onSelectMonth && onSelectMonth(row.month));
    hit.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        if (onSelectMonth) onSelectMonth(row.month);
      }
    });

    add("rect", {
      class: row.month <= uptoMonth ? "bar" : "bar later",
      x, y: barTop, width: barWidth,
      height: Math.max(0, height - bottom - barTop),
      rx: Math.min(2, barWidth / 2), "pointer-events": "none",
    });
    if (row.hectares === peak) {
      add("text", { class: "value", x: x + barWidth / 2, y: barTop - 5, "text-anchor": "middle" },
        `${number(row.hectares, peak < 10 ? 1 : 0)} ha`);
    }
    const year = row.month.slice(0, 4);
    const startsYear = index === 0 || rows[index - 1].month.slice(0, 4) !== year;
    const monthsShown = rows.filter((other) => other.month.slice(0, 4) === year).length;
    if (startsYear && (index > 0 || monthsShown >= 4)) {
      add("line", { class: "grid", x1: x - 1, x2: x - 1, y1: height - bottom, y2: height - bottom + 6 });
      add("text", { x: x + 1, y: height - bottom + 19 }, year);
    }
  });

  if (cursorX !== null && uptoMonth < rows[rows.length - 1].month) {
    add("line", { class: "cursor-line", x1: cursorX, x2: cursorX, y1: top, y2: height - bottom });
  }
  $("monitor-chart").replaceChildren(svg);
}

function showTip(x, y, text) {
  const tip = $("tip");
  tip.textContent = text;
  const clampedX = Math.max(84, Math.min(window.innerWidth - 84, x));
  const clampedY = Math.max(44, y);
  tip.style.left = `${clampedX}px`;
  tip.style.top = `${clampedY}px`;
  tip.hidden = false;
}
function hideTip() { $("tip").hidden = true; }

// ---- Theme-aware inline SVG 2-panel model comparison plot ----------------
function renderModelVisual(v) {
  const farms = v.solar.all_four_farms, guard = v.guard, card = v.on_card, own = "own weights";
  const rows = [
    { label: "Detector as it stood", sub: "No training", solar: farms["V1, cropland filter off"].f1, fire: guard.eaton_fire.V1.f1, kind: "rule" },
    { label: "Revised detector", sub: "No training", solar: farms.V2.f1, fire: guard.eaton_fire.V2.f1, kind: "rule" },
    { label: "Prithvi tiny (CPU)", sub: "6.4M weights", solar: farms["V3 Prithvi tiny"].f1, fire: guard.eaton_fire["V3 Prithvi tiny (solar weights)"].f1, kind: "prithvi" },
    { label: "Prithvi tiny (L4 GPU)", sub: "Same seed, 2nd run", solar: card.tiny.track_s.all_test_pixels[own].f1, fire: card.tiny.guard.eaton_fire.f1, kind: "prithvi" },
    { label: "Prithvi 100M (CPU)", sub: "89M weights", solar: farms["V4 Prithvi 100M"].f1, fire: guard.eaton_fire["V4 Prithvi 100M (solar weights)"].f1, kind: "prithvi" },
    { label: "Prithvi 300M (L4 GPU)", sub: "308M weights", solar: card["300M"].track_s.all_test_pixels[own].f1, fire: card["300M"].guard.eaton_fire.f1, kind: "prithvi" },
  ];

  const width = 940, rowH = 40, topPad = 52, bottomPad = 34;
  const height = topPad + rows.length * rowH + bottomPad;
  const labelW = 205, gap = 82, rightPad = 48;
  const panelW = (width - labelW - gap - rightPad) / 2;
  const p1X = labelW, p2X = labelW + panelW + gap;
  const xPos = (startX, val) => startX + val * panelW;

  const svg = svgEl("svg", {
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": "Two-panel comparison of F1 scores across six detector versions on four unseen solar farms versus the blind Eaton Fire test.",
  });
  const add = (tag, attrs, text) => {
    const n = svgEl(tag, attrs, text);
    svg.append(n);
    return n;
  };

  add("text", { class: "mv-head", x: p1X, y: 18 }, "Four unseen solar farms (F1)");
  add("text", { class: "mv-head", x: p2X, y: 18 }, "Eaton Fire blind guard (F1)");

  const tinyMin = Math.min(rows[2].solar, rows[3].solar);
  const tinyMax = Math.max(rows[2].solar, rows[3].solar);
  add("rect", {
    class: "mv-spread",
    x: xPos(p1X, tinyMin), y: topPad + 2 * rowH - 12,
    width: xPos(p1X, tinyMax) - xPos(p1X, tinyMin), height: 4 * rowH - 8,
  });
  add("text", {
    class: "mv-spread-label",
    x: xPos(p1X, (tinyMin + tinyMax) / 2), y: topPad + rows.length * rowH + 22,
    "text-anchor": "middle",
  }, `Tiny run spread (${number(tinyMin, 2)} to ${number(tinyMax, 2)})`);

  for (const startX of [p1X, p2X]) {
    for (const tick of [0, 0.25, 0.5, 0.75, 1]) {
      const tx = xPos(startX, tick);
      add("line", {
        class: tick === 0 ? "mv-axis" : "mv-grid",
        x1: tx, x2: tx, y1: topPad - 10, y2: topPad + rows.length * rowH - 6,
      });
      add("text", { class: "mv-tick", x: tx, y: topPad - 16, "text-anchor": "middle" }, tick.toFixed(2));
    }
  }

  add("line", { class: "mv-sep", x1: 0, x2: width - 8, y1: topPad + 2 * rowH - 14, y2: topPad + 2 * rowH - 14 });

  rows.forEach((row, i) => {
    const cy = topPad + i * rowH + 8;
    add("text", { class: "mv-row-title", x: 0, y: cy + 1 }, row.label);
    add("text", { class: "mv-row-sub", x: 0, y: cy + 16 }, row.sub);

    const drawStem = (startX, val, stemClass, dotClass) => {
      const xEnd = xPos(startX, val);
      add("line", { class: stemClass, x1: startX, x2: xEnd, y1: cy + 5, y2: cy + 5 });
      add("circle", { class: dotClass, cx: xEnd, cy: cy + 5, r: "5" });
      add("text", { class: "mv-val", x: xEnd + 9, y: cy + 9, "text-anchor": "start" }, number(val, 3));
    };

    drawStem(p1X, row.solar, row.kind === "prithvi" ? "mv-stem-solar" : "mv-stem-rule", row.kind === "prithvi" ? "mv-dot-solar" : "mv-dot-rule");
    drawStem(p2X, row.fire, row.kind === "rule" ? "mv-stem-fire-rule" : "mv-stem-fire-miss", row.kind === "rule" ? "mv-dot-fire-rule" : "mv-dot-fire-miss");
  });

  const caption = el("figcaption", {},
    "Specialist versus generalist at a glance. Fine-tuned Prithvi scores 0.83 to 0.91 F1 on unseen solar farms (green) where rule-based detectors miss, yet drops to 0.00 to 0.15 F1 on a blind wildfire burn scar (red). The yellow band shows two runs of the smallest Prithvi model (0.830 vs 0.901): run-to-run variation is larger than scaling from 6.4M to 308M weights.");
  $("model-visual").replaceChildren(svg, caption);
}

// ---- Scorecard -----------------------------------------------------------
function renderScorecard(data) {
  const site = (key) => data.checked.find((s) => s.key === key);
  const eaton = site("eaton_fire"), palisades = site("palisades_fire"), control = site("yelabuga_control");
  const withinOneMonth = (check) => {
    const [year, month] = check.truth_month.split("-").map(Number);
    const next = `${month === 12 ? year + 1 : year}-${String(month === 12 ? 1 : month + 1).padStart(2, "0")}`;
    const total = Object.values(check.hits_by_month).reduce((a, b) => a + b, 0);
    return ((check.hits_by_month[check.truth_month] || 0) + (check.hits_by_month[next] || 0)) / total;
  };
  const fireRow = (label, check) => [
    label,
    nowrapCell(number(check.precision, 3)),
    nowrapCell(number(check.recall, 3)),
    f1Cell(check.f1, true),
    nowrapCell(percent(check.false_positive_rate, 2)),
    nowrapCell(percent(withinOneMonth(check))),
  ];
  $("score-fire").replaceChildren(table(
    ["Site", "Precision", "Recall", "F1", "False alarms", "Within 1 mo."],
    [fireRow("Eaton, blind", eaton.truth_check), fireRow("Palisades", palisades.truth_check)]));

  $("score-control").replaceChildren(
    el("span", { class: "figure" }, `${number(control.flagged_percent, 2)}%`),
    el("p", {}, `of the control area was flagged as changed: ${number(control.flagged_hectares, 1)} of ${number(control.site_hectares)} hectares, over ${control.months_used} monthly pictures. The bar set beforehand was 1%.`));

  const desert = data.monitored.find((s) => s.key === "shahroud_missile");
  $("score-desert").replaceChildren(
    el("span", { class: "figure" }, `${number(desert.flagged_hectares)} ha`),
    el("p", {}, `flagged across ${number(desert.site_hectares)} hectares, over ${desert.months_used} monthly pictures from ${number(desert.scenes_used)} satellite scenes.`));

  const solar = data.construction;
  const solarRow = (label, scores) => [
    label,
    nowrapCell(`${number(scores.truth_hectares_on_grid)} ha`),
    nowrapCell(`${number(scores.hit_hectares, 1)} ha`),
    nowrapCell(percent(scores.recall, 1)),
    nowrapCell(`${number(scores.false_alarm_hectares, 1)} ha`),
  ];
  $("score-construction").replaceChildren(table(
    ["Site", "Built", "Found", "Share found", "Flagged outside"],
    [solarRow("Orion II, Texas", solar.solar_orion.headline_filter_on),
     solarRow("Gemini, Nevada", solar.solar_gemini.headline_filter_on)]));
  const loose = solar.solar_orion.secondary_filter_off, strict = solar.solar_orion.headline_filter_on;
  $("score-construction-note").textContent =
    `Two farms of one kind of construction in one country. Of the ${number(strict.hit_hectares, 1)} hectares found in Texas, `
    + `${percent(strict.hits_dated_in_truth_window)} were dated inside the three years ending with the farm's first year of operation, `
    + `which is too little ground to call a dating result. A second setting was also fixed in advance, with the crop field filter off: `
    + `it found ${number(loose.hit_hectares, 1)} hectares in Texas and flagged ${number(loose.false_alarm_hectares, 1)} outside the farm, `
    + `and changed nothing in Nevada. No setting was changed after the scores were seen.`;

  renderVersions(data.versions);

  const a = data.comparison_a, b = data.comparison_b;
  const f1 = (scores) => number(scores.f1, 3);
  $("score-network").replaceChildren(table(
    ["Test", "Simpler detector", "Neural network"],
    [
      ["Its own benchmark: 10 OSCD test pairs, F1", f1Cell(a.baseline_pair_mode.all_test_pixels.f1, false), f1Cell(a.network.all_test_pixels.f1, true)],
      ["Eaton Fire, blind, F1", f1Cell(b.eaton_fire.baseline_full.f1, true), f1Cell(b.eaton_fire.network.f1, false)],
      ["Palisades Fire, F1", f1Cell(b.palisades_fire.baseline_full.f1, true), f1Cell(b.palisades_fire.network.f1, false)],
      ["No-change control, area flagged (lower is better)", win(`${number(b.yelabuga_control.baseline_full.flagged_percent, 2)}%`), nowrapCell(`${number(b.yelabuga_control.network.flagged_percent, 2)}%`)],
    ]));

  const gap = data.reflectance_gap;
  $("score-gap").replaceChildren(table(
    ["Site", "Top-of-atmosphere F1", "Surface reflectance F1"],
    [["Palisades Fire", nowrapCell(f1(gap.palisades_fire.scores.network_l1c)), nowrapCell(f1(gap.palisades_fire.scores.network_l2a))],
     ["Eaton Fire", nowrapCell(f1(gap.eaton_fire.scores.network_l1c)), nowrapCell(f1(gap.eaton_fire.scores.network_l2a))]]),
    el("p", { class: "note" }, "The network's score roughly halves on the imagery the monitor uses. It is weak either way, so the mismatch does not change the decision. Two sites and one kind of change: this is a measurement, not a general rule."));
}

// ---- Three versions on unseen sites --------------------------------------
function renderVersions(v) {
  renderModelVisual(v);

  const farms = v.solar.all_four_farms, cities = v.cities, guard = v.guard;
  const names = { v1: "V1, cropland filter off", v1on: "V1, cropland filter on", v2: "V2", v3: "V3 Prithvi tiny", v4: "V4 Prithvi 100M" };
  const f1 = (scores) => number(scores.f1, 3);
  const minutes = (seconds) => `${Math.round(seconds / 60)} min`;
  const own = "own weights", card = v.on_card;

  const solarScores = [
    farms[names.v1].f1, farms[names.v2].f1, farms[names.v3].f1, farms[names.v4].f1,
    card["300M"].track_s.all_test_pixels[own].f1, card.tiny.track_s.all_test_pixels[own].f1,
  ];
  const cityScores = [
    cities["V1 pair mode (Milestone 2)"].all_test_pixels.f1, cities["V2 pair mode"].all_test_pixels.f1,
    cities[names.v3].all_test_pixels.f1, cities[names.v4].all_test_pixels.f1,
    card["300M"].track_b.all_test_pixels[own].f1, card.tiny.track_b.all_test_pixels[own].f1,
  ];
  const fireScores = [
    guard.eaton_fire.V1.f1, guard.eaton_fire.V2.f1,
    guard.eaton_fire[`${names.v3} (solar weights)`].f1, guard.eaton_fire[`${names.v4} (solar weights)`].f1,
    card["300M"].guard.eaton_fire.f1, card.tiny.guard.eaton_fire.f1,
  ];
  const maxSolar = Math.max(...solarScores), maxCity = Math.max(...cityScores), maxFire = Math.max(...fireScores);

  const prithviRow = (label, size, name) => [
    label,
    nowrapCell(`${number(v.speed[size].weights / 1e6, 1)}M`),
    nowrapCell(`${minutes(v.training[size].solar.training_seconds)} · CPU`),
    f1Cell(farms[name].f1, farms[name].f1 === maxSolar),
    f1Cell(cities[name].all_test_pixels.f1, cities[name].all_test_pixels.f1 === maxCity),
    f1Cell(guard.eaton_fire[`${name} (solar weights)`].f1, guard.eaton_fire[`${name} (solar weights)`].f1 === maxFire),
    nowrapCell(`${number(guard.yelabuga_control[`${name} (solar weights)`].flagged_percent, 2)}%`),
  ];
  const cardRow = (label, run, weights) => [
    label,
    nowrapCell(`${number(weights / 1e6, 1)}M`),
    nowrapCell(`${minutes(run.training_seconds.solar)} · L4 GPU`),
    f1Cell(run.track_s.all_test_pixels[own].f1, run.track_s.all_test_pixels[own].f1 === maxSolar),
    f1Cell(run.track_b.all_test_pixels[own].f1, run.track_b.all_test_pixels[own].f1 === maxCity),
    f1Cell(run.guard.eaton_fire.f1, run.guard.eaton_fire.f1 === maxFire),
    nowrapCell(`${number(run.guard.yelabuga_control.flagged_percent, 2)}%`),
  ];

  $("score-versions").replaceChildren(table(
    ["Version", "Weights", "Training / test", "Solar, F1", "Cities, F1", "Eaton Fire, F1", "Control"],
    [
      ["Detector as it stood", nowrapCell("none"), nowrapCell("none"),
        f1Cell(farms[names.v1].f1, false), f1Cell(cities["V1 pair mode (Milestone 2)"].all_test_pixels.f1, false),
        f1Cell(guard.eaton_fire.V1.f1, guard.eaton_fire.V1.f1 === maxFire), nowrapCell(`${number(guard.yelabuga_control.V1.flagged_percent, 2)}%`)],
      ["Revised detector", nowrapCell("none"), nowrapCell("none"),
        f1Cell(farms[names.v2].f1, false), f1Cell(cities["V2 pair mode"].all_test_pixels.f1, false),
        f1Cell(guard.eaton_fire.V2.f1, false), nowrapCell(`${number(guard.yelabuga_control.V2.flagged_percent, 2)}%`)],
      prithviRow("Prithvi, smallest size, fine-tuned", "tiny", names.v3),
      prithviRow("Prithvi, mid size, fine-tuned", "100M", names.v4),
      cardRow("Prithvi, largest size, fine-tuned", card["300M"], 307518139),
      cardRow("Prithvi, smallest size, 2nd run", card.tiny, v.speed.tiny.weights),
    ]));

  const gap = (a, b) => number(Math.abs(a - b), 2);
  const runs = [farms[names.v3].f1, farms[names.v4].f1, card["300M"].track_s.all_test_pixels[own].f1, card.tiny.track_s.all_test_pixels[own].f1];
  $("score-sizes-note").textContent =
    `Size did not settle it. The mid size beat the smallest by ${number(farms[names.v4].f1 - farms[names.v3].f1, 3)} on solar farms, which met the bar of 0.05 written beforehand for trying the largest. `
    + `The largest then scored ${f1(card["300M"].track_s.all_test_pixels[own])}, below the mid size, on a rented ${card["300M"].device} card. `
    + `To check that card, the smallest size was trained again on it with the same code, pictures and starting seed. It scored ${f1(card.tiny.track_s.all_test_pixels[own])} on solar farms and ${f1(card.tiny.track_b.all_test_pixels[own])} on cities, `
    + `against ${f1(farms[names.v3])} and ${f1(cities[names.v3].all_test_pixels)} on processors. One training run therefore moves by about ${gap(card.tiny.track_s.all_test_pixels[own].f1, farms[names.v3].f1)} on solar farms `
    + `and ${gap(card.tiny.track_b.all_test_pixels[own].f1, cities[names.v3].all_test_pixels.f1)} on cities for reasons that have nothing to do with size, and the differences between sizes sit inside that spread. `
    + `What holds in every run: Prithvi scores between ${number(Math.min(...runs), 2)} and ${number(Math.max(...runs), 2)} on solar farms, far above both detectors, and finds almost none of a burn scar. `
    + `On city building change its runs span the small network's score, so no size is shown to beat it.`;
  $("score-versions-note").textContent =
    `Solar farms: all pixels of four unseen farms. The detector as it stood is shown with its better setting; as it runs at the monitored sites it scored ${f1(farms[names.v1on])}. `
    + `City building change: the 10 test cities of the OSCD benchmark, where the detectors are cut down to two pictures and Prithvi was fine-tuned on the benchmark's training cities. `
    + `The small network of the earlier experiment scored ${f1(cities["Small network (Milestone 2)"].all_test_pixels)} there. `
    + `At the fire and the control, Prithvi is the version trained on solar farms. The smallest and mid sizes were trained on four processor cores. `
    + `The last two rows were trained on a rented ${card["300M"].device} graphics card, which used about two compute units of an existing subscription and no new money.`;

  const farmRows = [
    ["Detector as it stood, as run at the monitored sites", farms[names.v1on]],
    ["Detector as it stood, crop field filter off", farms[names.v1]],
    ["Revised detector", farms[names.v2]],
    ["Prithvi, smallest size, fine-tuned", farms[names.v3]],
    ["Prithvi, mid size, fine-tuned", farms[names.v4]],
    ["Prithvi, largest size, fine-tuned", card["300M"].track_s.all_test_pixels[own]],
    ["Prithvi, smallest size, trained a second time", card.tiny.track_s.all_test_pixels[own]],
  ];
  const bestFarmF1 = Math.max(...farmRows.map(([, s]) => s.f1));
  $("score-farms").replaceChildren(table(
    ["Version", "Precision", "Recall", "F1", "False alarms", "Found"],
    farmRows.map(([label, s]) => [
      label,
      nowrapCell(number(s.precision, 3)),
      nowrapCell(number(s.recall, 3)),
      f1Cell(s.f1, s.f1 === bestFarmF1),
      nowrapCell(percent(s.false_positive_rate, 2)),
      nowrapCell(`${number(s.hit_hectares)} ha`),
    ])));
  const scarlet = v.solar.farms.solar_test_west_1.versions;
  $("score-farms-note").textContent =
    `Four farms in Texas and California, ${number(Object.values(v.solar.farms).reduce((sum, farm) => sum + farm.outline_hectares, 0))} hectares of panels in all. `
    + `Most false alarms are at one farm in Fresno County, where the revised detector and the smallest Prithvi each flag about ${number(Math.round((scarlet[names.v2].false_alarm_hectares + scarlet[names.v3].false_alarm_hectares) / 200) * 100)} hectares outside the outline and the mid size Prithvi flags ${number(scarlet[names.v4].false_alarm_hectares)}. `
    + `Whether that ground is later building not yet in the database or changed farmland has not been checked, so it counts against them. `
    + `A network trained on solar farm outlines learns solar farms: this is no score for buildings or for a monitored site.`;
}

// ---- Validation sites ----------------------------------------------------
function renderChecked(sites) {
  const viewers = {};
  function showSite(index) {
    const site = sites[index];
    const viewer = makeViewer($("check-viewer"), site.size, ["flagged", "perimeter"], site.key);
    viewer.show({
      beforeImage: site.before.image, beforeLabel: monthName(site.before.month),
      afterImage: site.after.image, afterLabel: monthName(site.after.month),
      layerImages: { flagged: site.flagged, perimeter: site.perimeter },
      alt: `Satellite pictures of ${site.name}: ${monthName(site.before.month)} and ${monthName(site.after.month)}`,
    });
    viewers.current = viewer;
    $("check-name").textContent = site.name.split(" (")[0];
    $("check-what").textContent = site.what;
    $("check-flagged").checked = true;
    $("check-perimeter").checked = true;
    $("check-perimeter-label").style.display = site.perimeter ? "" : "none";
    const solarSite = site.key.startsWith("solar_");
    $("check-perimeter-text").textContent = solarSite ? "Show the mapped solar farm" : "Show the official perimeter";
    const check = site.truth_check;
    const facts = [
      ["Area flagged", `${number(site.flagged_hectares, 1)} ha (${number(site.flagged_percent, 2)}% of the site)`],
      ["Monthly pictures", `${site.months_used}, from ${scenesAndDates(site)}`],
    ];
    if (check) {
      facts.push(
        [solarSite ? "Mapped solar farm" : "Official perimeter", `${number(check.truth_hectares_official, 1)} ha`],
        ["Precision", number(check.precision, 3)],
        ["Recall", number(check.recall, 3)],
        ["F1", win(number(check.f1, 3))],
      );
      if (check.truth_month) {
        facts.push(
          ["Confirmed event month", monthName(check.truth_month)],
          ["Correctly flagged pixels dated to that month", percent(check.hits_dated_to_truth_month)],
        );
      } else {
        facts.push(
          ["First year of operation", check.truth_window[1].slice(0, 4)],
          ["Correctly flagged area", `${number(check.hit_hectares, 1)} ha`],
        );
      }
    }
    $("check-facts").replaceChildren(table(["", ""], facts));
    $("check-sources").replaceChildren(...site.sources.map((source) =>
      el("li", {}, el("a", { href: source.url, rel: "noopener" }, source.title), `. ${source.by}.`)));
    [...$("check-tabs").children].forEach((tab, i) => tab.setAttribute("aria-selected", i === index));
  }
  const short = {
    eaton_fire: "Eaton Fire (blind test)",
    palisades_fire: "Palisades Fire",
    yelabuga_control: "No-change control",
    solar_orion: "Solar farm, Texas",
    solar_gemini: "Solar farm, Nevada",
  };
  $("check-tabs").replaceChildren(...sites.map((site, index) => {
    const tab = el("button", { type: "button", role: "tab" }, short[site.key] || site.name);
    tab.addEventListener("click", () => showSite(index));
    return tab;
  }));
  $("check-flagged").addEventListener("change", (event) => viewers.current.setLayerVisible("flagged", event.target.checked));
  $("check-perimeter").addEventListener("change", (event) => viewers.current.setLayerVisible("perimeter", event.target.checked));
  showSite(0);
}

initTheme();
initRouter();

fetch("data.json").then((response) => response.json()).then((data) => {
  renderTiles(data);
  renderCover(data.monitored[0]);
  renderMonitored(data.monitored);
  renderScorecard(data);
  renderChecked(data.checked);
});
