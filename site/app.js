// Satellite Activity Monitor. Reads data.json (written by build_site.py) and fills the page.
// Plain HTML, CSS and JavaScript, no libraries.

const $ = (id) => document.getElementById(id);
const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];
const SHORT_MONTHS = MONTHS.map((name) => name.slice(0, 3));
const VIEWS = ["overview", "monitor", "model", "scorecard", "validation", "method", "reproduce"];

// Real center coordinates and exact displayed image ground width (km) from sites.json & build_site.py.
const SITE_GEO = {
  alabuga: { lat: "55.82°N", lon: "52.03°E", widthKm: 8.9 },
  tuapse_refinery: { lat: "44.10°N", lon: "39.10°E", widthKm: 3.6 },
  shahroud_missile: { lat: "36.22°N", lon: "55.31°E", widthKm: 5.0 },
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
const scenesAndDates = (site) =>
  `${number(site.scenes_used)} satellite scenes` +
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
  const body = el(
    "tbody",
    {},
    ...rows.map((row) =>
      el("tr", {}, ...row.map((cell) => (cell instanceof Node ? cell : el("td", {}, String(cell))))),
    ),
  );
  for (const row of body.rows) {
    [...row.cells].forEach((td, i) => (td.dataset.label = headers[i]));
  }
  return el(
    "div",
    { class: "table-wrap" + (headers.length > 2 ? " stackable" : "") },
    el("table", {}, head, body),
  );
}

const win = (text) => el("td", { class: "win nowrap" }, text);
const nowrapCell = (text) => el("td", { class: "nowrap" }, text);
function f1Cell(value, isWinner = false) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  const bar = el("span", { class: "cell-meter", "aria-hidden": "true", style: `--val:${pct}%` });
  const val = el("span", { class: "cell-val" }, number(value, 3));
  return el("td", { class: `metric-cell nowrap${isWinner ? " win" : ""}` }, bar, val);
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
    try {
      localStorage.setItem("fcm-theme", nextDark ? "dark" : "light");
    } catch {}
    sync();
  });
  sync();
}

// Keep route changes independent of the comparison controls.

const sections = { decision: "overview", training: "model", earlier: "model", corrections: "scorecard" };
let monitor, validation;
function updateAddress(name, fields) {
  if (!$(name).hidden) history.replaceState(null, "", "#" + name + "?" + new URLSearchParams(fields));
}
function initRouter(data) {
  const menu = $("menu");
  function setMenu(open) {
    menu.setAttribute("aria-expanded", String(open));
    $("navigation").classList.toggle("open", open);
  }
  menu.onclick = () => {
    const open = menu.getAttribute("aria-expanded") === "false";
    setMenu(open);
    if (open) $("navigation").querySelector("a").focus();
  };
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
      setMenu(false);
      menu.focus();
    }
  });
  document.addEventListener("focusin", (e) => {
    if (!e.target.closest(".mast")) setMenu(false);
  });
  document.addEventListener("click", (e) => {
    if (!e.target.closest(".mast")) setMenu(false);
  });
  function route(focus = true) {
    const [key, search] = location.hash.slice(1).split("?");
    const name = VIEWS.includes(key) ? key : Object.hasOwn(sections, key) ? sections[key] : "overview";
    const query = new URLSearchParams(search);
    setMenu(false);
    hideTip();
    monitor?.pause();
    for (const section of document.querySelectorAll(".view")) section.hidden = section.id !== name;
    for (const a of document.querySelectorAll(".mast-nav a")) {
      if (a.dataset.nav === name) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    }
    if (name === "model") {
      const subTarget = key === "training" || key === "earlier" ? "#" + key : "#model";
      for (const a of document.querySelectorAll("#model-subnav a")) {
        if (a.getAttribute("href") === subTarget) a.setAttribute("aria-current", "true");
        else a.removeAttribute("aria-current");
      }
    }
    if (name === "monitor") {
      monitor ??= renderMonitored(data.monitored);
      monitor.restore(query);
    }
    if (name === "validation") {
      validation ??= renderChecked(data.checked);
      validation.restore(query);
    }
    const jump = Object.hasOwn(sections, key);
    const dest = jump ? $(key) : $(name).querySelector("h1,h2");
    dest.tabIndex = -1;
    if (focus) dest.focus({ preventScroll: true });
    if (jump) dest.scrollIntoView({ behavior: "instant" });
    else window.scrollTo({ top: 0, behavior: "instant" });
    document.title =
      (name === "overview"
        ? ""
        : $("navigation").querySelector("[aria-current]").textContent.trim() + " | ") +
      "Satellite Activity Monitor";
  }
  document.addEventListener("click", (e) => {
    const link = e.target.closest('a[href^="#"]');
    if (!link || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || link.hash === "#top") return;
    e.preventDefault();
    if (location.hash !== link.hash) history.pushState(null, "", link.hash);
    route();
  });
  window.addEventListener("hashchange", () => route());
  route(false);
}

function bindTabs(id, panel) {
  const list = $(id);
  const tabs = Array.from(list.children);
  tabs.forEach((tab, i) => {
    tab.id = id + i;
    tab.setAttribute("aria-controls", panel);
    tab.onkeydown = (e) => {
      const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (typeof to !== "number") return;
      e.preventDefault();
      const next = tabs[(to + tabs.length) % tabs.length];
      next.focus();
      next.click();
    };
  });
  return (index) => {
    tabs.forEach((tab, i) => {
      tab.tabIndex = i === index ? 0 : -1;
      tab.setAttribute("aria-selected", i === index);
    });
    $(panel).setAttribute("aria-labelledby", tabs[index].id);
  };
}

