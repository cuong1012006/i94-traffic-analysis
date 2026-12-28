"use strict";

const byId = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
const metric = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const percent = new Intl.NumberFormat("vi-VN", { style: "percent", maximumFractionDigits: 1 });
const hourText = (hour) => `${String(hour).padStart(2, "0")}:00`;
const dateText = (value) => value.slice(0, 10).split("-").reverse().join("/");
const timeText = (value) => `${value.slice(11, 16)} · ${dateText(value)}`;

function write(id, value) {
  byId(id).textContent = value;
}

function element(tag, value) {
  const node = document.createElement(tag);
  node.textContent = value;
  return node;
}

async function getJson(url, options) {
  const response = await fetch(url, options);
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(typeof payload.detail === "string" ? payload.detail : "Kiểm tra thời điểm, đơn vị và giá trị đã nhập.");
  }
  return payload;
}

function setStatus(screen, message, isError = false) {
  const status = byId(`${screen}-status`);
  status.textContent = message;
  status.classList.toggle("error", isError);
}


const icons = {
  dashboard: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  trend: "M3 17l6-6 4 4 8-9m-6 0h6v6",
  bars: "M4 20V4M4 20h17M9 15v-4M14 15V5M19 15V9",
  database: "M3 6a9 3 0 1 0 18 0 9 3 0 1 0-18 0m0 0v12a9 3 0 0 0 18 0V6M3 12a9 3 0 0 0 18 0",
  help: "M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0m7-3a3 3 0 1 1 4 3c-1 .5-1 1-1 2m0 3h.01",
  pin: "M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 0 1 16 0zm-11 0a3 3 0 1 0 6 0 3 3 0 1 0-6 0",
  left: "m15 6-6 6 6 6", right: "m9 6 6 6-6 6", down: "m6 9 6 6 6-6", close: "M6 6l12 12M6 18 18 6",
  calendar: "M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2M7 3v4m10-4v4M3 10h18m-13 5h.1m4 0h.1m4 0h.1",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4",
  upload: "M12 15V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4",
  car: "m4 10 2-5h12l2 5m-16 0h16l2 3v5H2v-5l2-3zm2 4h2m8 0h2M5 18v2m14-2v2",
  clock: "M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0M12 6v6l4 2",
  layers: "m12 2 10 5-10 5L2 7zM2 12l10 5 10-5M2 17l10 5 10-5",
  check: "M21 11v1a9 9 0 1 1-5-8M8 11l4 4 10-10",
  table: "M3 4h18v16H3zM3 9h18M3 14h18M10 9v11", bolt: "M14 2 4 14h7l-1 8 10-12h-7z",
  arrow: "M4 12h16m-6-6 6 6-6 6", edit: "m4 16-1 5 5-1L21 7l-4-4zM14 6l4 4",
  history: "M3 4v6h6M3 10a9 9 0 1 1 2 8m7-11v5l4 2",
  cloud: "M7 18a5 5 0 0 1-1-10 7 7 0 0 1 13 2 4 4 0 0 1-1 8Z",
};
document.querySelectorAll("[data-icon]").forEach((icon) => {
  icon.setAttribute("aria-hidden", "true");
  icon.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round"><path d="${icons[icon.dataset.icon]}"/></svg>`;
});
byId("help").onclick = () => byId("guide").showModal();
const params = new URLSearchParams(location.search);
const archiveURL = (at) => "/api/forecast?at=" + encodeURIComponent(at);
const dayName = (iso) => ["Chủ nhật", "Thứ hai", "Thứ ba", "Thứ tư", "Thứ năm", "Thứ sáu", "Thứ bảy"][new Date(iso).getUTCDay()];
const displayValue = (n) => n === null ? "—" : number.format(n);
const shiftedDate = (iso, days) => new Date(Date.parse(iso) + days * 86400000).toISOString().slice(0, 10);

