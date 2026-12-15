// Facility Change Monitor. Reads data.json (written by build_site.py) and fills the page.
// No libraries. Each function below fills one part of the page.

const $ = (id) => document.getElementById(id);
const MONTHS = ["January", "February", "March", "April", "May", "June", "July",
  "August", "September", "October", "November", "December"];

// "2023-07" -> "July 2023"
function monthName(month) {
  const [year, number] = month.split("-");
  return `${MONTHS[Number(number) - 1]} ${year}`;
}
const number = (value, digits = 0) =>
  value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
const percent = (share, digits = 0) => `${number(share * 100, digits)}%`;
// "532 satellite scenes on 211 dates". Overlapping tiles give two scenes on one date.
const scenesAndDates = (site) => `${number(site.scenes_used)} satellite scenes` +
  (site.dates_used === site.scenes_used ? "" : ` on ${number(site.dates_used)} dates`);

// Small helper to build an element: el("p", {class: "note"}, "text")
function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

function table(headers, rows) {
  const head = el("thead", {}, el("tr", {}, ...headers.map((h) => el("th", {}, h))));
  const body = el("tbody", {}, ...rows.map((row) => el("tr", {}, ...row.map((cell) =>
    cell instanceof Node ? cell : el("td", {}, String(cell))))));
  return el("div", { class: "table-wrap" }, el("table", {}, head, body));
}
const win = (text) => el("td", { class: "win" }, text);

// ---- The before/after viewer ---------------------------------------------
// One picture on the left of a divider, another on the right, with see-through
// layers on top of the right one. Dragging anywhere on the picture moves the divider.
function makeViewer(figure, size, layerNames) {
  const stage = el("div", { class: "stage" });
  stage.style.setProperty("--ratio", size[0] / size[1]);
  stage.style.aspectRatio = `${size[0]} / ${size[1]}`;
  stage.style.width = `min(100%, calc((100vh - var(--mast-h) - 80px) * ${size[0] / size[1]}))`;

  const before = el("img", { alt: "", draggable: "false" });
  const after = el("img", { alt: "", draggable: "false" });
  const layers = Object.fromEntries(layerNames.map((name) => [name, el("img", { alt: "", draggable: "false" })]));
  const afterSide = el("div", { class: "after-side" }, after, ...Object.values(layers));
  const leftTag = el("span", { class: "tag left" });
  const rightTag = el("span", { class: "tag right" });
  const slider = el("input", { type: "range", min: "0", max: "100", value: "30", step: "0.5",
    "aria-label": "Move the divider between the earlier and the later picture" });
  slider.addEventListener("input", () => stage.style.setProperty("--split", `${slider.value}%`));

  stage.append(before, afterSide, el("div", { class: "divider" }), leftTag, rightTag, slider);
  const caption = el("figcaption", {}, "Drag across the picture to compare. Sentinel-2 imagery, 10 metres a pixel.");
  figure.replaceChildren(stage, caption);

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
    },
    setLayerVisible(name, visible) { layers[name].style.display = visible ? "" : "none"; },
  };
}

