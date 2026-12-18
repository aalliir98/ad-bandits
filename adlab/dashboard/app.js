"use strict";
const $ = (id) => document.getElementById(id);
const data = JSON.parse($("data").textContent),
  ref = data.archive;
const glyphs = {
  lab: "M9 3h6m-5 0v7l-6 9q-.6 2 2 2h12q2.6 0 2-2l-6-9V3M8 14h8",
  chart: "M4 20V4m0 16h17M8 15l4-5 3 2 6-7",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2",
  layers: "M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
  split: "M5 4v5c0 3 3 4 7 4s7 1 7 5v2m-3-3 3 3 3-3M5 20v-1c0-3 1-4 3-5m8-3c2-1 3-2 3-5V4m-3 3 3-3 3 3",
  book: "M12 6Q7 3 3 5v14q4-2 9 1 5-3 9-1V5q-5-2-9 1v14",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
  settings: "M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  play: "M7 4v16l13-8z",
  calendar: "M4 5h16v16H4zM8 3v4m8-4v4M4 10h16",
  click: "M4 4l16 7-7 2-2 7zM14 14l6 6",
  hash: "M10 3 6 21M18 3l-4 18M4 9h17M3 15h17",
  goal: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 12h.1",
  loss: "M3 5l7 8 4-4 7 9m-6 0h6v-6",
};
const icon = (k) =>
  '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  glyphs[k] +
  '"/></svg>';
const modes = { delayed: "تأخیری", same_day: "پایان روز", immediate: "فوری" };
const methods = {
  wait: "انتظار تا نتیجهٔ قطعی",
  joint: "مدل مشترک",
  weighted: "وزن‌دهی",
  survival: "تحلیل بقا",
  naive: "صفر موقت",
  mature: "دادهٔ بالغ",
  same_day: "پایان روز",
};
const metrics = {
  ipm: "نصب در هزار نمایش",
  installs: "تعداد نصب",
  ctr_pct: "نرخ کلیک (٪)",
  regret: "پشیمانی تجمعی",
  best_pct: "انتخاب بهینه (٪)",
};
const sections = { 0: "محیط آزمایش", 1: "نتایج ثبت‌شده", 5: "ارائه" };
const menus = [
  ["lab", "شبیه‌ساز", "مقایسهٔ الگوریتم‌ها", "آزمایشگاه تعاملی"],
  ["chart", "انتخاب تبلیغ", "عملکرد سیاست‌های انتخاب تبلیغ", "فاز ۲"],
  ["clock", "تأخیر نصب", "یادگیری با بازخورد دیررس", "فاز ۳"],
  ["layers", "ارزیابی آفلاین", "ارزیابی آفلاین سیاست‌ها", "فاز ۴  /  OPE"],
  ["split", "آزمایش A/B", "آزمایش تصادفی دو گروه", "فاز ۵"],
  ["book", "جمع‌بندی", "از شبیه‌سازی تا تصمیم‌گیری", "گزارش نهایی"],
];
const colors = ["#078775", "#6263d6", "#d37d19", "#ca4c85", "#3976bc", "#805d4f", "#708594", "#263e4d"];
const color = (name) => colors[data.names.indexOf(name)] || colors[0];
const dot = (t) => '<i class="dot" style="--tone:' + t + '"></i>';
const nameTag = (s) => '<span class="name">' + dot(color(s)) + s + "</span>";
const fmt = (x, n = 2) =>
  x == null ? "—" : Number(x).toLocaleString("fa-IR", { minimumFractionDigits: n, maximumFractionDigits: n });
const int = (x) => fmt(x, 0);
const bdi = (s) => '<bdi dir="ltr">' + s + "</bdi>";
const interval = (l, h) => bdi(fmt(l, 3) + " … " + fmt(h, 3));
const signed = (x) => bdi((x > 0 ? "+" : "") + fmt(x, 3));
const options = (obj, val) =>
  Object.entries(obj)
    .map(([v, s]) => '<option value="' + v + '" ' + (v === val ? "selected" : "") + ">" + s + "</option>")
    .join("");
const list = (arr) => Object.fromEntries(arr.map((a) => [a, a]));
const select = (id, opts, val, label) =>
  '<select aria-label="' + label + '" id="' + id + '">' + options(opts, val) + "</select>";
const hint = (s) => '<p class="hint">' + s + "</p>";
const note = (s, warn = false) => '<div class="note' + (warn ? " warn" : "") + '">' + s + "</div>";
const panel = (title, body, controls = "") =>
  '<section class="box"><div class="row"><h2>' + title + "</h2>" + controls + "</div>" + body + "</section>";