function download(name, rows) {
  const text = rows.map((row) => row.map((value) => {
    if (typeof value !== "string") return value ?? "";
    const safe = /^\s*[=+@-]/.test(value) ? "'" + value : value;
    return '"' + safe.replaceAll('"', '""') + '"';
  }).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob(["\uFEFF", text], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.download = name;
  a.href = url;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 3000);
}

function dateBounds(input, config) {
  input.min = config.first_at.slice(0, 10);
  input.max = config.last_at.slice(0, 10);
}

const chart = byId("day-chart");
const tip = byId("chart-tip");

let dayData;
let chartGeometry;
let activeHour = null;
let selectedHour = 16;

function drawDayChart() {
  if (!dayData || !chart.clientWidth) return;
  const {clientWidth: width, clientHeight: height} = chart;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  chart.width = Math.round(width * dpr);
  chart.height = Math.round(height * dpr);
  const ctx = chart.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.font = '12px "Segoe UI", system-ui, sans-serif';
  const color = (name) => getComputedStyle(chart).getPropertyValue("--" + name).trim();
  const values = dayData.hours.map(p => p.volume);
  const previous = dayData.previous_week.volumes;
  const compare = byId("compare").checked && previous.some(v => v !== null);
  byId("compare-legend").hidden = !compare;
  const left = 42, right = width - 19, top = 29, bottom = height - 29;
  const peak = Math.max(...values, ...(compare ? previous : []), 1);
  const tick = Math.max(250, Math.ceil(peak / 1000) * 250);
  const x = hour => left + (right - left) * hour / 23;
  const y = value => bottom - (bottom - top) * value / (tick * 4);
  chartGeometry = { left, right, x, y, width, compare };
  ctx.fillStyle = color("muted");
  ctx.textAlign = "left";
  ctx.fillText("Xe/giờ", 1, 11);
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  for (let i = 0; i <= 4; i++) {
    const lineY = y(i * tick);
    ctx.strokeStyle = color("chart-grid");
    ctx.setLineDash(i ? [4,4] : []);
    ctx.beginPath();
    ctx.moveTo(left, lineY);
    ctx.lineTo(right, lineY);
    ctx.stroke();
    ctx.fillText(number.format(i * tick), left - 8, lineY);
  }
  ctx.textAlign = "center";
  const ticks = width < 470 ? [0,6,12,18,23] : [0,3,6,9,12,15,18,21,23];
  for (const hour of ticks) ctx.fillText(hourText(hour), x(hour), bottom + 19);

  // Mỗi đoạn dừng ở giờ thiếu. Chỉ dùng đường cong để nối các giờ kề nhau.
  function segment(data, h) {
    const dx = (x(h) - x(h - 1)) * .38;
    ctx.bezierCurveTo(x(h - 1) + dx, y(data[h - 1]), x(h) - dx, y(data[h]), x(h), y(data[h]));
  }
  if (!values.includes(null)) {
    const fill = ctx.createLinearGradient(0, top, 0, bottom);
    fill.addColorStop(0, "rgba(22,103,246,.22)");
    fill.addColorStop(1, "rgba(22,103,246,.012)");
    ctx.beginPath();
    ctx.moveTo(left, y(values[0]));
    for (let h = 1; h < 24; h++) segment(values, h);
    ctx.lineTo(right, bottom);
    ctx.lineTo(left, bottom);
    ctx.fillStyle = fill;
    ctx.fill();
  }
  function plot(data, secondary) {
    ctx.lineWidth = secondary ? 2 : 3;
    ctx.lineCap = "round";
    data.forEach((v,h) => {
      if (v === null) return;
      const gap = !secondary && (!dayData.hours[h].observed || (h && !dayData.hours[h-1].observed));
      const ink = secondary ? color("previous") : color(gap ? "chart-missing" : "chart-line");
      if (h && data[h-1] !== null) {
        ctx.strokeStyle = ink;
        ctx.setLineDash(secondary || gap ? [5,5] : []);
        ctx.beginPath();
        ctx.moveTo(x(h-1), y(data[h-1]));
        segment(data,h);
        ctx.stroke();
      }
      if ((data[h-1] == null && data[h+1] == null) || (!secondary && !dayData.hours[h].observed)) {
        ctx.fillStyle = ink;
        ctx.beginPath();
        ctx.arc(x(h),y(v),3,0,2*Math.PI);
        ctx.fill();
      }
    });
  }
  if (compare) plot(previous,true);
  plot(values,false);
  const mark = activeHour ?? selectedHour;
  if (values[mark] != null) {
    ctx.strokeStyle = "#75a0ef";
    ctx.lineWidth = 1.3;
    ctx.setLineDash([4,4]);
    ctx.beginPath();
    ctx.moveTo(x(mark),top);
    ctx.lineTo(x(mark),bottom);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.strokeStyle = "white";
    ctx.lineWidth = 2;
    ctx.fillStyle = color(dayData.hours[mark].observed ? "chart-line" : "chart-missing");
    ctx.beginPath();
    ctx.arc(x(mark),y(values[mark]),5.5,0,2*Math.PI);
    ctx.fill();
    ctx.stroke();
  }
  if (!dayData.observed_hours && !compare) ctx.fillText("Ngày này thiếu toàn bộ bản ghi", (left+right)/2, height/2);
}
new ResizeObserver(drawDayChart).observe(byId("plot-area"));
byId("compare").onchange = drawDayChart;
function hoverEnd() {
  tip.hidden = true;
  activeHour = null;
  drawDayChart();
}
function eventHour(event) {
  const {left,right} = chartGeometry;
  return Math.round((event.offsetX - left) / (right - left) * 23);
}
chart.onpointerleave = hoverEnd;
chart.onpointermove = event => {
  if (!chartGeometry) return;
  const { x, y, width, compare } = chartGeometry;
  const hour = eventHour(event);
  const point = dayData.hours[hour];
  if (!point) return hoverEnd();
  activeHour = hour;
  drawDayChart();
  const prev = dayData.previous_week.volumes[hour];
  const value = point.volume === null ? "Thiếu số liệu" : displayValue(point.volume) + " xe" + (point.observed ? "" : " (nội suy)");
  tip.textContent = hourText(hour) + " · " + value + (compare ? "\nTuần trước · " + (prev === null ? "Thiếu số liệu" : displayValue(prev) + " xe") : "");
  tip.hidden = false;
  tip.style.left = Math.max(0, Math.min(x(hour) - tip.offsetWidth / 2, width - tip.offsetWidth)) + "px";
  tip.style.top = Math.max(0, y(point.volume ?? 0) - tip.offsetHeight - 12) + "px";
};
chart.onclick = event => {
  const h = eventHour(event);
  if (dayData.hours[h]?.observed) showQuick(h);
};

function renderWeekHeatmap(week, selectedDate) {
  const weekdays = ["Th 2", "Th 3", "Th 4", "Th 5", "Th 6", "Th 7", "CN"];
  const firstDay = dateText(week[0].date);
  const lastDay = dateText(week.at(-1).date);
  const counts = week.flatMap(({ volumes }) => volumes.filter((volume) => volume !== null));
  const maximum = Math.max(0, ...counts);
  write("week-range", `${firstDay} – ${lastDay} · Số xe quan sát theo giờ`);
  byId("week-scale").hidden = counts.length === 0;
  write("week-maximum", `${number.format(maximum)} xe/giờ`);

  const table = document.createElement("table");
  table.className = "week-table";
  table.setAttribute("aria-label", "Lưu lượng quan sát theo ngày và giờ. Dùng các phím mũi tên để di chuyển giữa các ô.");
  const header = table.createTHead().insertRow();
  header.append(element("th", "Giờ"));
  for (let hour = 0; hour < 24; hour += 1) {
    const heading = element("th", hour % 3 === 0 ? hourText(hour).slice(0, 2) : "");
    heading.scope = "col";
    heading.setAttribute("aria-label", hourText(hour));
    header.append(heading);
  }

  const body = table.createTBody();
  const cells = week.map(({ date, volumes }, dayIndex) => {
    const row = body.insertRow();
    if (date === selectedDate) row.className = "current-day";
    const heading = element("th", `${weekdays[dayIndex]} · ${dateText(date).slice(0, 5)}`);
    heading.scope = "row";
    row.append(heading);
    return volumes.map((volume, hour) => {
      const cell = row.insertCell();
      const button = element("button", "");
      const value = volume === null ? "Thiếu bản ghi" : `${number.format(volume)} xe/giờ`;
      const label = `${hourText(hour)} · ${dateText(date)} · ${value}`;
      button.className = "heat-cell";
      button.type = "button";
      button.tabIndex = -1;
      button.title = label;
      button.setAttribute("aria-label", label);
      button.dataset.day = dayIndex;
      button.dataset.hour = hour;
      button.dataset.source = volume === null ? "missing" : "observed";
      if (volume !== null) button.style.setProperty("--heat", `${9 + 83 * volume / Math.max(1, maximum)}%`);
      cell.append(button);
      return button;
    });
  });

  const selectedIndex = week.findIndex(({ date }) => date === selectedDate);
  let active = cells[selectedIndex][0];
  active.tabIndex = 0;
  const read = (button) => write("week-reading", button.title);
  read(active);
  table.addEventListener("focusin", (event) => {
    const button = event.target.closest(".heat-cell");
    if (!button) return;
    active.tabIndex = -1;
    active = button;
    active.tabIndex = 0;
    read(active);
  });
  table.addEventListener("pointerover", (event) => {
    const button = event.target.closest(".heat-cell");
    if (button) read(button);
  });
  table.addEventListener("pointerleave", () => read(active));
  const movements = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };
  table.addEventListener("keydown", (event) => {
    const move = movements[event.key];
    if (!move || !event.target.matches(".heat-cell")) return;
    event.preventDefault();
    const day = Math.max(0, Math.min(6, Number(active.dataset.day) + move[0]));
    const hour = Math.max(0, Math.min(23, Number(active.dataset.hour) + move[1]));
    cells[day][hour].focus();
  });
  table.addEventListener("click", event => {
    const cell = event.target.closest(".heat-cell");
    if (!cell || cell.dataset.source !== "observed") return;
    loadDay(week[cell.dataset.day].date, Number(cell.dataset.hour));
    byId("day-screen").scrollIntoView();
  });
  byId("week-map").replaceChildren(table);
}