// ---- Cover tiles ---------------------------------------------------------
function renderTiles(data) {
  const site = data.monitored[0];
  const eaton = data.checked.find((s) => s.key === "eaton_fire");
  const control = data.checked.find((s) => s.key === "yelabuga_control");
  const desert = data.monitored.find((s) => s.key === "shahroud_missile");
  const network = data.comparison_b.eaton_fire.network;
  const orion = data.construction.solar_orion.headline_filter_on;
  const farms = data.versions.solar.all_four_farms;
  const solarRuns = [farms["V3 Prithvi tiny"].f1, farms["V4 Prithvi 100M"].f1,
    ...Object.values(data.versions.on_card).map((run) => run.track_s.all_test_pixels["own weights"].f1)];
  const tiles = [
    [number(site.scenes_used), `satellite scenes of Alabuga read since ${site.before.month.slice(0, 4)}. ${number(site.flagged_hectares)} ha of lasting change detected by ${monthName(site.last_month)}`],
    [number(eaton.truth_check.f1, 2), "F1 at a blind wildfire test, scored against the official perimeter"],
    [`${number(control.flagged_percent, 2)}%`, "of the control area flagged as changed"],
    ["Rejected", `A trained neural network scored F1 ${number(network.f1, 2)} at the same blind test, so it was left out`],
    [`${number(desert.flagged_hectares)} ha`, "flagged at a desert site where the pictures show new buildings. A known miss, kept on the page"],
    [`${number(Math.min(...solarRuns), 2)} to ${number(Math.max(...solarRuns), 2)}`, `F1 on four unseen solar farms across ${solarRuns.length} training runs of a fine-tuned NASA and IBM model. The simple detector found ${percent(orion.recall, 1)} of the first farm tested and scored ${number(farms["V1, cropland filter off"].f1, 2)} here`],
  ];
  $("tiles").replaceChildren(...tiles.map(([big, what]) =>
    el("div", { class: "fact" }, el("dt", {}, big), el("dd", {}, what))));
}

// The first screen is the first monitored site played year by year: the reference picture,
// then the picture from the same month of each later year with the detected change drawn on.
// It plays through once and stops on the latest year. The year buttons jump to any year.
function renderCover(site) {
  const sameMonth = site.frames.filter((frame) => frame.month.slice(5) === site.before.month.slice(5));
  const steps = [{ month: site.before.month, image: site.before.image }, ...sameMonth];
  const pictures = steps.map((step, i) => {
    const alt = i ? "" : `Satellite pictures of ${site.name}, every ${monthName(step.month).split(" ")[0]} from ${steps[0].month.slice(0, 4)} to ${steps[steps.length - 1].month.slice(0, 4)}`;
    const layer = el("div", { class: "cover-frame" }, el("img", { src: step.image, alt }));
    if (step.overlay) layer.append(el("img", { src: step.overlay, alt: "" }));
    return layer;
  });
  $("cover-picture").prepend(...pictures);
  $("cover-place").textContent = site.name;
  $("cover-credit").textContent = "Sentinel-2 imagery, 10 metres a pixel";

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
    // Every picture up to the one on show stays visible, so the next one fades in over the last
    pictures.forEach((picture, i) => picture.classList.toggle("on", i <= index));
    yearButtons.forEach((button, i) => button.setAttribute("aria-pressed", i === index));
    $("cover-year").textContent = step.month.slice(0, 4);
    $("cover-readout").textContent = index
      ? `${number(step.hectares_so_far, 1)} hectares changed since ${monthName(steps[0].month)} (estimated)`
      : "The reference picture. Change is measured from here.";
  }
  function stop() {
    clearInterval(timer);
    timer = null;
    playButton.textContent = "Play";
  }
  function play() {
    if (shown === steps.length - 1) show(0);
    playButton.textContent = "Pause";
    timer = setInterval(() => {
      show(shown + 1);
      if (shown === steps.length - 1) stop();
    }, 1500);
  }
  playButton.addEventListener("click", () => (timer ? stop() : play()));

  // People who ask their device for less motion get the latest year, still, with the buttons
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) { show(steps.length - 1); return; }
  show(0);
  const loading = [...$("cover-picture").querySelectorAll("img")].map((image) => image.decode().catch(() => {}));
  Promise.all(loading).then(play);
}

// ---- Monitored sites -----------------------------------------------------
const SHORT_MONTHS = MONTHS.map((name) => name.slice(0, 3));
// "2023-07" -> "Jul 2023", for the picture buttons
const shortMonth = (month) => `${SHORT_MONTHS[Number(month.slice(5)) - 1]} ${month.slice(0, 4)}`;