const table = (cols, rows, active = -1) =>
  '<div class="scroll"><table><thead><tr>' +
  cols.map((t) => "<th>" + t + "</th>").join("") +
  "</tr></thead><tbody>" +
  rows
    .map(
      (row, i) =>
        '<tr class="' +
        (active === i ? "active" : "") +
        '">' +
        row.map((v) => "<td>" + v + "</td>").join("") +
        "</tr>",
    )
    .join("") +
  "</tbody></table></div>";
const bar = (v, max, tone = colors[0]) =>
  '<div class="barline"><div class="track"><i style="--tone:' +
  tone +
  ";width:" +
  Math.max(0, (100 * v) / (max || 1)) +
  '%"></i></div>' +
  fmt(v, 3) +
  "</div>";
const spark = (series, tone) => {
  if (!series || series.length < 2) return "";
  const lo = Math.min(...series),
    hi = Math.max(...series);
  const path = series
    .map((v, i) => [(i * 92) / (series.length - 1), 30 - (25 * (v - lo)) / (hi - lo || 1)].join(","))
    .join(" ");
  return (
    '<svg class="spark" viewBox="-2 0 96 36" aria-hidden="true"><polygon points="0,36 ' +
    path +
    ' 92,36" fill="' +
    tone +
    '" opacity=".08"/><polyline points="' +
    path +
    '" stroke="' +
    tone +
    '" stroke-width="2.1" fill="none" stroke-linejoin="round" stroke-linecap="round"/></svg>'
  );
};
const cards = (items) =>
  '<div class="cards">' +
  items
    .map(
      ([label, value, info, key, series], i) =>
        '<article style="--tone:' +
        colors[i] +
        '"><div class="txt"><span class="badge">' +
        icon(key) +
        "</span>" +
        label +
        "</div><strong>" +
        value +
        "</strong><small>" +
        info +
        "</small>" +
        spark(series, colors[i]) +
        "</article>",
    )
    .join("") +
  "</div>";
const legend = (lines) =>
  '<div class="legend">' + lines.map((l) => "<span>" + dot(l.tone) + l.label + "</span>").join("") + "</div>";
const plotBox =
  '<div class="plot" id="plot" tabindex="0" role="group" aria-label="نمودار روزانه، برای مرور از کلیدهای جهت استفاده کنید"></div>';