let quickRequest = 0;
async function showQuick(hour) {
  const id = ++quickRequest;
  const picker = byId("quick-hour");
  const link = byId("quick-link");
  selectedHour = hour;
  picker.value = String(hour);
  picker.disabled = hour === null;
  drawDayChart();
  byId("quick-result").hidden = true;
  link.href = "/du-bao";
  link.firstChild.nodeValue = "Nhập số liệu mới";
  if (hour === null) {
    write("quick-state", "Chưa có số đo để dự báo. Chọn ngày khác hoặc nhập số liệu mới.");
    return;
  }
  const at = dayData.date + "T" + hourText(hour);
  write("quick-state", "Đang dự báo…");
  try {
    const result = await getJson(archiveURL(at));
    if (id !== quickRequest) return;
    write("quick-state", "");
    byId("quick-result").hidden = false;
    displayPrediction(result, "quick");
    link.href = "/du-bao?at=" + at;
    link.firstChild.nodeValue = "Xem chi tiết dự báo";
  } catch (error) {
    if (id === quickRequest) write("quick-state", error.message);
  }
}

function renderDay(day, preferredHour) {
  const prev = day.previous_week;
  const observed = day.hours.filter(h => h.observed);
  const peak = observed.reduce((peak, h) => !peak || h.volume > peak.volume ? h : peak, null);
  const interpolated = day.day_type ? 24 - day.observed_hours : 0;
  const coverage = interpolated ? interpolated + " giờ nội suy" : day.observed_hours === 24 ? "Đủ 24 giờ" : (24-day.observed_hours) + " giờ thiếu";
  write("day-count", day.observed_hours + "/24");
  write("day-imputed", coverage);
  byId("day-imputed").classList.toggle("sr-only", !interpolated && day.observed_hours === 24);
  byId("observation-strip").title = coverage;
  write("day-total-label", day.total_24h === null ? "Tổng xe quan sát" : "Tổng lưu lượng");
  write("day-total", displayValue(day.total_24h ?? day.observed_total));
  const delta = day.total_24h !== null && prev.total_24h > 0 ? day.total_24h / prev.total_24h - 1 : null;
  write("day-change", delta === null ? "" : (delta > 0 ? "↑ " : delta < 0 ? "↓ " : "") + percent.format(Math.abs(delta)));
  write("day-compare", delta === null ? (day.observed_hours < 22 ? coverage : "Thiếu mốc tuần trước") : "so với " + dateText(prev.date).slice(0,5));
  write("peak-label", day.observed_hours < 24 ? "Đỉnh quan sát" : "Giờ cao điểm");
  write("peak-at", peak ? hourText(peak.hour) : "—");
  write("peak-volume", peak ? number.format(peak.volume) + " xe/giờ" : "Chưa có quan sát");
  write("day-type", day.day_type ?? "Chưa đủ dữ liệu");
  write("day-flag", day.anomaly ?? "Cần ít nhất 22 giờ");
  byId("day-flag").classList.toggle("attention", day.anomaly !== "Trong ngưỡng");
  write("day-context", day.holiday ?? (day.cluster === null ? "" : "Cụm " + day.cluster));
  write("chart-date", dateText(day.date));
  write("compare-date", dateText(prev.date));
  byId("imputed-legend").hidden = !interpolated;
  byId("compare").disabled = prev.volumes.every(v => v === null);
  byId("compare").closest("label").hidden = byId("compare").disabled;
  const rows = day.hours.map(point => {
    const row = document.createElement("tr");
    const label = element("th", hourText(point.hour));
    label.scope = "row";
    const source = point.observed ? "Quan sát" : point.volume === null ? "Thiếu bản ghi" : "Nội suy";
    const action = element("td", "—");
    if (point.observed) {
      const a = element("a","Xem");
      a.className = "link";
      a.href = "/du-bao?at=" + day.date + "T" + hourText(point.hour);
      a.setAttribute("aria-label","Dự báo từ " + hourText(point.hour));
      action.replaceChildren(a);
    }
    row.append(label, element("td", displayValue(point.volume)), element("td", source), element("td", displayValue(prev.volumes[point.hour])), action);
    return row;
  });
  byId("day-table").replaceChildren(...rows);
  const hourMarks = day.hours.map(point => {
    const mark = document.createElement("span");
    mark.dataset.source = point.observed ? "observed" : point.volume === null ? "missing" : "imputed";
    return mark;
  });
  byId("observation-strip").replaceChildren(...hourMarks);
  tip.hidden = true;
  activeHour = null;
  renderWeekHeatmap(day.week, day.date);
  byId("quick-hour").replaceChildren(...observed.map(p => new Option(hourText(p.hour),p.hour)));
  const chosen = observed.find(p => p.hour === preferredHour) ?? observed.at(-1);
  showQuick(chosen?.hour ?? null);
}