function renderOpening(data) {
  const site = data.monitored[0],
    july = site.frames.find((f) => f.month === "2026-07");
  $("alabuga-summary").textContent =
    "At Alabuga the detector flagged " +
    number(july.hectares_so_far, 1) +
    " hectares by July 2026 and " +
    number(site.flagged_hectares, 1) +
    " by October. The analysis uses " +
    site.scenes_used +
    " scenes from " +
    monthName(site.first_month) +
    " through " +
    monthName(site.last_month) +
    ".";
  const fire = data.checked.find((s) => s.key === "eaton_fire");
  const trained = data.versions.on_card["300M"].guard.eaton_fire;
  const controls = el("div", {
    class: "compare-buttons",
    role: "group",
    "aria-label": "Prediction shown on the map",
  });
  const pair = $("pair");
  pair.append(controls);
  const maps = [];
  const small = matchMedia("(max-width: 760px)");
  function choose(n) {
    $("comparison").dataset.active = n;
    maps.forEach((map, i) => {
      map.hidden = small.matches && n !== i;
      controls.children[i].setAttribute("aria-pressed", i === n);
    });
  }
  [fire.truth_check, trained].forEach((score, i) => {
    const label = i ? "Prithvi 300M" : "Original detector";
    const stat = number(score.f1, 3);
    const area = number(score.hit_hectares, i ? 1 : 0) + " ha inside the perimeter";
    const button = el("button", { type: "button" }, label, el("strong", {}, stat, el("small", {}, " F1")));
    controls.append(button);
    button.onclick = () => choose(i);
    const stack = el("div", { class: "terrain" });
    const add = (src, cls) => stack.append(el("img", { src, alt: "", class: cls, draggable: "false" }));
    add(fire.after.image, "ground");
    add(i ? "eaton-300m.svg" : fire.flagged, "mask");
    add(fire.perimeter, "perimeter");
    if (i)
      for (const [x, y] of [
        [936, 567],
        [1251, 804],
      ])
        stack.append(
          el("i", {
            class: "locator",
            style: "left:" + (100 * x) / 2043 + "%;top:" + (100 * y) / 1574 + "%",
          }),
        );
    const caption = el(
      "figcaption",
      {},
      el("div", {}, el("h3", {}, label), el("p", {}, area)),
      el("strong", { class: i ? "score-miss" : "score-good" }, el("small", {}, "F1"), stat),
    );
    const figure = el(
      "figure",
      {},
      el(
        "div",
        { class: "photo", role: "img", "aria-label": label + " on the Eaton Fire. " + area + ". F1 " + stat },
        stack,
      ),
      caption,
    );
    maps.push(figure);
    pair.append(figure);
  });
  choose(0);
  small.addEventListener("change", () => choose(Number($("comparison").dataset.active)));
  $("overlay").onclick = () => {
    const off = $("comparison").classList.toggle("bare");
    $("overlay").setAttribute("aria-checked", !off);
  };
  renderScarlet(data.versions.on_card["300M"].track_s.farms.solar_test_west_1["own weights"]);
  $("copy-code").onclick = async () => {
    try {
      await navigator.clipboard.writeText($("snippet").textContent);
      $("copy-code").textContent = "Copied";
    } catch {
      window.getSelection().selectAllChildren($("snippet"));
      $("copy-code").textContent = "Code selected";
    }
    setTimeout(() => ($("copy-code").textContent = "Copy code"), 2300);
  };
}

function renderScarlet(scores) {
  const figure = $("scarlet");
  const viewer = makeViewer(figure, [860, 540], ["scored"]);
  viewer.show({
    beforeImage: "img/scarlet/2019.jpg",
    beforeLabel: "July 2019",
    afterImage: "img/scarlet/2025.jpg",
    afterLabel: "July 2025",
    layerImages: { scored: "img/scarlet/scored.png" },
    alt: "Solar arrays replaced fields at Scarlet in Fresno County between July 2019 and July 2025.",
  });
  const key = el("div", { class: "scarlet-key" });
  for (const [kind, label, area] of [
    ["hit", "Detected", scores.hit_hectares],
    ["false-alarm", "False alarms", scores.false_alarm_hectares],
    ["miss", "Missed", scores.missed_hectares],
  ]) {
    key.append(el("span", { class: kind }, label, el("strong", {}, number(area, 1) + " ha")));
  }
  const toggle = $("scarlet-toggle");
  function update() {
    viewer.setLayerVisible("scored", toggle.checked);
    figure.classList.toggle("scored", toggle.checked);
  }
  toggle.onchange = update;
  update();
  const caption = figure.querySelector("figcaption");
  caption.replaceChildren(
    key,
    "Drag to compare July 6, 2019 and July 6, 2025. Prithvi used summer composites. " +
      "Totals cover the full test area and exclude neighboring solar farms.",
  );
  figure.querySelector("input").setAttribute("aria-label", "Compare Scarlet Solar in 2019 and 2025");
}

function renderBenchmark(solar, fire, city, control) {
  const names = [
    "Original detector",
    "Revised detector",
    "Prithvi Tiny",
    "Prithvi 100M",
    "Prithvi 300M",
    "Prithvi Tiny",
  ];
  const labels = ["Crop filter off", "No training", "CPU", "CPU", "L4 GPU", "L4 GPU · rerun"];
  const head = ["Method", "Solar farms", "Eaton Fire", "City change", "Control"];
  const hints = ["", "4 unseen farms", "Known test site", "10 OSCD cities", "Area flagged"];
  const chart = el("table", {
    class: "bench",
    "aria-label": "Detector comparison. F1 scores and percent of control area flagged.",
  });
  chart.append(
    el(
      "thead",
      {},
      el("tr", {}, ...head.map((h, j) => el("th", { scope: "col" }, h, el("small", {}, hints[j])))),
    ),
  );
  const body = el("tbody", {});
  for (const i of [0, 1, 2, 5, 3, 4]) {
    const row = el("tr", {}, el("th", { scope: "row" }, names[i], el("small", {}, labels[i])));
    for (const values of [solar, fire, city]) {
      const cell = el(
        "td",
        {},
        el("span", { class: "meter", "aria-hidden": true, style: "--val:" + values[i] * 100 + "%" }),
        number(values[i], 3),
      );
      row.append(cell);
    }
    row.append(el("td", {}, number(control[i], 2) + "%"));
    body.append(row);
  }
  chart.append(body);
  const toggle = el(
    "button",
    { class: "switch-task", type: "button", "aria-pressed": "false" },
    "Show city and control scores",
  );
  toggle.onclick = () => {
    const other = chart.classList.toggle("secondary");
    toggle.setAttribute("aria-pressed", other);
    toggle.textContent = other ? "Show solar and fire scores" : "Show city and control scores";
  };
  $("model-visual").replaceChildren(chart, toggle);
}