let plotObserver;
function plot(lines, stop) {
  const node = $("plot"),
    days = lines[0].values.length;
  let pos = days - 1;
  function paint() {
    const w = node.clientWidth,
      h = w < 400 ? 198 : 230,
      L = 46,
      R = w - 13,
      B = h - 25,
      T = 14;
    const max = Math.max(1, ...lines.flatMap((l) => l.values));
    const unit = Math.pow(10, Math.floor(Math.log10(max / 4)));
    const top = Math.ceil(max / 4 / unit) * 4 * unit;
    const x = (i) => (days === 1 ? (L + R) / 2 : L + ((R - L) * i) / (days - 1));
    const y = (v) => B - ((B - T) * v) / top;
    let svg = "";
    if (stop && stop < days)
      svg +=
        '<rect x="' +
        x(stop - 1) +
        '" y="' +
        T +
        '" width="' +
        (R - x(stop - 1)) +
        '" height="' +
        (B - T) +
        '" fill="#eef5f1"/>';
    for (let i = 0; i < 5; i++) {
      const val = (top * i) / 4;
      svg +=
        '<path stroke="#dce4e8" stroke-dasharray="4 4" d="M' +
        L +
        " " +
        y(val) +
        " H" +
        R +
        '"/><text x="' +
        (L - 8) +
        '" y="' +
        (y(val) + 4) +
        '" text-anchor="end">' +
        fmt(val, Number.isInteger(val) ? 0 : 1) +
        "</text>";
    }
    const ticks = Math.min(days, Math.max(2, Math.floor((R - L) / 36)));
    for (let j = 0; j < ticks; j++) {
      const i = Math.round(((days - 1) * j) / Math.max(1, ticks - 1));
      svg += '<text x="' + x(i) + '" y="' + (h - 3) + '" text-anchor="middle">' + int(i + 1) + "</text>";
    }
    for (const l of lines) {
      const points = l.values.map((v, i) => x(i) + "," + y(v)).join(" ");
      svg +=
        '<polyline stroke="' +
        l.tone +
        '" fill="none" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round" points="' +
        points +
        '"/>';
      l.values.forEach((v, i) => {
        if (days <= 16 || i === days - 1)
          svg +=
            '<circle cx="' +
            x(i) +
            '" cy="' +
            y(v) +
            '" r="' +
            (i === days - 1 ? 4 : 2.6) +
            '" fill="' +
            l.tone +
            '" stroke="white" stroke-width="1.3"/>';
      });
    }
    node.innerHTML =
      '<svg viewBox="0 0 ' +
      w +
      " " +
      h +
      '">' +
      svg +
      '<path id="cross" stroke="#71939c" stroke-dasharray="3 3"/></svg><div class="tip" hidden></div>';
    const tip = node.querySelector(".tip");
    function show(i) {
      pos = Math.max(0, Math.min(i, days - 1));
      $("cross").setAttribute("d", "M" + x(pos) + " " + T + " V" + B);
      tip.hidden = false;
      tip.innerHTML =
        "<b>روز " +
        int(pos + 1) +
        "</b>" +
        lines
          .map(
            (l) => "<div><span>" + dot(l.tone) + " " + l.label + "</span> " + fmt(l.values[pos]) + "</div>",
          )
          .join("");
      tip.style.left =
        Math.max(
          0,
          Math.min(w - tip.offsetWidth, x(pos) > w * 0.55 ? x(pos) - tip.offsetWidth - 9 : x(pos) + 9),
        ) + "px";
    }
    node.onpointermove = (e) =>
      show(Math.round(((e.clientX - node.getBoundingClientRect().left - L) / (R - L)) * (days - 1)));
    node.onpointerdown = node.onpointermove;
    node.onpointerleave = node.onblur = () => {
      tip.hidden = true;
      $("cross").removeAttribute("d");
    };
    node.onfocus = () => show(pos);
    node.onkeydown = (e) => {
      if (["ArrowRight", "ArrowLeft"].includes(e.key)) {
        e.preventDefault();
        show(pos + (e.key === "ArrowLeft" ? -1 : 1));
      }
    };
  }
  plotObserver?.disconnect();
  let width = node.clientWidth;
  paint();
  plotObserver = new ResizeObserver(() => {
    if (node.clientWidth !== width) {
      width = node.clientWidth;
      paint();
    }
  });
  plotObserver.observe(node);
}
const campaigns = ["A", "B", "C", "D", "E", "F"];
function ring(f) {
  let offset = 0;
  const marks = campaigns.map((ad, i) => {
    const share = f["share_" + ad];
    const mark =
      '<circle cx="92" cy="92" r="77" pathLength="100" fill="none" stroke="' +
      colors[i] +
      '" stroke-width="23" stroke-dasharray="' +
      share +
      " " +
      (100 - share) +
      '" stroke-dashoffset="' +
      -offset +
      '"/>';
    offset += share;
    return mark;
  });
  return (
    '<div class="ring"><svg viewBox="0 0 184 184" style="transform:rotate(-90deg)" aria-hidden="true">' +
    marks.join("") +
    "</svg><div><strong>" +
    int(state.config.days * state.config.per_day) +
    '</strong><small>نمایش</small></div></div><div class="adgrid">' +
    campaigns
      .map(
        (a, i) =>
          "<div><b>" + dot(colors[i]) + " " + a + "</b><span>" + fmt(f["share_" + a], 1) + "٪</span></div>",
      )
      .join("") +
    "</div>"
  );
}

let state,
  picked,
  metric = "ipm",
  scenario = 0,
  exportRows,
  current = "lab";