let dayRequest = 0;
async function loadDay(date, hour = 16) {
  const input = byId("day-input");
  const id = ++dayRequest;
  input.value = date;
  write("date-label", dayName(date) + ", " + dateText(date));
  byId("prev-day").disabled = date <= input.min;
  byId("next-day").disabled = date >= input.max;
  byId("export-day").disabled = true;
  byId("day-content").hidden = true;
  setStatus("day", "Đang tải số liệu…");
  try {
    const result = await getJson("/api/days/" + date);
    if (id !== dayRequest) return;
    dayData = result;
    history.replaceState(null, "", "/?date=" + date);
    setStatus("day", "");
    byId("day-content").hidden = false;
    byId("export-day").disabled = !result.observed_hours;
    renderDay(result, hour);
  } catch (error) {
    if (id === dayRequest) setStatus("day", error.message, true);
  }
}

function setupDay(config) {
  const input = byId("day-input");
  dateBounds(input,config);
  input.value = params.get("date") || config.default_day;
  if (!input.checkValidity()) input.value = config.default_day;
  input.onclick = () => {
    if (input.showPicker && navigator.userActivation?.isActive) input.showPicker();
  };
  input.onchange = () => {
    if (input.checkValidity()) loadDay(input.value);
    else if (dayData) input.value = dayData.date;
  };
  byId("prev-day").onclick = () => loadDay(shiftedDate(input.value,-1));
  byId("next-day").onclick = () => loadDay(shiftedDate(input.value,1));
  byId("quick-hour").onchange = event => showQuick(Number(event.target.value));
  byId("export-day").onclick = () => {
    const day = dayData;
    download("I94-" + day.date + ".csv", [
      ["date_time", "traffic_volume", "interpolated_volume", "previous_week_volume", "day_type", "anomaly"],
      ...day.hours.map(p => [day.date + " " + hourText(p.hour), p.observed ? p.volume : null,
        p.observed ? null : p.volume, day.previous_week.volumes[p.hour], day.day_type, day.anomaly])
    ]);
  };
  return loadDay(input.value);
}