function renderMonitored(sites) {
  let viewer;   // the viewer for the site on show; rebuilt when the site changes

  function showFrame(site, index) {
    const frame = site.frames[index];
    viewer.show({
      beforeImage: site.before.image, beforeLabel: monthName(site.before.month),
      afterImage: frame.image, afterLabel: monthName(frame.month),
      layerImages: { change: frame.overlay },
      alt: `Satellite pictures of ${site.name}: ${monthName(site.before.month)} and ${monthName(frame.month)}`,
    });
    $("monitor-readout").textContent =
      `${number(frame.hectares_so_far, 1)} hectares changed by ${monthName(frame.month)} (estimated)`;
    [...$("monitor-frames").children].forEach((button, i) => button.setAttribute("aria-pressed", i === index));
    $("monitor-scenes").replaceChildren(...frame.scenes.map((id) => el("li", {}, id)));
    renderTimeline(site, frame.month);
  }

  function showSite(siteIndex) {
    const site = sites[siteIndex];
    [...$("monitor-tabs").children].forEach((tab, i) => tab.setAttribute("aria-selected", i === siteIndex));
    $("monitor-name").textContent = site.name;
    $("monitor-what").textContent = site.what;
    viewer = makeViewer($("monitor-viewer"), site.size, ["change"]);
    $("monitor-toggle").checked = true;
    $("monitor-frames").replaceChildren(...site.frames.map((frame, index) => {
      const button = el("button", { type: "button" }, shortMonth(frame.month));
      button.addEventListener("click", () => showFrame(site, index));
      return button;
    }));
    $("monitor-winter").textContent = site.skips_winter
      ? "Snow hides the ground from November to March, so change over winter is dated to April."
      : "Every month of the year is used at this site.";
    $("monitor-sources").replaceChildren(...site.sources.map((source) =>
      el("li", {}, el("a", { href: source.url, rel: "noopener" }, source.title), `. ${source.by}, ${source.date}.`)));
    $("monitor-table").replaceChildren(table(["Estimated month", "Hectares"],
      site.timeline.filter((row) => row.hectares > 0).map((row) => [monthName(row.month), number(row.hectares, 1)])));
    // Start on the last picture taken in the same month of the year as the earlier one,
    // so the two sides show the same season.
    const sameSeason = site.frames.map((frame) => frame.month.slice(5)).lastIndexOf(site.before.month.slice(5));
    showFrame(site, sameSeason >= 0 ? sameSeason : site.frames.length - 1);
  }

  $("monitor-tabs").replaceChildren(...sites.map((site, index) => {
    const tab = el("button", { type: "button", role: "tab" }, site.name.split(",")[0]);
    tab.addEventListener("click", () => showSite(index));
    return tab;
  }));
  $("monitor-toggle").addEventListener("change", (event) => viewer.setLayerVisible("change", event.target.checked));
  showSite(0);
}