function applyRun(config, all) {
  state = { config, results: all.filter((r) => config.policies.includes(r.policy)) };
  if (!state.results.some((r) => r.policy === picked)) picked = state.results[0].policy;
}
applyRun(data.defaults, data.scenarios[0].results);
function onPick(id, cb) {
  const node = $(id);
  if (!node) return;
  node.onchange = () => {
    cb(node.value);
    $(id)?.focus({ preventScroll: true });
  };
}
function lab() {
  const { config: c, results } = state,
    row = results.find((r) => r.policy === picked),
    f = row.final;
  const days = c.days,
    total = days * c.per_day;
  const lines = results.map((r) => ({
    label: r.policy,
    tone: color(r.policy),
    values: r.curve.map((v) => v[metric]),
  }));
  const tile = (txt, v, sub, g, k) => [txt, v, sub, g, row.curve.map((r) => r[k])];
  const meta =
    '<div class="meta"><span>' +
    icon("calendar") +
    int(days) +
    " روز</span><span>" +
    icon("layers") +
    int(c.per_day) +
    " نمایش در روز</span><span>" +
    icon("clock") +
    "بازخورد " +
    modes[c.mode] +
    "</span><span>" +
    icon("hash") +
    "بذر " +
    int(c.seed) +
    "</span><label>جزئیات الگوریتم ‌ " +
    select("focus", list(results.map((r) => r.policy)), picked, "جزئیات الگوریتم") +
    "</label></div>";
  const totals = cards([
    tile("نصب نهایی", int(f.installs), "از " + int(total) + " نمایش", "download", "installs"),
    tile("نصب در هزار", fmt(f.ipm), "IPM", "goal", "ipm"),
    tile("نرخ کلیک", fmt(f.ctr_pct) + "٪", "CTR", "click", "ctr_pct"),
    tile("پشیمانی", fmt(f.regret, 1), "Regret · کمتر بهتر", "loss", "regret"),
  ]);
  const graph = panel(
    "روند یادگیری",
    hint("مقدار تجمعی به تفکیک روز نمایش، پس از تکمیل بازخورد") + plotBox + legend(lines),
    select("metric", metrics, metric, "معیار نمودار"),
  );
  const sorted = [...results].sort((a, b) => b.final.ipm - a.final.ipm);
  const tab = table(
    ["الگوریتم", "نصب نهایی", "نصب در هزار", "نرخ کلیک", "پشیمانی ↓", "انتخاب بهینه", "نصب دیررس"],
    sorted.map(({ policy, final: t }) => [
      '<button data-pick="' + policy + '">' + nameTag(policy) + "</button>",
      int(t.installs),
      fmt(t.ipm, 3),
      fmt(t.ctr_pct) + "٪",
      fmt(t.regret),
      fmt(t.best_pct, 1) + "٪",
      int(t.installs - t.known_at_stop),
    ]),
    sorted.findIndex((r) => r.policy === picked),
  );
  const control =
    '<div class="scrub"><input id="asof" type="range" dir="ltr" aria-label="روز مشاهده" min="1" max="' +
    row.history.length +
    '" value="' +
    days +
    '"></div>';
  const info = note(
    "این نتایج مربوط به یک اجرا روی درخواست‌های یکسان هستند. پشیمانی، مجموع نصب مورد انتظار از دست‌رفته نسبت به انتخاب بهینه است. Oracle از احتمال‌های پنهان شبیه‌ساز خبر دارد و فقط مرجع مقایسه است.",
  );
  $("view").innerHTML =
    meta +
    (c.correction !== "wait" ? hint("مدل تأخیر برای سیاست‌های زمینه‌ای ‌·‌ " + methods[c.correction]) : "") +
    totals +
    '<div class="layout">' +
    graph +
    panel("سهم نمایش تبلیغ‌ها", hint("توزیع انتخاب‌های " + bdi(picked)) + ring(f)) +
    "</div>" +
    panel(
      "مقایسهٔ عملکرد",
      tab + info,
      '<span class="hint">برای دیدن جزئیات، نام الگوریتم را انتخاب کنید.</span>',
    ) +
    panel(
      "نتیجه‌های ثبت‌شده تا هر روز",
      '<p id="asofText" aria-live="polite"></p>' +
        hint("نصب دیررس یعنی نصبی که پس از پایان دورهٔ نمایش به ما رسیده است."),
      control,
    );
  function asof() {
    const h = row.history[+$("asof").value - 1];
    $("asofText").textContent =
      "روز " +
      int(h.day) +
      " برای " +
      picked +
      " از " +
      int(Math.min(days, h.day) * c.per_day) +
      " نمایش، " +
      int(h.known) +
      " نصب ثبت شده و " +
      int(h.pending) +
      " کلیک هنوز در انتظار نتیجه است.";
  }
  $("asof").oninput = asof;
  asof();
  plot(lines);
  onPick("focus", (x) => {
    picked = x;
    lab();
  });
  onPick("metric", (x) => {
    metric = x;
    lab();
  });
  document.querySelectorAll("[data-pick]").forEach(
    (b) =>
      (b.onclick = () => {
        picked = b.dataset.pick;
        lab();
        window.scrollTo(0, 0);
      }),
  );
  const { policies, ...params } = c;
  exportRows = results.map((r) => ({ policy: r.policy, ...params, ...r.final }));
}
let feedback = "delayed",
  learner = "ContextualTS",
  target = "LinUCB",
  logger = "Uniform",
  test = "AB";