const featureLabels = {
  volume_t_1: "lưu lượng t−1", volume_t_2: "lưu lượng t−2",
  volume_t_24: "lưu lượng hôm trước", volume_t_168: "lưu lượng tuần trước",
  temp: "nhiệt độ", rain_1h: "mưa", snow_1h: "tuyết", clouds_all: "mây",
  weather_main: "nhóm thời tiết", weather_description: "mô tả thời tiết",
};

function renderForecastHistory(history) {
  const peak = Math.max(0, ...history.map(({ volume }) => volume ?? 0));
  const step = Math.max(500, Math.ceil(peak / 1500) * 500);
  const maximum = step * 3;
  const start = history[0].at;
  const end = history.at(-1).at;
  write("history-range", `${timeText(start)} đến ${timeText(end)} · Xe/giờ`);
  const axis = [maximum, step * 2, step, 0].map((value) => element("span", number.format(value)));
  byId("history-axis").replaceChildren(...axis);

  const bars = history.map(({ at, volume }) => {
    const bar = element("span", "");
    bar.className = "history-column";
    bar.dataset.source = volume === null ? "missing" : at === end ? "current" : "observed";
    bar.title = `${timeText(at)} · ${volume === null ? "Thiếu bản ghi" : `${number.format(volume)} xe/giờ`}`;
    if (volume !== null) bar.style.setProperty("--bar-height", `${100 * volume / maximum}%`);
    return bar;
  });
  byId("history-bars").replaceChildren(...bars);
  byId("history-times").replaceChildren(
    element("span", start.slice(11, 16)),
    element("span", history[12].at.slice(11, 16)),
    element("span", `${end.slice(11, 16)} (t)`),
  );

  const tableRows = history.map(({ at, volume }) => {
    const row = document.createElement("tr");
    const time = element("th", timeText(at));
    time.scope = "row";
    row.append(time, element("td", volume === null ? "Thiếu bản ghi" : number.format(volume)));
    return row;
  });
  byId("history-table").replaceChildren(...tableRows);
}


function displayPrediction(result, prefix) {
  const quick = prefix === "quick";
  byId(quick ? "quick-prediction" : "forecast-card").dataset.level = result.level;
  write(prefix + "-level", result.level);
  write(prefix + "-target", timeText(result.target_at));
  const probability = result.probabilities.find(p => p.level === result.level).value;
  write(prefix + "-percent", percent.format(probability));
  byId(prefix + "-ring").style.setProperty("--fill", probability * 100 + "%");
  byId(prefix + "-ring").title = "Xác suất ước tính của mức " + result.level;

  const bars = result.probabilities.map(({ level, value }) => {
    const row = document.createElement("div");
    row.className = "probability";
    row.dataset.level = level;
    const progress = document.createElement("progress");
    progress.max = 1;
    progress.value = value;
    progress.setAttribute("aria-label", `Xác suất mức ${level}`);
    row.append(element("span", level), progress, element("strong", percent.format(value)));
    return row;
  });
  byId(quick ? "quick-probs" : "probability-list").replaceChildren(...bars);
}