// ---- Timeline: one bar per observed month --------------------------------
// Bars up to the chosen picture are dark; later months are pale.
function renderTimeline(site, uptoMonth) {
  const rows = site.timeline;
  if (site.flagged_hectares === 0) {   // nothing to chart
    $("monitor-chart").replaceChildren(el("p", { class: "empty" },
      "The detector flagged nothing at this site. The scorecard explains why."));
    return;
  }
  const width = 520, height = 190, left = 30, bottom = 34, top = 14;
  const barSpace = (width - left) / rows.length;
  const barWidth = Math.max(3, barSpace - 2);
  const peak = Math.max(...rows.map((row) => row.hectares));
  const step = peak > 100 ? 50 : peak > 40 ? 20 : peak > 10 ? 10 : peak > 4 ? 2 : 1;
  const topValue = Math.ceil(peak / step) * step;
  const y = (value) => top + (height - top - bottom) * (1 - value / topValue);
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Bar chart of hectares of change by estimated month. The same numbers are in the table below.");
  const add = (tag, attributes, text) => {
    const node = document.createElementNS(ns, tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    if (text !== undefined) node.textContent = text;
    svg.append(node);
    return node;
  };

  for (let value = 0; value <= topValue; value += step) {
    add("line", { class: "grid", x1: left, x2: width, y1: y(value), y2: y(value) });
    add("text", { x: left - 6, y: y(value) + 4, "text-anchor": "end" }, value);
  }
  rows.forEach((row, index) => {
    const x = left + index * barSpace + 1;
    const barTop = y(row.hectares);
    // A full-height invisible strip catches the pointer, so thin bars are easy to hit.
    const hit = add("rect", { class: "hit", x: x - 1, y: top, width: barSpace, height: height - top - bottom, tabindex: "0",
      "aria-label": `${monthName(row.month)}: ${number(row.hectares, 1)} hectares` });
    hit.addEventListener("pointermove", (event) => showTip(event.clientX, event.clientY, `${monthName(row.month)}: ${number(row.hectares, 1)} ha`));
    hit.addEventListener("pointerleave", hideTip);
    hit.addEventListener("focus", () => { const box = hit.getBoundingClientRect(); showTip(box.x + box.width / 2, box.y + 20, `${monthName(row.month)}: ${number(row.hectares, 1)} ha`); });
    hit.addEventListener("blur", hideTip);
    add("rect", { class: row.month <= uptoMonth ? "bar" : "bar later", x, y: barTop, width: barWidth,
      height: Math.max(0, height - bottom - barTop), rx: Math.min(2, barWidth / 2), "pointer-events": "none" });
    if (row.hectares === peak) add("text", { class: "value", x: x + barWidth / 2, y: barTop - 4, "text-anchor": "middle" }, `${number(row.hectares, peak < 10 ? 1 : 0)} ha`);
    // Year label under the first observed month of each year. A year with only a month
    // or two at the start of the chart gets no label, so labels do not collide.
    const year = row.month.slice(0, 4);
    const startsYear = index === 0 || rows[index - 1].month.slice(0, 4) !== year;
    const monthsShown = rows.filter((other) => other.month.slice(0, 4) === year).length;
    if (startsYear && (index > 0 || monthsShown >= 4)) {
      add("line", { class: "grid", x1: x - 1, x2: x - 1, y1: height - bottom, y2: height - bottom + 6 });
      add("text", { x: x + 1, y: height - bottom + 18 }, row.month.slice(0, 4));
    }
  });
  $("monitor-chart").replaceChildren(svg);
}

function showTip(x, y, text) {
  const tip = $("tip");
  tip.textContent = text;
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
  tip.hidden = false;
}
function hideTip() { $("tip").hidden = true; }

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
  const fireRow = (label, check) => [label, number(check.precision, 3), number(check.recall, 3),
    win(number(check.f1, 3)), percent(check.false_positive_rate, 2), percent(withinOneMonth(check))];
  $("score-fire").replaceChildren(table(
    ["Site", "Precision", "Recall", "F1", "False alarms", "Dated within a month"],
    [fireRow("Eaton, blind", eaton.truth_check), fireRow("Palisades", palisades.truth_check)]));

  $("score-control").replaceChildren(
    el("span", { class: "figure" }, `${number(control.flagged_percent, 2)}%`),
    el("p", {}, `of the control area was flagged as changed: ${number(control.flagged_hectares, 1)} of ${number(control.site_hectares)} hectares, over ${control.months_used} monthly pictures. The bar set beforehand was 1%.`));

  const desert = data.monitored.find((s) => s.key === "shahroud_missile");
  $("score-desert").replaceChildren(
    el("span", { class: "figure" }, `${number(desert.flagged_hectares)} ha`),
    el("p", {}, `flagged across ${number(desert.site_hectares)} hectares, over ${desert.months_used} monthly pictures from ${number(desert.scenes_used)} satellite scenes.`));

  // Construction: the two solar farms, with the detector set as it runs at the monitored sites.
  const solar = data.construction;
  const solarRow = (label, scores) => [label, `${number(scores.truth_hectares_on_grid)} ha`, `${number(scores.hit_hectares, 1)} ha`,
    percent(scores.recall, 1), `${number(scores.false_alarm_hectares, 1)} ha`];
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
      ["Its own benchmark: 10 OSCD test pairs, F1", f1(a.baseline_pair_mode.all_test_pixels), win(f1(a.network.all_test_pixels))],
      ["Eaton Fire, blind, F1", win(f1(b.eaton_fire.baseline_full)), f1(b.eaton_fire.network)],
      ["Palisades Fire, F1", win(f1(b.palisades_fire.baseline_full)), f1(b.palisades_fire.network)],
      ["No-change control, area flagged (lower is better)", win(`${number(b.yelabuga_control.baseline_full.flagged_percent, 2)}%`), `${number(b.yelabuga_control.network.flagged_percent, 2)}%`],
    ]));

  const gap = data.reflectance_gap;
  $("score-gap").replaceChildren(table(
    ["Site", "Network F1 on top-of-atmosphere", "Network F1 on surface reflectance"],
    [["Palisades Fire", f1(gap.palisades_fire.scores.network_l1c), f1(gap.palisades_fire.scores.network_l2a)],
     ["Eaton Fire", f1(gap.eaton_fire.scores.network_l1c), f1(gap.eaton_fire.scores.network_l2a)]]),
    el("p", { class: "note" }, "The network's score roughly halves on the imagery the monitor uses. It is weak either way, so the mismatch does not change the decision. Two sites and one kind of change: this is a measurement, not a general rule."));
}