function policies() {
  const c = ref.configs[2];
  const rows = ref.policies.filter((r) => r.mode === feedback).sort((a, b) => b.ipm - a.ipm);
  exportRows = rows;
  $("view").innerHTML = panel(
    "رتبه‌بندی بر اساس نصب در هزار نمایش",
    hint(
      "میانگین " +
        int(c.seeds) +
        " اجرا با " +
        int(c.days * c.per_day) +
        " نمایش در هر اجرا. بازهٔ ۹۵٪ با بازنمونه‌گیری اجراها محاسبه شده است.",
    ) +
      table(
        ["سیاست", "نصب در هزار ↑", "بازهٔ ۹۵٪", "نرخ کلیک", "پشیمانی ↓", "انتخاب بهینه"],
        rows.map((r) => [
          nameTag(r.policy),
          bar(r.ipm, rows[0].ipm, color(r.policy)),
          interval(r.ipm_lo, r.ipm_hi),
          fmt(r.ctr_pct) + "٪",
          fmt(r.regret),
          fmt(r.best_pct) + "٪",
        ]),
      ) +
      note(
        "Oracle مرجع آگاه از احتمال‌های پنهان است. EG همان اپسیلون‌حریص است و عدد کنارش احتمال اکتشاف را نشان می‌دهد.",
      ),
    select("feedback", modes, feedback, "زمان بازخورد"),
  );
  onPick("feedback", (v) => {
    feedback = v;
    policies();
  });
}
function delays() {
  const rows = ref.delay
    .filter((r) => r.policy === learner && r.metric === "ipm")
    .sort((a, b) => b.mean - a.mean);
  exportRows = rows.map((r) => ({
    ...r,
    log_loss: ref.delay.find((t) => t.metric === "log_loss" && t.method === r.method)?.mean ?? null,
  }));
  const pair = ref.pairs.find(
    (r) => r.policy === learner && r.method === "joint" && r.reference === "wait" && r.metric === "ipm",
  );
  $("view").innerHTML = panel(
    "اصلاح نصب‌های در انتظار",
    hint(
      "عملکرد در " +
        int(ref.configs[3].seeds) +
        " اجرا با بازخورد دیررس. حالت پایان روز یک مرجع بدون تأخیر چندروزه است.",
    ) +
      table(
        ["روش", "نصب در هزار ↑", "بازهٔ ۹۵٪", "خطای لگاریتمی ↓"],
        exportRows.map((r) => [
          bdi(methods[r.method]),
          bar(r.mean, rows[0].mean),
          interval(r.lo, r.hi),
          fmt(r.log_loss, 5),
        ]),
      ) +
      note(
        "تفاوت مدل مشترک با انتظار برای نتیجهٔ نهایی برابر " +
          signed(pair.diff) +
          " نصب در هزار بود. بازهٔ ۹۵٪ اختلاف " +
          interval(pair.lo, pair.hi) +
          " است.",
      ) +
      hint(
        "خطای لگاریتمی، پیش‌بینی نصب پس از کلیک را روی دادهٔ آزمون جداگانه می‌سنجد. ستون نصب در هزار، حاصل انتخاب تبلیغ در شبیه‌ساز است.",
      ),
    select("learner", list(["ContextualTS", "LinUCB"]), learner, "سیاست زمینه‌ای"),
  );
  onPick("learner", (v) => {
    learner = v;
    delays();
  });
}
function offline() {
  const rows = ref.ope.filter((r) => r.policy === target && r.logger === logger),
    first = rows[0];
  exportRows = rows;
  const filters =
    '<div class="inline">' +
    select("target", list(["LinUCB", "ContextualTS", "Random"]), target, "سیاست هدف") +
    select("logger", { Uniform: "نمایش برابر", Skewed: "متمایل به A" }, logger, "سیاست ثبت‌کننده") +
    "</div>";
  $("view").innerHTML =
    panel(
      "تخمین عملکرد سیاست ثابت",
      hint("هدف و نوع لاگ را تغییر دهید تا اثر وزن‌ها روی دقت تخمین مشخص شود.") +
        cards([
          ["مرجع", fmt(first.truth), "نصب در هزار", "goal"],
          ["اجرای مستقیم", fmt(first.realized), "نصب در هزار", "chart"],
          ["حجم مؤثر", int(first.ess), "میانگین ESS", "layers"],
          ["بیشترین وزن", fmt(first.max_weight), "نسبت احتمال انتخاب", "loss"],
        ]) +
        table(
          ["روش", "تخمین نصب در هزار", "میانگین خطا", "میانگین قدرمطلق خطا", "RMSE ↓"],
          rows.map((r) => [
            r.method,
            fmt(r.estimate, 3),
            signed(r.bias),
            fmt(r.mae, 3),
            bar(r.rmse, Math.max(...rows.map((t) => t.rmse))),
          ]),
        ) +
        note(
          "کاهش حجم مؤثر یعنی تعداد کمی مشاهده وزن زیادی گرفته‌اند. دقت روش مستقیم (DM) به مدل پیش‌بینی وابسته است.",
        ),
      filters,
    ) +
    panel(
      "دادهٔ واقعی · نرخ کلیک",
      hint("این دو نمونه فقط برای بررسی کلیک هستند. هر ردیف با همان مجموعه و همان سیاست هدف مقایسه می‌شود.") +
        table(
          ["منبع", "هدف", "روش", "نرخ کلیک", "حجم مؤثر"],
          ref.clicks.map((r) => [r.dataset, r.policy, r.method, fmt(r.ctr_pct, 3) + "٪", int(r.ess)]),
        ) +
        note(
          "در نمونهٔ تبلیغاتی Criteo بعد از اصلاح نمونه‌گیری، حجم مؤثر حدود ۱۴ است. در بخش آزمون پیشنهاد محصول ZOZO فقط ۲۵ کلیک ثبت شده است. این نتایج برای انتخاب سیاست تجاری کافی نیستند.",
          true,
        ),
    );
  onPick("target", (v) => {
    target = v;
    offline();
  });
  onPick("logger", (v) => {
    logger = v;
    offline();
  });
}
function ab() {
  const c = ref.configs[5],
    rows = ref.ab.filter((r) => r.test === test),
    final = rows.find((r) => r.metric === "ipm");
  exportRows = rows;
  const lines = ["A", "B"].map((arm, i) => ({
    label: arm + " · " + (i && test === "AB" ? c.variant : c.control),
    tone: colors[i],
    values: ref.daily.filter((r) => r.arm === arm && r.test === test).map((r) => r.ipm),
  }));
  const check = ref.audit[0],
    labels = { ipm: "نصب نهایی در هزار", stop_ipm: "نصب معلوم در روز توقف", ctr_pct: "نرخ کلیک (٪)" };
  $("view").innerHTML =
    panel(
      "نصب ثبت‌شده در هزار نمایش",
      hint(
        int(c.seeds) +
          " اجرا، روزانه " +
          int(c.per_day / 2) +
          " نمایش در هر گروه. قسمت سایه‌دار " +
          int(c.window) +
          " روز انتظار بعد از توقف نمایش است.",
      ) +
        plotBox +
        legend(lines),
      select("test", { AB: "آزمایش A/B", AA: "کنترل A/A" }, test, "نوع آزمایش"),
    ) +
    panel(
      "اختلاف گروه B با A",
      table(
        ["معیار", "A", "B", "اختلاف", "بازهٔ ۹۵٪"],
        rows.map((r) => [
          bdi(labels[r.metric]),
          fmt(r.a, 3),
          fmt(r.b, 3),
          signed(r.delta),
          interval(r.low, r.high),
        ]),
      ) +
        note(
          "مقدار p برای نصب نهایی " +
            fmt(final.p_value, 5) +
            " است. " +
            (test === "AA"
              ? "دو گروه یک الگوریتم دارند. در کنترل اولیه اختلاف معنادار ثبت شد."
              : "شواهد کافی برای اعلام برتری مدل مشترک نداریم. تغییر نرخ کلیک معیار انتخاب برنده نبود."),
        ) +
        note(
          "هشدار کنترل A/A ‌·‌ در " +
            int(check.trials) +
            " اجرای تکمیلی، مقدار p کلی " +
            fmt(check.p_value, 5) +
            " بود. در دو دسته از ده دستهٔ تازه اختلاف معنادار دیده شد.",
          true,
        ),
    );
  plot(lines, c.days);
  onPick("test", (v) => {
    test = v;
    ab();
  });
}