const weatherGroups = {
  Clear: ["Trời quang", "sky is clear"], Clouds: ["Có mây","few clouds","scattered clouds","broken clouds","overcast clouds"],
  Rain: ["Mưa","light rain","moderate rain","heavy intensity rain","very heavy rain","freezing rain","light intensity shower rain","proximity shower rain"],
  Drizzle: ["Mưa phùn","drizzle","light intensity drizzle","heavy intensity drizzle","shower drizzle"],
  Thunderstorm: ["Dông","thunderstorm","thunderstorm with rain","thunderstorm with light rain","thunderstorm with heavy rain","thunderstorm with drizzle","thunderstorm with light drizzle","proximity thunderstorm","proximity thunderstorm with rain","proximity thunderstorm with drizzle"],
  Snow: ["Tuyết","snow","light snow","heavy snow","light rain and snow","light shower snow","shower snow","sleet"],
  Mist: ["Sương mỏng","mist"], Fog: ["Sương mù","fog"], Haze: ["Mù khô","haze"], Squall: ["Gió giật","SQUALLS"], Smoke: ["Khói","smoke"]
};
const sourceLabels = {manual:"Nhập tay",archive:"Lịch sử I-94",csv:"Tệp CSV"};
const descriptions = {
  Clouds: ["Ít mây","Mây rải rác","Nhiều mây","Mây phủ kín"],
  Rain: ["Mưa nhẹ","Mưa vừa","Mưa to","Mưa rất to","Mưa đóng băng","Mưa rào nhẹ","Mưa rào gần điểm đo"],
  Drizzle: ["Mưa phùn","Mưa phùn nhẹ","Mưa phùn nặng hạt","Mưa phùn từng đợt"],
  Snow: ["Tuyết","Tuyết nhẹ","Tuyết dày","Mưa nhẹ kèm tuyết","Tuyết rào nhẹ","Tuyết rào dày","Mưa tuyết"],
  Thunderstorm: ["Dông","Dông có mưa","Dông có mưa nhẹ","Dông có mưa to","Dông có mưa phùn","Dông có mưa phùn nhẹ","Dông gần điểm đo","Dông kèm mưa gần điểm đo","Dông kèm mưa phùn gần điểm đo"]
};

function lastCompletedHour() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone:"America/Chicago", year:"numeric", month:"2-digit", day:"2-digit", hour:"2-digit", hourCycle:"h23"
  }).formatToParts(new Date(Date.now()-3600000));
  const fields = Object.fromEntries(parts.map(p => [p.type,p.value]));
  return fields.year+"-"+fields.month+"-"+fields.day+"T"+fields.hour+":00";
}

function renderForecast(result, config) {
  displayPrediction(result,"forecast");
  const source = sourceLabels[result.source] + (result.observed_hours ? " · " + number.format(result.observed_hours) + " giờ" : "");
  write("forecast-source",source);
  write("forecast-model",result.model_name);
  write("forecast-at",timeText(result.at));
  write("forecast-volume",number.format(result.volume_at) + " xe/giờ");
  const temp = result.observations.temp_c;
  const weather = [weatherGroups[result.weather_at]?.[0],temp === null ? null : number.format(temp) + " °C"];
  write("forecast-weather",weather.filter(Boolean).join(" · ") || "Chưa có dữ liệu");
  const messages = [];
  if (result.missing_features.length) {
    const labels = result.missing_features.map(key => featureLabels[key] ?? key);
    messages.push("Mô hình đã điền giá trị từ tập huấn luyện cho " + labels.join(", ") + ".");
  }
  if (result.volume_at > config.max_observed) messages.push("Số xe vượt mức cao nhất trong dữ liệu huấn luyện. Dự báo có thể kém tin cậy.");
  if (result.source !== "archive" && result.at.slice(0,16) > lastCompletedHour()) messages.push("Giờ đã chọn chưa kết thúc ở Minnesota. Chỉ xem kết quả như một tình huống giả định.");
  byId("forecast-missing").hidden = !messages.length;
  write("forecast-missing",messages.join(" "));
  byId("history-panel").hidden = !result.history.length;
  if (result.history.length) renderForecastHistory(result.history);
  byId("forecast-empty").hidden = true;
  byId("forecast-content").hidden = false;
  byId("export-forecast").hidden = false;
  byId("export-forecast").onclick = () => download("I94-du-bao-" + result.at.slice(0,13).replace("T","-") + ".csv", [
    ["nguon","gio_quan_sat","gio_du_bao","mo_hinh","muc_du_bao","p_thap","p_vua","p_cao",...Object.keys(result.observations),"truong_thieu"],
    [source,result.at,result.target_at,result.model_name,result.level,...result.probabilities.map(p=>p.value),...Object.values(result.observations),result.missing_features.join(" / ")]
  ]);
}