// ---- Cartographic Scale Bar + North Arrow --------------------------------
function buildScaleHud(widthKm, renderedPx) {
  const candidates = [0.5, 1, 2, 5, 10];
  let chosen = candidates[0];
  for (const km of candidates) {
    const px = (km / widthKm) * renderedPx;
    if (px >= 56 && px <= 120) {
      chosen = km;
      break;
    }
    if (px < 56) chosen = km;
  }
  const barPx = Math.round((chosen / widthKm) * renderedPx);
  const label = chosen < 1 ? `${chosen * 1000} m` : `${chosen} km`;
  const wrap = el(
    "span",
    { class: "scale-bar-wrap" },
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
  if (siteKey)
    stage.style.width = `min(100%, calc(max(290px, 100svh - var(--mast-h) - 162px) * ${size[0] / size[1]}))`;

  const before = el("img", { alt: "", width: size[0], height: size[1], draggable: "false" });
  const after = el("img", { alt: "", width: size[0], height: size[1], draggable: "false" });
  const layers = Object.fromEntries(
    layerNames.map((name) => [
      name,
      el("img", { class: "layer-img", alt: "", width: size[0], height: size[1], draggable: "false" }),
    ]),
  );
  const afterSide = el("div", { class: "after-side" }, after, ...Object.values(layers));

  const knobSvg = svgEl("svg", { viewBox: "0 0 16 16", width: "16", height: "16", "aria-hidden": "true" });
  knobSvg.append(
    svgEl("path", {
      d: "M5.5 4.5 2 8l3.5 3.5M10.5 4.5 14 8l-3.5 3.5",
      fill: "none",
      stroke: "currentColor",
      "stroke-width": "1.6",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
    }),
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
    type: "range",
    min: "0",
    max: "100",
    value: "30",
    step: "0.5",
    "aria-label": "Move the divider between the earlier and the later picture",
  });

  let split = 38;
  function applySplit(pct) {
    split = Math.max(0, Math.min(100, pct));
    slider.value = String(split);
    leftTag.hidden = split < 17;
    rightTag.hidden = split > 83;
    slider.setAttribute("aria-valuetext", Math.round(split) + "% earlier image");
    [...controls.children].forEach((b, i) =>
      b.setAttribute("aria-pressed", i === (split === 0 ? 2 : split === 100 ? 0 : 1)),
    );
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
      try {
        if (stage.hasPointerCapture(activePointerId)) stage.releasePointerCapture(activePointerId);
      } catch {}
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
    try {
      stage.setPointerCapture(event.pointerId);
    } catch {}
    stage.classList.add("dragging");
    setFromClientX(event.clientX);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", endDrag);
    window.addEventListener("pointercancel", endDrag);
    event.preventDefault();
  });
  slider.addEventListener("input", () => applySplit(Number(slider.value)));

  stage.append(before, afterSide, divider, leftTag, rightTag, hud, slider);
  const caption = el(
    "figcaption",
    {},
    "Drag across the picture to compare, or use arrow keys when focused. Sentinel-2 imagery, 10 metres a pixel.",
  );
  const controls = el("div", { class: "split-actions" });
  for (const [text, pct] of [
    ["Before", 100],
    ["Split", 38],
    ["After", 0],
  ]) {
    const button = el("button", { type: "button" }, text);
    button.onclick = () => applySplit(pct);
    controls.append(button);
  }
  figure.replaceChildren(stage, controls, caption);

  figure.observer?.disconnect();
  figure.observer = new ResizeObserver(updateScale);
  figure.observer.observe(stage);
  requestAnimationFrame(updateScale);

  return {
    show({ beforeImage, beforeLabel, afterImage, afterLabel, layerImages = {}, alt }) {
      before.src = beforeImage;
      after.src = afterImage;
      before.alt = alt || "";
      stage.querySelectorAll(".missing").forEach((n) => n.remove());
      leftTag.textContent = beforeLabel;
      rightTag.textContent = afterLabel;
      for (const [name, image] of Object.entries(layers)) {
        if (layerImages[name]) image.src = layerImages[name];
        image.classList.toggle("hidden", !layerImages[name]);
      }
      requestAnimationFrame(updateScale);
    },
    setLayerVisible(name, visible) {
      layers[name].style.display = visible ? "" : "none";
    },
    setLayerOpacity(name, opacity) {
      layers[name].style.display = opacity === 0 ? "none" : "";
      layers[name].style.opacity = String(opacity);
    },
  };
}