// ---- Three versions on unseen sites ----------------------------------------
function renderVersions(v) {
  const farms = v.solar.all_four_farms, cities = v.cities, guard = v.guard;
  const names = { v1: "V1, cropland filter off", v1on: "V1, cropland filter on", v2: "V2", v3: "V3 Prithvi tiny", v4: "V4 Prithvi 100M" };
  const f1 = (scores) => number(scores.f1, 3);
  const minutes = (seconds) => `${Math.round(seconds / 60)} min`;
  const best = (text, yes) => yes ? win(text) : text;
  const prithviRow = (label, size, name, wins) => [label, `${number(v.speed[size].weights / 1e6, 1)} million`,
    `${minutes(v.training[size].solar.training_seconds)} a test`, best(f1(farms[name]), wins), best(f1(cities[name].all_test_pixels), wins),
    f1(guard.eaton_fire[`${name} (solar weights)`]), `${number(guard.yelabuga_control[`${name} (solar weights)`].flagged_percent, 2)}%`];
  // Runs on the rented graphics card come from one results file each.
  const own = "own weights", card = v.on_card;
  const cardRow = (label, run, weights) => [label, `${number(weights / 1e6, 1)} million`,
    `${minutes(run.training_seconds.solar)} a test, on a graphics card`, f1(run.track_s.all_test_pixels[own]), f1(run.track_b.all_test_pixels[own]),
    f1(run.guard.eaton_fire), `${number(run.guard.yelabuga_control.flagged_percent, 2)}%`];
  // The summary table: one row per version, both tracks and the guard sites side by side.
  $("score-versions").replaceChildren(table(
    ["Version", "Weights", "Training", "Solar farms, F1", "City building change, F1", "Eaton Fire, F1", "Control flagged"],
    [
      ["Detector as it stood", "none", "none", f1(farms[names.v1]), f1(cities["V1 pair mode (Milestone 2)"].all_test_pixels),
        f1(guard.eaton_fire.V1), `${number(guard.yelabuga_control.V1.flagged_percent, 2)}%`],
      ["Revised detector", "none", "none", f1(farms[names.v2]), f1(cities["V2 pair mode"].all_test_pixels),
        f1(guard.eaton_fire.V2), `${number(guard.yelabuga_control.V2.flagged_percent, 2)}%`],
      prithviRow("Prithvi, smallest size, fine-tuned", "tiny", names.v3, false),
      prithviRow("Prithvi, mid size, fine-tuned", "100M", names.v4, false),
      cardRow("Prithvi, largest size, fine-tuned", card["300M"], 307518139),
      cardRow("Prithvi, smallest size, trained a second time", card.tiny, v.speed.tiny.weights),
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

  const row = (label, s) => [label, number(s.precision, 3), number(s.recall, 3), f1(s), percent(s.false_positive_rate, 2),
    `${number(s.hit_hectares)} ha`];
  $("score-farms").replaceChildren(table(
    ["Version", "Precision", "Recall", "F1", "False alarms", "Found"],
    [row("Detector as it stood, as run at the monitored sites", farms[names.v1on]),
     row("Detector as it stood, crop field filter off", farms[names.v1]),
     row("Revised detector", farms[names.v2]),
     row("Prithvi, smallest size, fine-tuned", farms[names.v3]),
     row("Prithvi, mid size, fine-tuned", farms[names.v4]),
     row("Prithvi, largest size, fine-tuned", card["300M"].track_s.all_test_pixels[own]),
     row("Prithvi, smallest size, trained a second time", card.tiny.track_s.all_test_pixels[own])]));
  const scarlet = v.solar.farms.solar_test_west_1.versions;
  $("score-farms-note").textContent =
    `Four farms in Texas and California, ${number(Object.values(v.solar.farms).reduce((sum, farm) => sum + farm.outline_hectares, 0))} hectares of panels in all. `
    + `Most false alarms are at one farm in Fresno County, where the revised detector and the smallest Prithvi each flag about ${number(Math.round((scarlet[names.v2].false_alarm_hectares + scarlet[names.v3].false_alarm_hectares) / 200) * 100)} hectares outside the outline and the mid size Prithvi flags ${number(scarlet[names.v4].false_alarm_hectares)}. `
    + `Whether that ground is later building not yet in the database or changed farmland has not been checked, so it counts against them. `
    + `A network trained on solar farm outlines learns solar farms: this is no score for buildings or for a monitored site.`;
}

// ---- Validation sites ----------------------------------------------------
function renderChecked(sites) {
  const viewers = {};   // one viewer per picture size is rebuilt when the tab changes
  function showSite(index) {
    const site = sites[index];
    const viewer = makeViewer($("check-viewer"), site.size, ["flagged", "perimeter"]);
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
    const facts = [["Area flagged", `${number(site.flagged_hectares, 1)} ha (${number(site.flagged_percent, 2)}% of the site)`],
      ["Monthly pictures", `${site.months_used}, from ${scenesAndDates(site)}`]];
    if (check) {
      facts.push([solarSite ? "Mapped solar farm" : "Official perimeter", `${number(check.truth_hectares_official, 1)} ha`],
        ["Precision", number(check.precision, 3)], ["Recall", number(check.recall, 3)], ["F1", number(check.f1, 3)]);
      if (check.truth_month) {
        facts.push(["Confirmed event month", monthName(check.truth_month)],
          ["Correctly flagged pixels dated to that month", percent(check.hits_dated_to_truth_month)]);
      } else {
        facts.push(["First year of operation", check.truth_window[1].slice(0, 4)],
          ["Correctly flagged area", `${number(check.hit_hectares, 1)} ha`]);
      }
    }
    $("check-facts").replaceChildren(table(["", ""], facts));
    $("check-sources").replaceChildren(...site.sources.map((source) =>
      el("li", {}, el("a", { href: source.url, rel: "noopener" }, source.title), `. ${source.by}.`)));
    [...$("check-tabs").children].forEach((tab, i) => tab.setAttribute("aria-selected", i === index));
  }
  const short = { eaton_fire: "Eaton Fire (blind test)", palisades_fire: "Palisades Fire", yelabuga_control: "No-change control",
    solar_orion: "Solar farm, Texas", solar_gemini: "Solar farm, Nevada" };
  $("check-tabs").replaceChildren(...sites.map((site, index) => {
    const tab = el("button", { type: "button", role: "tab" }, short[site.key] || site.name);
    tab.addEventListener("click", () => showSite(index));
    return tab;
  }));
  $("check-flagged").addEventListener("change", (event) => viewers.current.setLayerVisible("flagged", event.target.checked));
  $("check-perimeter").addEventListener("change", (event) => viewers.current.setLayerVisible("perimeter", event.target.checked));
  showSite(0);
}

fetch("data.json").then((response) => response.json()).then((data) => {
  renderTiles(data);
  renderCover(data.monitored[0]);
  renderMonitored(data.monitored);
  renderScorecard(data);
  renderChecked(data.checked);
});