function setupForecast(config) {
  const manual = byId("manual-form");
  const archive = byId("archive-form");
  const file = byId("csv-form");
  const tabs = [...document.querySelectorAll("[data-mode]")];
  let mode;
  let requestId = 0;
  const [low, high] = config.cutoffs;
  const ranges = ["≤ " + number.format(low), number.format(Math.floor(low)+1) + " – " + number.format(high), "> " + number.format(high)];
  byId("threshold-grid").replaceChildren(...config.class_names.map((level,i) => {
    const item = element("div","");
    item.append(element("strong",level),element("span",ranges[i]));
    return item;
  }));
  for (const [key,[group,...items]] of Object.entries(weatherGroups)) {
    const section = document.createElement("optgroup");
    section.label = group;
    items.forEach((name,i) => {
      const option = new Option(descriptions[key]?.[i] || group, name);
      option.dataset.main = key;
      section.append(option);
    });
    manual.elements.weather_description.append(section);
  }
  for (const form of [manual,archive]) {
    for (let h=0; h<24; h++) form.elements.hour.add(new Option(hourText(h)));
  }
  function setTime(form,at) {
    form.elements.date.value = at.slice(0,10);
    form.elements.hour.value = at.slice(11,16);
  }
  const timestamp = form => form.elements.date.value + "T" + form.elements.hour.value;
  setTime(manual,lastCompletedHour());
  dateBounds(archive.elements.date,config);
  const requested = params.get("at") || "";
  setTime(archive, /^\d{4}-\d{2}-\d{2}T\d{2}:00$/.test(requested) ? requested : config.last_at);
  if (!archive.checkValidity()) setTime(archive,config.last_at);
  write("archive-dates","Dữ liệu từ " + dateText(config.first_at) + " đến " + dateText(config.last_at) + ". Một số giờ bị thiếu bản ghi.");

  function clearResult() {
    requestId++;
    setStatus("forecast","");
    byId("forecast-content").hidden = true;
    byId("history-panel").hidden = true;
    byId("export-forecast").hidden = true;
    byId("forecast-empty").hidden = false;
    byId("archive-day").href = "/?date=" + archive.elements.date.value;
    const prompt = {
      manual: ["Nhập số xe để bắt đầu","Chọn giờ đã đo xong hoặc dùng mẫu năm 2018 để thử mô hình."],
      csv: ["Chọn tệp số liệu","Web sẽ tìm đúng các mốc cách giờ mới nhất 1, 2, 24 và 168 giờ, kể cả khi tệp bị đứt quãng."],
      archive: ["Chọn giờ cần tra cứu","Nhấn Dự báo để xem kết quả cho giờ kế tiếp."]
    };
    write("empty-title",prompt[mode][0]);
    write("empty-copy",prompt[mode][1]);
  }

  function query() {
    if (mode === "archive") return getJson(archiveURL(timestamp(archive)));
    if (mode === "csv") {
      const input = file.elements.file.files[0];
      if (!input || !input.size || input.size > 5*1024*1024) throw new Error("Chọn tệp có dữ liệu và dung lượng tối đa 5 MB.");
      return getJson("/api/forecast/csv", {method:"POST", headers:{"Content-Type":"text/csv"}, body:input});
    }
    const body = {at:timestamp(manual)};
    for (const field of manual.querySelectorAll('input[type="number"]')) {
      if (field.value !== "") body[field.name] = field.valueAsNumber;
    }
    const weather = manual.elements.weather_description.selectedOptions[0];
    if (weather.value) {
      body.weather_main = weather.dataset.main;
      body.weather_description = weather.value;
    }
    return getJson("/api/forecast/manual", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  }

  async function run(scroll) {
    clearResult();
    const id = ++requestId;
    const submit = byId(mode + "-form").querySelector('button[type="submit"]');
    submit.disabled = true;
    setStatus("forecast","Đang tính dự báo…");
    try {
      const result = await query();
      if (id !== requestId) return;
      if (mode === "archive") history.replaceState(null,"","/du-bao?at=" + timestamp(archive));
      renderForecast(result,config);
      setStatus("forecast","");
      if (scroll && window.matchMedia("(max-width:920px)").matches) document.querySelector(".forecast-output").scrollIntoView();
    } catch (error) {
      if (id === requestId) setStatus("forecast",error.message,true);
    } finally {
      submit.disabled = false;
    }
  }

  function switchMode(next) {
    if (next === mode) return;
    mode = next;
    for (const tab of tabs) {
      const selected = tab.dataset.mode === mode;
      tab.setAttribute("aria-pressed", String(selected));
      byId(tab.dataset.mode + "-form").hidden = !selected;
    }
    clearResult();
    history.replaceState(null,"",mode === "manual" ? "/du-bao" : "/du-bao?mode=" + mode);
    if (mode === "archive" && archive.checkValidity()) run(false);
  }
  for (const tab of tabs) {
    tab.onclick = () => switchMode(tab.dataset.mode);
    const form = byId(tab.dataset.mode + "-form");
    form.addEventListener("input", clearResult);
    form.onsubmit = event => {event.preventDefault(); run(true);};
  }
  manual.onreset = () => {
    clearResult();
    setTimeout(() => setTime(manual,lastCompletedHour()),0);
  };
  manual.addEventListener("invalid", event => {
    const details = event.target.closest("details");
    if (details) details.open = true;
  },true);
  byId("fill-example").onclick = async () => {
    clearResult();
    const id = ++requestId;
    try {
      const example = await getJson(archiveURL(config.last_at));
      if (id !== requestId) return;
      setTime(manual,example.at);
      for (const [key,value] of Object.entries(example.observations)) {
        if (manual.elements[key]) manual.elements[key].value = value ?? "";
      }
      setStatus("forecast","Đã điền mẫu " + timeText(example.at) + " từ I-94. Nhấn Dự báo để tính kết quả.");
    } catch (error) {
      if (id === requestId) setStatus("forecast",error.message,true);
    }
  };
  switchMode(requested ? "archive" : tabs.some(t=>t.dataset.mode===params.get("mode")) ? params.get("mode") : "manual");
}
function renderMatrix(matrix, labels) {
  const table = document.createElement("table");
  table.className = "matrix";
  table.setAttribute("aria-label", "Ma trận nhầm lẫn, hàng thực tế và cột dự báo");
  const head = table.createTHead().insertRow();
  head.append(element("th", ""));
  for (const label of labels) {
    const cell = element("th", label);
    cell.scope = "col";
    head.append(cell);
  }
  const max = Math.max(...matrix.flat(), 1);
  const body = table.createTBody();
  for (const [index, values] of matrix.entries()) {
    const row = body.insertRow();
    const label = element("th", labels[index]);
    label.scope = "row";
    row.append(label);
    for (const value of values) {
      const cell = element("td", number.format(value));
      const relative = value / max;
      const intensity = 8 + Math.round(relative * 86);
      cell.style.background = `color-mix(in srgb, var(--accent) ${intensity}%, var(--surface-raised))`;
      if (intensity >= 66) cell.style.color = "var(--accent-ink)";
      row.append(cell);
    }
  }
  byId("matrix-content").replaceChildren(table);
}

function scoreCell(method, label, value, formatted) {
  const cell = element("td", formatted);
  const meter = document.createElement("meter");
  meter.min = 0;
  meter.max = 1;
  meter.value = value;
  meter.setAttribute("aria-label", `${label} của ${method}`);
  cell.append(meter);
  return cell;
}

async function setupEvaluation() {
  setStatus("evaluation", "Đang nạp kết quả…");
  const evaluation = await getJson("/api/evaluation");
  const splitSelect = byId("evaluation-split");
  const methodSelect = byId("matrix-method");
  const names = { validation: "Validation · 2017", test: "Test · 2018" };

  function refreshMatrix() {
    const rows = evaluation.splits[splitSelect.value];
    const selected = rows.find((row) => row.method === methodSelect.value);
    renderMatrix(selected.confusion_matrix, evaluation.class_names);
  }

  function refreshSplit() {
    const split = splitSelect.value;
    const previousMethod = methodSelect.value;
    const rows = evaluation.splits[split];
    const chosen = rows.find((row) => row.method === evaluation.model_name);
    write("evaluation-model", evaluation.model_name);
    write("evaluation-f1", metric.format(chosen.macro_f1));
    write("evaluation-recall", percent.format(chosen.recall_high));
    write("evaluation-f1-split", names[split]);
    write("evaluation-recall-split", names[split]);
    write("evaluation-coverage", `${number.format(chosen.samples)}/${number.format(evaluation.valid_pairs[split])} mẫu có mốc tuần trước`);

    const tableRows = rows.map((result) => {
      const row = document.createElement("tr");
      row.classList.toggle("selected", result.method === evaluation.model_name);
      const method = element("th", result.method);
      method.scope = "row";
      row.append(
        method,
        scoreCell(result.method, "Macro-F1", result.macro_f1, metric.format(result.macro_f1)),
        scoreCell(result.method, "Recall lớp Cao", result.recall_high, percent.format(result.recall_high)),
      );
      return row;
    });
    byId("evaluation-table").replaceChildren(...tableRows);
    methodSelect.replaceChildren(...rows.map((row) => new Option(row.method)));
    methodSelect.value = rows.some((row) => row.method === previousMethod) ? previousMethod : evaluation.model_name;
    refreshMatrix();
  }

  const [p33, p67] = evaluation.cutoffs.map((cutoff) => number.format(cutoff));
  write("evaluation-cutoffs", `Hai ngưỡng học từ tập huấn luyện là ${p33} và ${p67} xe/giờ. Chúng phản ánh phân bố trong CSV.`);
  splitSelect.addEventListener("change", refreshSplit);
  methodSelect.addEventListener("change", refreshMatrix);
  refreshSplit();
  byId("evaluation-content").hidden = false;
  setStatus("evaluation", "");
}

async function start() {
  const screens = { "/": "day", "/du-bao": "forecast", "/danh-gia": "evaluation" };
  const screen = screens[window.location.pathname] ?? "day";
  byId(`${screen}-screen`).hidden = false;
  document.querySelector(`[data-nav="${screen}"]`).setAttribute("aria-current", "page");
  document.title = `${byId(`${screen}-screen`).querySelector("h1").textContent} · I-94`;
  try {
    const config = await getJson("/api/metadata");
    write("data-range", `${dateText(config.first_at)} – ${dateText(config.last_at)}`);
    if (screen === "day") await setupDay(config);
    if (screen === "forecast") await setupForecast(config);
    if (screen === "evaluation") await setupEvaluation();
  } catch (error) {
    setStatus(screen, `Chưa tải được dữ liệu. ${error.message}`, true);
  }
}

start();