function report() {
  const records = [
    [
      "انتخاب تبلیغ",
      "در بازخورد تأخیری، تامپسون زمینه‌ای ۲۶٫۲۶ و انتخاب تصادفی ۸٫۶۵ نصب در هزار نمایش ثبت کردند. در این جهان مصنوعی، علاقه و دستگاه کاربر سرنخ‌های مفیدی‌اند.",
      "chart",
    ],
    [
      "تأخیر نصب",
      "در مقایسه روی ترافیک یکسان، مدل مشترک ۰٫۸۱ نصب در هزار بیشتر از انتظار برای نتیجهٔ قطعی ثبت کرد. برتری آن نسبت به وزن‌دهی روشن نبود.",
      "clock",
    ],
    [
      "اعتبار لاگ",
      "با تمرکز نمایش روی تبلیغ A، خطای IPS برای LinUCB از ۳٫۹۰ به ۱۳٫۵۶ رسید. احتمال انتخاب را همراه هر نمایش ذخیره کنید و پوشش تبلیغ‌ها را بسنجید.",
      "layers",
    ],
    [
      "تصمیم آنلاین",
      "در آزمایش جداگانه با نصف ترافیک برای هر گروه، نصب گروه B حدود ۱٫۰۳٪ بیشتر بود. بازهٔ اختلاف شامل صفر است و کنترل اولیه هم هشدار داد. شواهد برای عرضهٔ عمومی کافی نیست.",
      "split",
    ],
  ];
  $("view").innerHTML =
    panel(
      "جمع‌بندی آزمایش‌ها",
      hint(
        "این نتیجه‌ها از گزارش‌های چنداجرایی فازهای قبل آمده‌اند. تنظیمات شبیه‌ساز روی آن‌ها اثری ندارد.",
      ) +
        records
          .map(
            ([name, body, key]) =>
              '<div class="note"><h3>' +
              name +
              "</h3><p>" +
              body +
              '</p><a class="cue" href="#' +
              key +
              '">بررسی شواهد ←</a></div>',
          )
          .join(""),
    ) +
    panel(
      "پیشنهاد برای ادامه",
      "<p>برای یک پایلوت محدود، مدل مشترک و روش وزن‌دهی را کنار انتظار برای نتیجهٔ نهایی بررسی کنید. قبل از تصمیم، تخصیص تصادفی و ثبت رویداد را با کنترل A/A اعتبارسنجی کنید و تا تکمیل پنجرهٔ نصب منتظر بمانید.</p>" +
        hint(
          "در شبیه‌ساز هر کاربر یک درخواست دارد. نتایج کلیک روی نمونه‌های عمومی و نتایج نصب شبیه‌ساز جدا هستند. هیچ دادهٔ عملیاتی از تپسل در این پروژه استفاده نشده است.",
        ),
    );
}
const pages = { lab, chart: policies, clock: delays, layers: offline, split: ab, book: report };
function route() {
  plotObserver?.disconnect();
  const hash = location.hash.slice(1);
  current = Object.hasOwn(pages, hash) ? hash : "lab";
  const i = menus.findIndex((m) => m[0] === current);
  $("title").textContent = menus[i][2];
  $("kicker").textContent = menus[i][3];
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash === "#" + current) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  $("settings").hidden = i !== 0;
  $("export").hidden = i === 5;
  $("detail").hidden = i === 0 || i === 5;
  $("detail").href = (data.live ? "/" : "../") + "phase" + (i + 1) + "/compare-fa.html";
  pages[current]();
  window.scrollTo(0, 0);
}
$("nav").innerHTML = menus
  .map(
    ([k, t], i) =>
      (sections[i] ? "<label>" + sections[i] + "</label>" : "") +
      '<a href="#' +
      k +
      '">' +
      icon(k) +
      t +
      "</a>",
  )
  .join("");