// ---- Monitored sites -----------------------------------------------------
function renderMonitored(sites) {
  let viewer;
  let currentSite = sites[0];
  let currentFrameIndex = 0;
  let overlayOpacity = 1;
  let playTimer = null;
  let showIndex = -1,
    request = 0;
  const jump = $("jump-month");
  const dates = $("frame-select");
  dates.onchange = () => {
    stopPlay();
    showFrame(currentSite, dates.selectedIndex);
  };
  function remember() {
    updateAddress("monitor", {
      site: currentSite.key,
      date: currentSite.frames[currentFrameIndex].month,
      layer: overlayOpacity,
    });
  }

  const playBtn = $("monitor-play");
  function stopPlay() {
    clearInterval(playTimer);
    playTimer = null;
    playBtn.textContent = "Play";
  }
  function startPlay() {
    showFrame(currentSite, currentFrameIndex >= currentSite.frames.length - 1 ? 0 : currentFrameIndex + 1);
    playBtn.textContent = "Pause";
    playTimer = setInterval(() => {
      if ($("monitor-panel").hasAttribute("aria-busy")) return;
      if (currentFrameIndex + 1 >= currentSite.frames.length) {
        stopPlay();
        return;
      }
      showFrame(currentSite, currentFrameIndex + 1);
    }, 1300);
  }
  playBtn.addEventListener("click", () => (playTimer ? stopPlay() : startPlay()));

  async function showFrame(site, index, selectedMonth = "") {
    const ticket = ++request;
    const frame = site.frames[index];
    const desk = $("monitor-panel");
    desk.setAttribute("aria-busy", "true");
    $("jump-note").textContent = "";
    try {
      await Promise.all(
        [site.before.image, frame.image, frame.overlay].map((src) => {
          const image = new Image();
          image.src = src;
          return image.decode();
        }),
      );
    } catch {
      if (ticket !== request) return;
      stopPlay();
      desk.removeAttribute("aria-busy");
      dates.selectedIndex = currentFrameIndex;
      $("through").textContent =
        "Could not load " + shortMonth(frame.month) + ". Retry or choose another date.";
      $("jump-note").textContent = "The requested image could not load. Choose another date or retry.";
      return;
    }
    if (ticket !== request) return;
    desk.removeAttribute("aria-busy");
    currentFrameIndex = index;
    dates.selectedIndex = index;
    const inspected = site.timeline.find((r) => r.month === selectedMonth);
    jump.value = selectedMonth || "";
    if (inspected)
      $("jump-note").textContent =
        shortMonth(selectedMonth) +
        " · " +
        number(inspected.hectares, 1) +
        " ha estimated. Showing the " +
        monthName(frame.month) +
        " image.";
    remember();
    viewer.show({
      beforeImage: site.before.image,
      beforeLabel: monthName(site.before.month),
      afterImage: frame.image,
      afterLabel: monthName(frame.month),
      layerImages: { change: frame.overlay },
      alt: `Satellite pictures of ${site.name}: ${monthName(site.before.month)} and ${monthName(frame.month)}`,
    });
    viewer.setLayerOpacity("change", overlayOpacity);
    $("monitor-readout").replaceChildren(number(frame.hectares_so_far, 1), el("small", {}, " ha"));
    $("through").textContent =
      "Through " + monthName(frame.month) + (site.flagged_hectares === 0 ? " · Known miss" : "");
    $("scene-count").textContent = frame.scenes.length + " source scenes for " + monthName(frame.month);
    [...$("monitor-frames").children].forEach((button, i) =>
      button.setAttribute("aria-pressed", i === index),
    );
    $("monitor-scenes").replaceChildren(...frame.scenes.map((id) => el("li", {}, id)));
    const inspect = (clickedMonth) => {
      stopPlay();
      let target = site.frames.findIndex((f) => f.month >= clickedMonth);
      if (target < 0) target = site.frames.length - 1;
      showFrame(site, target, clickedMonth);
    };
    jump.onchange = () => {
      if (jump.value) inspect(jump.value);
    };
    renderTimeline(site, frame.month, inspect);
  }

  function showSite(siteIndex, date) {
    stopPlay();
    const site = sites[siteIndex];
    currentSite = site;
    currentFrameIndex = 0;
    dates.replaceChildren(...site.frames.map((f) => el("option", { value: f.month }, monthName(f.month))));
    jump.onchange = null;
    selectTab(siteIndex);
    showIndex = siteIndex;
    $("monitor-name").replaceChildren(
      site.name.split(" ")[0] + " ",
      el("span", {}, site.name.split(", ").slice(1).join(", ")),
    );
    $("frame-base").textContent = "Compare with " + monthName(site.before.month);
    $("scene-range").textContent =
      scenesAndDates(site) +
      " used from " +
      monthName(site.first_month) +
      " through " +
      monthName(site.last_month) +
      ". No independent accuracy score is available here.";
    jump.replaceChildren(
      el("option", { value: "", selected: "", disabled: "" }, "Choose month"),
      ...site.timeline.map((r) => el("option", { value: r.month }, shortMonth(r.month))),
    );
    $("monitor-readout").textContent = "…";
    $("through").textContent = "";
    $("monitor-scenes").replaceChildren();
    $("monitor-chart").replaceChildren();
    $("scene-count").textContent = "Source scenes";
    $("monitor-what").textContent = site.what;
    if (site.flagged_hectares === 0)
      $("monitor-what").append(" This crop shows part of the site. The estimate covers the entire site.");
    viewer = makeViewer($("monitor-viewer"), site.size, ["change"], site.key);
    $("monitor-frames").replaceChildren(
      ...site.frames.map((frame, index) => {
        const button = el("button", { type: "button" }, shortMonth(frame.month));
        button.addEventListener("click", () => {
          stopPlay();
          showFrame(site, index);
        });
        return button;
      }),
    );
    $("monitor-winter").textContent = site.skips_winter
      ? "Snow hides the ground from November to March (shaded gaps), so change over winter is dated to April."
      : "Every month of the year is used at this site.";
    $("monitor-sources").replaceChildren(
      ...site.sources.map((source) =>
        el(
          "li",
          {},
          el("a", { href: source.url, rel: "noopener" }, source.title),
          `. ${source.by}, ${source.date}.`,
        ),
      ),
    );
    $("monitor-table").replaceChildren(
      table(
        ["Estimated month", "Hectares"],
        site.timeline.map((row) => [monthName(row.month), number(row.hectares, 1)]),
      ),
    );
    const sameSeason = site.frames
      .map((frame) => frame.month.slice(5))
      .lastIndexOf(site.before.month.slice(5));
    const requested = site.frames.findIndex((f) => f.month === date);
    showFrame(site, requested >= 0 ? requested : sameSeason >= 0 ? sameSeason : site.frames.length - 1);
  }

  $("monitor-tabs").replaceChildren(
    ...sites.map((site, index) => {
      const region = site.name.split(", ")[1] || "";
      const tab = el(
        "button",
        { type: "button", role: "tab" },
        el("span", {}, site.name.split(" ")[0]),
        ...(region ? [el("span", { class: "tab-loc" }, region)] : []),
      );
      tab.addEventListener("click", () => showSite(index));
      return tab;
    }),
  );

  const selectTab = bindTabs("monitor-tabs", "monitor-panel");
  const modeButtons = [...$("monitor-overlay-mode").querySelectorAll("button")];
  modeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      overlayOpacity = Number(btn.dataset.opacity);
      modeButtons.forEach((b) => b.setAttribute("aria-pressed", b === btn));
      viewer.setLayerOpacity("change", overlayOpacity);
      remember();
    });
  });

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopPlay();
  });
  return {
    pause: stopPlay,
    restore(query) {
      if (showIndex >= 0 && !query.size) {
        remember();
        return;
      }
      const layer = modeButtons.find((b) => b.dataset.opacity === query.get("layer")) || modeButtons[0];
      overlayOpacity = Number(layer.dataset.opacity);
      modeButtons.forEach((b) => b.setAttribute("aria-pressed", b === layer));
      showSite(
        Math.max(
          0,
          sites.findIndex((s) => s.key === query.get("site")),
        ),
        query.get("date"),
      );
    },
  };
}