$("edition").textContent = data.live ? "اجرای محلی فعال" : "دموی آفلاین";
$("settings").innerHTML = icon("settings") + (data.live ? "تنظیم و اجرا" : "انتخاب سناریو");
$("export").innerHTML = icon("download") + "خروجی CSV";
$("export").onclick = () => {
  const cols = Object.keys(exportRows[0]);
  const rows = [cols, ...exportRows.map((r) => cols.map((k) => r[k] ?? ""))];
  const file = rows
    .map((row) => row.map((v) => '"' + String(v).replaceAll('"', '""') + '"').join(","))
    .join("\r\n");
  const url = URL.createObjectURL(new Blob(["\ufeff" + file], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "adlab-" + current + ".csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
};
const form = $("form"),
  fields = form.elements,
  modal = $("dialog");
$("liveFields").hidden = !data.live;
$("scenarioBox").hidden = data.live;
$("modalTitle").textContent = data.live ? "تنظیمات شبیه‌سازی" : "انتخاب سناریوی دمو";
$("formHint").textContent = data.live
  ? "همهٔ سیاست‌ها روی ترافیک یکسان و با وضعیت اولیهٔ تازه اجرا می‌شوند."
  : "این نسخه پنج اجرای ذخیره‌شده دارد. برای تنظیم آزاد پارامترها در پوشهٔ پروژه python -m adlab.dashboard --open را اجرا کنید.";
$("scenario").innerHTML = options(
  [
    "تأخیر طبیعی · ۱۴ روز",
    "بازخورد فوری · ۱۴ روز",
    "پایان روز · ۱۴ روز",
    "مدل مشترک · ۱۴ روز",
    "ترافیک کم · ۷ روز",
  ].map((s) => s),
  0,
);
fields.mode.innerHTML = options(modes, "delayed");
fields.correction.innerHTML = options(
  Object.fromEntries(Object.entries(methods).filter(([k]) => k !== "same_day")),
  "wait",
);
$("checks").innerHTML = data.names
  .map(
    (n) => '<label><input type="checkbox" name="policy" value="' + n + '">' + dot(color(n)) + n + "</label>",
  )
  .join("");
for (const [k, [min, max]] of Object.entries(data.limits)) {
  fields[k].min = min;
  fields[k].max = max;
}
const chosen = () => [...form.querySelectorAll("[name=policy]:checked")].map((x) => x.value);
let busy = false;
function status() {
  const names = chosen(),
    cfg = data.scenarios[+$("scenario").value].config;
  const work = data.live
    ? +fields.days.value * +fields.per_day.value * names.length
    : cfg.days * cfg.per_day * names.length;
  const contextual = names.some((n) => ["LinUCB", "ContextualTS"].includes(n));
  fields.correction.disabled = fields.mode.value !== "delayed" || !contextual;
  if (fields.correction.disabled) fields.correction.value = "wait";
  for (const [key, p] of [
    ["epsilon", "EpsilonGreedy"],
    ["alpha", "LinUCB"],
    ["scale", "ContextualTS"],
  ])
    fields[key].disabled = !names.includes(p);
  let error = "";
  if (!names.length) error = "حداقل یک الگوریتم را انتخاب کنید.";
  else if (work > data.maxWork) error = "برای این اجرا تعداد الگوریتم‌ها، روزها یا نمایش‌ها را کاهش دهید.";
  else if (!data.live && cfg.correction !== "wait" && !contextual)
    error = "در این سناریو حداقل یک سیاست زمینه‌ای را انتخاب کنید.";
  $("error").textContent = error;
  $("work").textContent =
    int(work) + " نمایش در مجموع" + (data.live ? " ‌·‌ حداکثر " + int(data.maxWork) : "");
  $("run").disabled = !!error || busy;
}
function fill(c, index) {
  $("scenario").value = index;
  form.querySelectorAll("[name=policy]").forEach((el) => (el.checked = c.policies.includes(el.value)));
  for (const k of Object.keys(c)) if (k !== "policies") fields[k].value = c[k];
  $("run").innerHTML = icon("play") + (data.live ? "اجرای شبیه‌سازی" : "نمایش نتایج");
  status();
}
$("settings").onclick = () => {
  fill(state.config, scenario);
  modal.showModal();
};
$("reset").onclick = () => fill(data.defaults, 0);
$("close").onclick = () => modal.close();
form.oninput = status;
modal.oncancel = (e) => {
  if (busy) e.preventDefault();
};
form.addEventListener(
  "invalid",
  (e) => {
    const d = e.target.closest("details");
    if (d) d.open = true;
  },
  true,
);
form.onsubmit = async (e) => {
  e.preventDefault();
  status();
  if ($("run").disabled) return;
  const policies = chosen();
  if (!data.live) {
    scenario = +$("scenario").value;
    const snapshot = data.scenarios[scenario];
    applyRun({ ...snapshot.config, policies }, snapshot.results);
  } else {
    const c = { policies, mode: fields.mode.value, correction: fields.correction.value };
    for (const key of Object.keys(data.limits))
      c[key] = fields[key].disabled ? data.defaults[key] : Number(fields[key].value);
    busy = true;
    $("run").textContent = "در حال محاسبه…";
    const controls = [...form.querySelectorAll("input,button,select")].filter((x) => !x.disabled);
    controls.forEach((x) => (x.disabled = true));
    try {
      const res = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(c),
      });
      if (!res.ok) throw Error(res.status);
      const answer = await res.json();
      applyRun(answer.config, answer.results);
    } catch (err) {
      $("error").textContent =
        err.message === "429"
          ? "اجرای دیگری فعال است. کمی بعد دوباره تلاش کنید."
          : "اجرای شبیه‌سازی انجام نشد. تنظیمات و اتصال به سرور محلی را بررسی کنید.";
      return;
    } finally {
      busy = false;
      controls.forEach((x) => (x.disabled = false));
      $("run").innerHTML = icon("play") + "اجرای شبیه‌سازی";
    }
  }
  modal.close();
  route();
};
window.onhashchange = route;
route();