// ---- Timeline: one bar per observed month, snow gaps + clickable jump ----
function renderTimeline(site, uptoMonth, onSelectMonth) {
  const rows = site.timeline;
  if (site.flagged_hectares === 0) {
    $("monitor-chart").replaceChildren(
      el("p", { class: "empty" }, "The detector flagged nothing at this site. The scorecard explains why."),
    );
    return;
  }
  const width = 520,
    height = 216,
    left = 34,
    bottom = 34,
    top = 36;
  const barSpace = (width - left) / rows.length;
  const barWidth = Math.max(3, barSpace - 2);
  const peak = Math.max(...rows.map((row) => row.hectares));
  const step = peak > 100 ? 50 : peak > 40 ? 20 : peak > 10 ? 10 : peak > 4 ? 2 : 1;
  const topValue = Math.ceil(peak / step) * step;
  const y = (value) => top + (height - top - bottom) * (1 - value / topValue);
  const svg = svgEl("svg", {
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label":
      "Bar chart of hectares of change by estimated month. Click any month to jump to its frame. The same numbers are in the table below.",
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
          add("text", { class: "snow-label", x: left, y: 14 }, "Shaded vertical gaps: Nov-Mar snow");
          snowLabelPlaced = true;
        }
      }
    });
  }

  let cursorX = null;
  let peakLabel = null;
  rows.forEach((row, index) => {
    const x = left + index * barSpace + 1;
    const barTop = y(row.hectares);
    if (row.month <= uptoMonth) cursorX = x + barWidth + 1;
    const hit = add("rect", {
      class: "hit",
      x: x - 1,
      y: top,
      width: barSpace,
      height: height - top - bottom,
      "aria-hidden": "true",
      "aria-label": `${monthName(row.month)}: ${number(row.hectares, 1)} hectares. Click to jump near this month.`,
    });
    const labelText = `${monthName(row.month)}: ${number(row.hectares, 1)} ha`;
    hit.addEventListener("pointermove", (event) => showTip(event.clientX, event.clientY, labelText));
    hit.addEventListener("pointerleave", hideTip);
    hit.addEventListener("click", () => {
      hideTip();
      onSelectMonth(row.month);
    });
    add("rect", {
      class: row.month <= uptoMonth ? "bar" : "bar later",
      x,
      y: barTop,
      width: barWidth,
      height: Math.max(0, height - bottom - barTop),
      rx: Math.min(2, barWidth / 2),
      "pointer-events": "none",
    });
    if (row.hectares === peak && !peakLabel) {
      peakLabel = {
        x: Math.min(width - 28, Math.max(left + 24, x + barWidth / 2)),
        y: Math.max(top - 6, barTop - 10),
        text: `${number(row.hectares, peak < 10 ? 1 : 0)} ha`,
      };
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
  // Draw peak annotation last so its halo cleanly clears gridlines and cursor line
  if (peakLabel) {
    add("text", { class: "value", x: peakLabel.x, y: peakLabel.y, "text-anchor": "middle" }, peakLabel.text);
  }
  $("monitor-chart").replaceChildren(svg);
}

function showTip(x, y, text) {
  const tip = $("tip");
  const wasVisible = !tip.hidden;
  tip.classList.toggle("instant", wasVisible);
  tip.textContent = text;
  const clampedX = Math.max(84, Math.min(window.innerWidth - 84, x));
  const clampedY = Math.max(44, y);
  tip.style.left = `${clampedX}px`;
  tip.style.top = `${clampedY}px`;
  tip.hidden = false;
}
function hideTip() {
  const tip = $("tip");
  tip.hidden = true;
  tip.classList.remove("instant");
}

// ---- Scorecard -----------------------------------------------------------
function renderScorecard(data) {
  const site = (key) => data.checked.find((s) => s.key === key);
  const eaton = site("eaton_fire"),
    palisades = site("palisades_fire"),
    control = site("yelabuga_control");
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
  $("score-fire").replaceChildren(
    table(
      ["Site", "Precision", "Recall", "F1", "False alarms", "Within 1 mo."],
      [fireRow("Eaton, blind", eaton.truth_check), fireRow("Palisades", palisades.truth_check)],
    ),
  );

  $("score-control").replaceChildren(
    el("span", { class: "figure" }, `${number(control.flagged_percent, 2)}%`),
    el(
      "p",
      {},
      `of the control area was flagged as changed: ${number(control.flagged_hectares, 1)} of ${number(control.site_hectares)} hectares, over ${control.months_used} monthly pictures. The bar set beforehand was 1%.`,
    ),
  );

  const desert = data.monitored.find((s) => s.key === "shahroud_missile");
  $("score-desert").replaceChildren(
    el("span", { class: "figure" }, `${number(desert.flagged_hectares)} ha`),
    el(
      "p",
      {},
      `flagged across ${number(desert.site_hectares)} hectares, over ${desert.months_used} monthly pictures from ${number(desert.scenes_used)} satellite scenes.`,
    ),
  );

  const solar = data.construction;
  const solarRow = (label, scores) => [
    label,
    nowrapCell(`${number(scores.truth_hectares_on_grid)} ha`),
    nowrapCell(`${number(scores.hit_hectares, 1)} ha`),
    nowrapCell(percent(scores.recall, 1)),
    nowrapCell(`${number(scores.false_alarm_hectares, 1)} ha`),
  ];
  $("score-construction").replaceChildren(
    table(
      ["Site", "Built", "Found", "Share found", "Flagged outside"],
      [
        solarRow("Orion II, Texas", solar.solar_orion.headline_filter_on),
        solarRow("Gemini, Nevada", solar.solar_gemini.headline_filter_on),
      ],
    ),
  );
  const loose = solar.solar_orion.secondary_filter_off,
    strict = solar.solar_orion.headline_filter_on;
  $("score-construction-note").textContent =
    `Two farms of one kind of construction in one country. Of the ${number(strict.hit_hectares, 1)} hectares found in Texas, ` +
    `${percent(strict.hits_dated_in_truth_window)} were dated inside the three years ending with the farm's first year of operation, ` +
    `which is too little ground to call a dating result. A second setting was also fixed in advance, with the crop field filter off: ` +
    `it found ${number(loose.hit_hectares, 1)} hectares in Texas and flagged ${number(loose.false_alarm_hectares, 1)} outside the farm, ` +
    `and changed nothing in Nevada. No setting was changed after the scores were seen.`;

  renderVersions(data.versions);

  const a = data.comparison_a,
    b = data.comparison_b;
  const f1 = (scores) => number(scores.f1, 3);
  $("score-network").replaceChildren(
    table(
      ["Test", "Simpler detector", "Neural network"],
      [
        [
          "Its own benchmark: 10 OSCD test pairs, F1",
          f1Cell(a.baseline_pair_mode.all_test_pixels.f1, false),
          f1Cell(a.network.all_test_pixels.f1, true),
        ],
        [
          "Eaton Fire, blind, F1",
          f1Cell(b.eaton_fire.baseline_full.f1, true),
          f1Cell(b.eaton_fire.network.f1, false),
        ],
        [
          "Palisades Fire, F1",
          f1Cell(b.palisades_fire.baseline_full.f1, true),
          f1Cell(b.palisades_fire.network.f1, false),
        ],
        [
          "No-change control, area flagged (lower is better)",
          win(`${number(b.yelabuga_control.baseline_full.flagged_percent, 2)}%`),
          nowrapCell(`${number(b.yelabuga_control.network.flagged_percent, 2)}%`),
        ],
      ],
    ),
  );

  const gap = data.reflectance_gap;
  $("score-gap").replaceChildren(
    table(
      ["Site", "Top-of-atmosphere F1", "Surface reflectance F1"],
      [
        [
          "Palisades Fire",
          nowrapCell(f1(gap.palisades_fire.scores.network_l1c)),
          nowrapCell(f1(gap.palisades_fire.scores.network_l2a)),
        ],
        [
          "Eaton Fire",
          nowrapCell(f1(gap.eaton_fire.scores.network_l1c)),
          nowrapCell(f1(gap.eaton_fire.scores.network_l2a)),
        ],
      ],
    ),
    el(
      "p",
      { class: "note" },
      "The network's score roughly halves on the imagery the monitor uses. It is weak either way, so the mismatch does not change the decision. Two sites and one kind of change: this is a measurement, not a general rule.",
    ),
  );
}

function renderFarmDeltas(farms, names) {
  const labels = {
    solar_test_east_1: "Orion III",
    solar_test_east_2: "Mockingbird",
    solar_test_west_1: "Scarlet",
    solar_test_west_2: "Hecate Frye",
  };
  const rows = Object.entries(farms).map(([id, { name, versions }]) => ({
    label: labels[id] || name.split(",")[0],
    delta: versions[names.v2].f1 - versions[names.v1].f1,
  }));
  const max = Math.max(...rows.map(({ delta }) => Math.abs(delta))) || 1;
  $("farm-deltas").replaceChildren(
    ...rows.sort((a, b) => b.delta - a.delta).map(({ label, delta }) =>
      el("div", { class: `farm-row ${delta < 0 ? "is-loss" : "is-gain"}` },
        el("span", {}, label),
        el("span", { class: "farm-axis", "aria-hidden": true },
          el("span", { class: delta < 0 ? "loss" : "gain", style: `width:${50 * Math.abs(delta) / max}%` }),
        ),
        el("span", {}, (delta < 0 ? "−" : delta > 0 ? "+" : "") + number(Math.abs(delta), 3)),
      ),
    ),
  );
}

// ---- Three versions on unseen sites --------------------------------------
function renderVersions(v) {
  const farms = v.solar.all_four_farms,
    cities = v.cities,
    guard = v.guard;
  const names = {
    v1: "V1, cropland filter off",
    v1on: "V1, cropland filter on",
    v2: "V2",
    v3: "V3 Prithvi tiny",
    v4: "V4 Prithvi 100M",
  };
  const f1 = (scores) => number(scores.f1, 3);
  const minutes = (seconds) => `${Math.round(seconds / 60)} min`;
  const own = "own weights",
    card = v.on_card;

  const solarScores = [
    farms[names.v1].f1,
    farms[names.v2].f1,
    farms[names.v3].f1,
    farms[names.v4].f1,
    card["300M"].track_s.all_test_pixels[own].f1,
    card.tiny.track_s.all_test_pixels[own].f1,
  ];
  const cityScores = [
    cities["V1 pair mode (Milestone 2)"].all_test_pixels.f1,
    cities["V2 pair mode"].all_test_pixels.f1,
    cities[names.v3].all_test_pixels.f1,
    cities[names.v4].all_test_pixels.f1,
    card["300M"].track_b.all_test_pixels[own].f1,
    card.tiny.track_b.all_test_pixels[own].f1,
  ];
  const fireScores = [
    guard.eaton_fire.V1.f1,
    guard.eaton_fire.V2.f1,
    guard.eaton_fire[`${names.v3} (solar weights)`].f1,
    guard.eaton_fire[`${names.v4} (solar weights)`].f1,
    card["300M"].guard.eaton_fire.f1,
    card.tiny.guard.eaton_fire.f1,
  ];
  renderBenchmark(solarScores, fireScores, cityScores, [
    guard.yelabuga_control.V1.flagged_percent,
    guard.yelabuga_control.V2.flagged_percent,
    guard.yelabuga_control[names.v3 + " (solar weights)"].flagged_percent,
    guard.yelabuga_control[names.v4 + " (solar weights)"].flagged_percent,
    card["300M"].guard.yelabuga_control.flagged_percent,
    card.tiny.guard.yelabuga_control.flagged_percent,
  ]);
  renderFarmDeltas(v.solar.farms, names);
  const farmScores = (versions) => [names.v1, names.v2, names.v4].map((name) => f1Cell(versions[name].f1));
  const splitRows = Object.values(v.solar.farms).map((farm) => [
    farm.name.split(",")[0],
    ...farmScores(farm.versions),
  ]);
  $("farm-split").replaceChildren(
    table(["Farm", "Original", "Revised", "100M"], [...splitRows, ["Pooled", ...farmScores(farms)]]),
  );
  const maxSolar = Math.max(...solarScores),
    maxCity = Math.max(...cityScores),
    maxFire = Math.max(...fireScores);

  const prithviRow = (label, size, name) => [
    label,
    nowrapCell(`${number(v.speed[size].weights / 1e6, 1)}M`),
    nowrapCell(`${minutes(v.training[size].solar.training_seconds)} · CPU`),
    f1Cell(farms[name].f1, farms[name].f1 === maxSolar),
    f1Cell(cities[name].all_test_pixels.f1, cities[name].all_test_pixels.f1 === maxCity),
    f1Cell(
      guard.eaton_fire[`${name} (solar weights)`].f1,
      guard.eaton_fire[`${name} (solar weights)`].f1 === maxFire,
    ),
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

  $("score-versions").replaceChildren(
    table(
      ["Version", "Weights", "Solar training", "Solar, F1", "Cities, F1", "Eaton Fire, F1", "Control"],
      [
        [
          "Detector as it stood",
          nowrapCell("none"),
          nowrapCell("none"),
          f1Cell(farms[names.v1].f1, false),
          f1Cell(cities["V1 pair mode (Milestone 2)"].all_test_pixels.f1, false),
          f1Cell(guard.eaton_fire.V1.f1, guard.eaton_fire.V1.f1 === maxFire),
          nowrapCell(`${number(guard.yelabuga_control.V1.flagged_percent, 2)}%`),
        ],
        [
          "Revised detector",
          nowrapCell("none"),
          nowrapCell("none"),
          f1Cell(farms[names.v2].f1, false),
          f1Cell(cities["V2 pair mode"].all_test_pixels.f1, false),
          f1Cell(guard.eaton_fire.V2.f1, false),
          nowrapCell(`${number(guard.yelabuga_control.V2.flagged_percent, 2)}%`),
        ],
        prithviRow("Prithvi, smallest size, fine-tuned", "tiny", names.v3),
        cardRow("Prithvi, smallest size, 2nd run", card.tiny, v.speed.tiny.weights),
        prithviRow("Prithvi, mid size, fine-tuned", "100M", names.v4),
        cardRow("Prithvi, largest size, fine-tuned", card["300M"], 307518139),
      ],
    ),
  );

  const gap = (a, b) => number(Math.abs(a - b), 2);
  const runs = [
    farms[names.v3].f1,
    farms[names.v4].f1,
    card["300M"].track_s.all_test_pixels[own].f1,
    card.tiny.track_s.all_test_pixels[own].f1,
  ];
  $("score-sizes-note").textContent =
    `Size did not settle it. The mid size beat the smallest by ${number(farms[names.v4].f1 - farms[names.v3].f1, 3)} on solar farms, which met the bar of 0.05 written beforehand for trying the largest. ` +
    `The largest then scored ${f1(card["300M"].track_s.all_test_pixels[own])}, below the mid size, on a rented ${card["300M"].device} card. ` +
    `To check that card, the smallest size was trained again on it with the same code, pictures and starting seed. It scored ${f1(card.tiny.track_s.all_test_pixels[own])} on solar farms and ${f1(card.tiny.track_b.all_test_pixels[own])} on cities, ` +
    `against ${f1(farms[names.v3])} and ${f1(cities[names.v3].all_test_pixels)} on processors. One training run therefore moves by about ${gap(card.tiny.track_s.all_test_pixels[own].f1, farms[names.v3].f1)} on solar farms ` +
    `and ${gap(card.tiny.track_b.all_test_pixels[own].f1, cities[names.v3].all_test_pixels.f1)} on cities for reasons that have nothing to do with size, and the differences between sizes sit inside that spread. ` +
    `What holds in every run: Prithvi scores between ${number(Math.min(...runs), 2)} and ${number(Math.max(...runs), 2)} on solar farms, far above both detectors, and finds almost none of a burn scar. ` +
    `On city building change its runs span the small network's score, so no size is shown to beat it.`;
  $("score-versions-note").textContent =
    `Solar farms: all pixels of four unseen farms. The detector as it stood is shown with its better setting; as it runs at the monitored sites it scored ${f1(farms[names.v1on])}. ` +
    `City building change: the 10 test cities of the OSCD benchmark, where the detectors are cut down to two pictures and Prithvi was fine-tuned on the benchmark's training cities. ` +
    `The small network of the earlier experiment scored ${f1(cities["Small network (Milestone 2)"].all_test_pixels)} there. ` +
    `At the fire and the control, Prithvi is the version trained on solar farms. The smallest and mid sizes were trained on four processor cores. ` +
    `The two L4 runs were trained on a rented ${card["300M"].device} graphics card, which used about two compute units of an existing subscription and no new money.`;

  const farmRows = [
    ["Detector as it stood, as run at the monitored sites", farms[names.v1on]],
    ["Detector as it stood, crop field filter off", farms[names.v1]],
    ["Revised detector", farms[names.v2]],
    ["Prithvi, smallest size, fine-tuned", farms[names.v3]],
    ["Prithvi, smallest size, trained a second time", card.tiny.track_s.all_test_pixels[own]],
    ["Prithvi, mid size, fine-tuned", farms[names.v4]],
    ["Prithvi, largest size, fine-tuned", card["300M"].track_s.all_test_pixels[own]],
  ];
  const bestFarmF1 = Math.max(...farmRows.map(([, s]) => s.f1));
  $("score-farms").replaceChildren(
    table(
      ["Version", "Precision", "Recall", "F1", "False alarms", "Found"],
      farmRows.map(([label, s]) => [
        label,
        nowrapCell(number(s.precision, 3)),
        nowrapCell(number(s.recall, 3)),
        f1Cell(s.f1, s.f1 === bestFarmF1),
        nowrapCell(percent(s.false_positive_rate, 2)),
        nowrapCell(`${number(s.hit_hectares)} ha`),
      ]),
    ),
  );
  const scarlet = v.solar.farms.solar_test_west_1.versions;
  $("score-farms-note").textContent =
    `Four farms in Texas and California, ${number(Object.values(v.solar.farms).reduce((sum, farm) => sum + farm.outline_hectares, 0))} hectares of panels in all. ` +
    `Most false alarms are at one farm in Fresno County, where the revised detector and the smallest Prithvi each flag about ${number(Math.round((scarlet[names.v2].false_alarm_hectares + scarlet[names.v3].false_alarm_hectares) / 200) * 100)} hectares outside the outline and the mid size Prithvi flags ${number(scarlet[names.v4].false_alarm_hectares)}. ` +
    `Whether that ground is later building not yet in the database or changed farmland has not been checked, so it counts against them. ` +
    `A network trained on solar farm outlines learns solar farms: this is no score for buildings or for a monitored site.`;
}

// ---- Validation sites ----------------------------------------------------
function renderChecked(sites) {
  const viewers = {};
  let checkIndex = -1;
  function showSite(index) {
    const site = sites[index];
    const viewer = makeViewer($("check-viewer"), site.size, ["flagged", "perimeter"], site.key);
    viewer.show({
      beforeImage: site.before.image,
      beforeLabel: monthName(site.before.month),
      afterImage: site.after.image,
      afterLabel: monthName(site.after.month),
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
    $("check-perimeter-text").textContent = solarSite
      ? "Show the mapped solar farm"
      : "Show the official perimeter";
    const check = site.truth_check;
    const facts = [
      [
        "Area flagged",
        `${number(site.flagged_hectares, 1)} ha (${number(site.flagged_percent, 2)}% of the site)`,
      ],
      ["Monthly pictures", `${site.months_used}, from ${scenesAndDates(site)}`],
    ];
    if (check) {
      facts.push(
        [
          solarSite ? "Mapped solar farm" : "Official perimeter",
          `${number(check.truth_hectares_official, 1)} ha`,
        ],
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
    $("check-facts").replaceChildren(table(["Measure", "Result"], facts));
    $("check-sources").replaceChildren(
      ...site.sources.map((source) =>
        el("li", {}, el("a", { href: source.url, rel: "noopener" }, source.title), `. ${source.by}.`),
      ),
    );
    selectTab(index);
    checkIndex = index;
    updateAddress("validation", { site: site.key });
  }
  const short = {
    eaton_fire: "Eaton Fire (blind test)",
    palisades_fire: "Palisades Fire",
    yelabuga_control: "No-change control",
    solar_orion: "Solar farm, Texas",
    solar_gemini: "Solar farm, Nevada",
  };
  $("check-tabs").replaceChildren(
    ...sites.map((site, index) => {
      const tab = el("button", { type: "button", role: "tab" }, short[site.key] || site.name);
      tab.addEventListener("click", () => showSite(index));
      return tab;
    }),
  );
  $("check-flagged").addEventListener("change", (event) =>
    viewers.current.setLayerVisible("flagged", event.target.checked),
  );
  $("check-perimeter").addEventListener("change", (event) =>
    viewers.current.setLayerVisible("perimeter", event.target.checked),
  );
  const selectTab = bindTabs("check-tabs", "check-panel");
  return {
    restore(query) {
      const idx = sites.findIndex((s) => s.key === query.get("site"));
      if (checkIndex < 0 || (idx >= 0 && idx !== checkIndex)) showSite(Math.max(0, idx));
      else updateAddress("validation", { site: sites[checkIndex].key });
    },
  };
}
initTheme();
document.addEventListener(
  "error",
  (e) => {
    if (e.target instanceof HTMLImageElement) {
      const parent = e.target.closest(".photo,.stage,.gemini>div,.feature");
      if (parent && !parent.querySelector(".missing"))
        parent.append(el("p", { class: "missing", role: "alert" }, "Image unavailable. Reload to retry."));
    }
  },
  true,
);
fetch("data.json")
  .then((response) => {
    if (!response.ok) throw Error("Data failed to load");
    return response.json();
  })
  .then((data) => {
    renderOpening(data);
    renderScorecard(data);
    initRouter(data);
  })
  .catch((error) => {
    console.error(error);
    $("error").hidden = false;
    $("error").textContent = "The results could not load. Reload this page from the site server.";
  });
