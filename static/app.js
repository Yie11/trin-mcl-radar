/* A股宽度雷达 · 前端渲染 */
(function () {
  "use strict";

  var DATA = window.RADAR_DATA || null;
  var RANGE = 40;
  var TV = window.TRIN_VOL || null;
  var charts = {};

  var C = {
    red: "#ff4d5e",
    redSoft: "rgba(255,77,94,.75)",
    green: "#22c55e",
    greenSoft: "rgba(34,197,94,.75)",
    blue: "#4d8dff",
    yellow: "#ffd25e",
    gray: "#5b6675",
    axis: "#3a4553",
    split: "rgba(255,255,255,.05)",
    txt: "#8b97a7"
  };

  var $ = function (id) { return document.getElementById(id); };

  function num(v, d) {
    if (v === null || v === undefined || isNaN(v)) return "--";
    return Number(v).toFixed(d === undefined ? 2 : d);
  }
  function signed(v, d) {
    if (v === null || v === undefined || isNaN(v)) return "";
    var s = Number(v).toFixed(d === undefined ? 2 : d);
    return (Number(v) > 0 ? "+" : "") + s;
  }
  function yi(v) {
    if (v === null || v === undefined || isNaN(v)) return "--";
    if (v >= 10000) return (v / 10000).toFixed(2) + " 万亿";
    return Number(v).toFixed(0) + " 亿";
  }
  function toast(msg, ms) {
    var t = $("toast");
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { t.classList.remove("show"); }, ms || 2000);
  }
  function trinZone(v) {
    if (v === null || v === undefined) return ["--", "gray"];
    if (v < 0.8) return ["偏多", "green"];
    if (v <= 1.2) return ["中性", "gray"];
    return ["偏空", "red"];
  }
  function mclZone(v) {
    if (v === null || v === undefined) return ["--", "gray"];
    if (v > 0) return ["多头", "green"];
    return ["空头", "red"];
  }

  /* ---------------- 顶部 ---------------- */
  function renderTop(days) {
    var last = days[days.length - 1];
    var prev = days.length > 1 ? days[days.length - 2] : null;

    $("subline").textContent = last.date + " 收盘 · 更新 " + (DATA.meta.generatedAt || "").slice(5, 16);

    // TRIN
    $("trin-value").textContent = num(last.trin, 2);
    var z = trinZone(last.trin);
    var tag = $("trin-tag");
    tag.textContent = z[0] + " · 家数比 " + num(last.numRatio, 2) + " / 金额比 " + num(last.amtRatio, 2);
    tag.className = "hc-tag " + z[1];
    if (prev) {
      var d = last.trin - prev.trin;
      $("trin-delta").textContent = signed(d, 2);
      $("trin-delta").style.color = d >= 0 ? C.red : C.green;
    }
    // 标尺：0.6 -> 0%，1.4 -> 100%
    var p = (Math.min(Math.max(last.trin, 0.6), 1.4) - 0.6) / 0.8 * 100;
    $("trin-needle").style.left = p.toFixed(1) + "%";

    // MCL
    $("mcl-value").textContent = num(last.mcl, 2);
    $("mcl-value").style.color = last.mcl >= 0 ? "#ff6b7a" : "#35d07f";
    var mz = mclZone(last.mcl);
    var mtag = $("mcl-tag");
    mtag.textContent = mz[0] + (last.mma !== null ? " · 慢线 " + num(last.mma, 1) : "");
    mtag.className = "hc-tag " + mz[1];
    if (prev) {
      var dm = last.mcl - prev.mcl;
      $("mcl-delta").textContent = signed(dm, 2);
      $("mcl-delta").style.color = dm >= 0 ? C.red : C.green;
    }
    $("ema19").textContent = num(last.ema19, 1);
    $("ema39").textContent = num(last.ema39, 1);
    $("mma").textContent = num(last.mma, 1);

    // 四宫格
    $("red-rate").textContent = num(last.redRate, 1) + "%";
    $("red-rate").style.color = last.redRate >= 50 ? C.red : C.green;
    $("updown").textContent = last.up + " / " + last.down;
    $("adv-line").textContent = "ADV " + last.adv;
    $("limit").textContent = last.limitUp + " / " + last.limitDown;
    $("limit-line").textContent = "差值 " + (last.limitUp - last.limitDown);
    $("amount").textContent = yi((last.upAmt || 0) + (last.downAmt || 0));

    // 天平
    $("amt-share").textContent = num(last.amtShare, 1) + "%";
    $("amt-share-bar").style.width = Math.max(1, Math.min(99, last.amtShare)) + "%";
    $("num-ratio").textContent = num(last.numRatio, 2);
    $("num-side").textContent = last.numRatio >= 1 ? "多方" : "空方";
    $("num-bar").style.width = Math.max(1, Math.min(99, last.redRate)) + "%";
    $("num-up").textContent = "↑ " + last.up + " 家";
    $("num-down").textContent = "↓ " + last.down + " 家";
    $("amt-ratio").textContent = num(last.amtRatio, 2);
    $("amt-side").textContent = last.amtRatio >= 1 ? "多方" : "空方";
    $("amt-bar").style.width = Math.max(1, Math.min(99, last.amtShare)) + "%";
    $("amt-up").textContent = "涨股 " + yi(last.upAmt);
    $("amt-down").textContent = "跌股 " + yi(last.downAmt);

    $("meta-line").textContent = "数据生成于 " + (DATA.meta.generatedAt || "-") +
      " · 样本 " + (DATA.meta.universe || "") + " · 共 " + days.length + " 个交易日";
  }

  /* ---------------- 图表 ---------------- */
  function baseGrid() {
    return { left: 38, right: 42, top: 22, bottom: 24 };
  }
  function axisCat(dates) {
    return {
      type: "category",
      data: dates,
      axisLine: { lineStyle: { color: C.axis } },
      axisTick: { show: false },
      axisLabel: {
        color: C.txt, fontSize: 9,
        formatter: function (v) { return v.slice(5); },
        interval: function (i, v) { return dates.length <= 22 || i % Math.ceil(dates.length / 8) === 0; }
      }
    };
  }
  function mkChart(id) {
    var el = $(id);
    if (!el) return null;
    var c = echarts.init(el, null, { renderer: "canvas" });
    charts[id] = c;
    return c;
  }

  function drawMain(days) {
    var c = charts["chart-main"] || mkChart("chart-main");
    if (!c) return;
    var dates = days.map(function (d) { return d.date; });
    var rates = days.map(function (d) { return d.redRate; });
    var trins = days.map(function (d) { return d.trin; });
    var trinMax = 1.4;
    trins.forEach(function (v) { if (v > trinMax) trinMax = v; });
    trinMax = Math.min(9, Math.ceil(trinMax * 1.15 * 2) / 2);

    c.setOption({
      grid: baseGrid(),
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(18,24,32,.96)",
        borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 },
        formatter: function (ps) {
          var i = ps[0].dataIndex, d = days[i];
          return d.date + "<br/>红盘率 <b>" + num(d.redRate, 1) + "%</b>（涨 " + d.up + " / 跌 " + d.down + "）<br/>" +
                 "TRIN <b>" + num(d.trin, 2) + "</b><br/>MCL <b>" + num(d.mcl, 1) + "</b>";
        }
      },
      axisPointer: { lineStyle: { color: "rgba(255,255,255,.18)" } },
      xAxis: axisCat(dates),
      yAxis: [
        {
          type: "value", min: 0, max: 100,
          splitLine: { lineStyle: { color: C.split } },
          axisLabel: { color: C.txt, fontSize: 9, formatter: "{value}" }
        },
        {
          type: "value", min: 0, max: trinMax,
          splitLine: { show: false },
          axisLabel: { color: C.txt, fontSize: 9 }
        }
      ],
      series: [
        {
          name: "红盘率", type: "bar", yAxisIndex: 0, barMaxWidth: 14,
          data: rates.map(function (v) {
            return {
              value: v,
              itemStyle: { color: v >= 50 ? C.redSoft : C.greenSoft, borderRadius: [3, 3, 0, 0] }
            };
          })
        },
        {
          name: "TRIN", type: "line", yAxisIndex: 1, smooth: true, symbol: "circle", symbolSize: 4,
          lineStyle: { color: C.blue, width: 2 },
          itemStyle: { color: C.blue },
          data: trins,
          markLine: {
            silent: true, symbol: "none",
            lineStyle: { color: "rgba(255,210,94,.5)", type: "dashed", width: 1 },
            label: { formatter: "TRIN 1.0", color: "#c9a845", fontSize: 9, position: "insideStartTop", backgroundColor: "rgba(8,11,16,.72)", padding: [2, 4], borderRadius: 3 },
            data: [{ yAxis: 1 }]
          }
        }
      ]
    }, true);
  }

  function drawTrin(days) {
    var c = charts["chart-trin"] || mkChart("chart-trin");
    if (!c) return;
    var dates = days.map(function (d) { return d.date; });
    var maxV = 1.4;
    days.forEach(function (d) { if (d.trin > maxV) maxV = d.trin; });
    maxV = Math.min(9, Math.ceil(maxV * 1.15 * 2) / 2);
    c.setOption({
      grid: baseGrid(),
      tooltip: {
        trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 },
        formatter: function (ps) {
          var d = days[ps[0].dataIndex];
          var tvv = trinVolAt(d.date);
          return d.date + "<br/>TRIN <b>" + num(d.trin, 2) + "</b> " + trinZone(d.trin)[0] +
                 (tvv == null ? "" : "<br/>量 TRIN " + num(tvv, 2)) +
                 "<br/>家数比 " + num(d.numRatio, 2) + " · 金额比 " + num(d.amtRatio, 2);
        }
      },
      xAxis: axisCat(dates),
      yAxis: {
        type: "value", min: 0, max: maxV, splitLine: { lineStyle: { color: C.split } },
        axisLabel: { color: C.txt, fontSize: 9 }
      },
      series: [{
        type: "bar", barMaxWidth: 16,
        data: days.map(function (d) {
          var col = d.trin < 0.8 ? C.green : (d.trin <= 1.2 ? C.gray : C.red);
          return { value: d.trin, itemStyle: { color: col, borderRadius: [3, 3, 0, 0] } };
        }),
        markLine: {
          silent: true, symbol: "none",
          lineStyle: { color: "rgba(255,255,255,.35)", type: "dashed", width: 1 },
          label: { formatter: "1.0", color: "#9aa6b5", fontSize: 9, position: "insideStartTop", backgroundColor: "rgba(8,11,16,.72)", padding: [2, 4], borderRadius: 3 },
          data: [{ yAxis: 1 }]
        }
      }].concat(TV && TV.dates && TV.dates.length ? [{
        name: "量TRIN", type: "line", symbol: "none", smooth: false, connectNulls: true,
        z: 5, lineStyle: { color: "#f0b063", width: 1.4, type: "dashed" },
        itemStyle: { color: "#f0b063" },
        data: days.map(function (d) { return trinVolAt(d.date); })
      }] : [])
    }, true);
  }

  /* 量 TRIN（成交量口径，数据来自 data/trin_vol.js） */
  function trinVolAt(date) {
    if (!TV || !TV.dates) return null;
    if (!TV._m) {
      TV._m = {};
      for (var i = 0; i < TV.dates.length; i++) TV._m[TV.dates[i]] = TV.trinv[i];
    }
    var v = TV._m[date];
    return (v == null || isNaN(v)) ? null : v;
  }

  function renderTrinVol() {
    if (!TV || !TV.dates || !TV.dates.length) return;
    var last = DATA.days[DATA.days.length - 1].date;
    var v = trinVolAt(last);
    if (v == null) {
      for (var i = TV.dates.length - 1; i >= 0; i--) {
        if (TV.dates[i] <= last && TV.trinv[i] != null) { v = TV.trinv[i]; last = TV.dates[i]; break; }
      }
    }
    if (v == null) return;
    $("trinv-line").hidden = false;
    $("trinv-value").textContent = num(v, 2);
    var prev = null;
    var idx = TV.dates.indexOf(last);
    if (idx > 0) prev = TV.trinv[idx - 1];
    var dl = $("trinv-delta");
    if (prev == null) { dl.textContent = ""; dl.className = "delta"; }
    else {
      var diff = v - prev;
      dl.textContent = (diff >= 0 ? "+" : "") + diff.toFixed(2);
      dl.className = "delta " + (diff >= 0 ? "up" : "down");
    }
  }

  function drawMcl(days) {
    var c = charts["chart-mcl"] || mkChart("chart-mcl");
    if (!c) return;
    var dates = days.map(function (d) { return d.date; });
    var vals = days.map(function (d) { return d.mcl; });
    var absMax = 100;
    vals.forEach(function (v) { absMax = Math.max(absMax, Math.abs(v)); });
    absMax = Math.ceil(absMax / 200) * 200;

    c.setOption({
      grid: baseGrid(),
      tooltip: {
        trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 },
        formatter: function (ps) {
          var d = days[ps[0].dataIndex];
          return d.date + "<br/>MCL <b>" + num(d.mcl, 2) + "</b><br/>MMA " + num(d.mma, 1) +
                 "<br/>EMA19 " + num(d.ema19, 1) + " / EMA39 " + num(d.ema39, 1);
        }
      },
      xAxis: axisCat(dates),
      yAxis: {
        type: "value", min: -absMax, max: absMax,
        splitLine: { lineStyle: { color: C.split } },
        axisLabel: { color: C.txt, fontSize: 9 }
      },
      series: [
        {
          type: "bar", barMaxWidth: 14,
          data: days.map(function (d) {
            return {
              value: d.mcl,
              itemStyle: { color: d.mcl >= 0 ? C.redSoft : C.greenSoft, borderRadius: d.mcl >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3] }
            };
          })
        },
        {
          type: "line", smooth: true, symbol: "none",
          lineStyle: { color: C.yellow, width: 1.4, opacity: .9 },
          data: days.map(function (d) { return d.mma; })
        }
      ]
    }, true);
  }

  /* ---------------- 板块资金流（两段式：先索引后全量） ---------------- */
  var SEC = window.SECTOR_DATA || null;
  var SECI = window.SECTOR_INDEX || null; // 轻量索引：只有最后一天的数值
  var SEC_CODE = null;
  var SEC_KIND = "ind"; // all / ind（行业）/ con（概念）

  // 把索引项包装成「只有一天」的伪板块，列表/排序代码不用改就能复用
  function indexItems() {
    if (!SECI || !SECI.list) return [];
    if (SECI._p) return SECI._p;
    SECI._p = SECI.list.map(function (o) {
      return {
        c: o.c, n: o.n, k: o.k,
        cl: [o.cl], cl2: o.cl2, f: [o.f], r: [o.r], d: [o.d], f5: o.f5, _idx: 1
      };
    });
    return SECI._p;
  }
  function secSource() {
    if (SEC && SEC.list && SEC.list.length) {
      return { list: SEC.list, dates: SEC.dates, mkt: SEC.mkt, full: true };
    }
    if (SECI && SECI.list) {
      return { list: indexItems(), dates: SECI.dates, mkt: SECI.mkt, full: false };
    }
    return { list: [], dates: [], mkt: { c: [], f: [], r: [] }, full: false };
  }

  // 数据文件的缓存版本号：用最新交易日，数据一更新 URL 就变，避免手机拿到旧的 js
  function dataVer() {
    if (DATA && DATA.days && DATA.days.length) {
      return String(DATA.days[DATA.days.length - 1].date).replace(/-/g, "");
    }
    return "1";
  }
  var secLoading = false;

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function flowText(v, d) {
    if (v === null || v === undefined || isNaN(v)) return "--";
    return (Number(v) > 0 ? "+" : "") + Number(v).toFixed(d === undefined ? 1 : d) + " 亿";
  }
  function secState(off) {
    return {
      off: off,
      dates: SEC.dates.slice(off),
      mktC: SEC.mkt.c.slice(off),
      mktR: SEC.mkt.r.slice(off)
    };
  }
  function secFind(code) {
    var list = SEC.list;
    for (var i = 0; i < list.length; i++) if (list[i].c === code) return list[i];
    return list[0];
  }
  function secKindOf(s) { return s.k || "ind"; }
  // 文件里不再存 R 数组（省 1/3 体积），这里用 板块净占比 − 大盘净占比 现算
  function hydrateSEC() {
    if (!SEC || !SEC.list || !SEC.mkt || !SEC.mkt.r) return;
    var mr = SEC.mkt.r;
    SEC.list.forEach(function (s) {
      if (s.d) return;
      s.d = (s.r || []).map(function (v, i) {
        var m = mr[i];
        return (v === null || v === undefined || m === null || m === undefined)
          ? null : Math.round((v - m) * 100) / 100;
      });
    });
  }
  function secPool() {
    return secSource().list.filter(function (s) {
      return SEC_KIND === "all" || secKindOf(s) === SEC_KIND;
    });
  }
  function secKindTag(s) { return secKindOf(s) === "con" ? "概念" : "行业"; }

  function secBrief(s, off) {
    off = off || 0;
    var last = s.d.length - 1;
    var rv = s.d[last], fv = s.f[last], pv = s.r[last];
    var zn = secZ(s), zLast = zn[last];
    // 注意：这里算的是 R（板块净占比 − 大盘净占比）的过零，不是 z 的；
    // z 的 0 只是「R 回到 60 日均值」，两件事不能混为一谈。
    var iR = -1, i;
    for (i = last; i > off; i--) {
      var a = s.d[i - 1], b = s.d[i];
      if (a === null || b === null) continue;
      if (a < 0 && b >= 0) { iR = i; break; }
    }
    var txt = "<b>" + esc(s.n) + "</b> · 最新 " + SEC.dates[last] + "：板块主力 " + flowText(fv) +
      "（净占比 " + num(pv, 2) + "%），大盘 " + num(SEC.mkt.r[last], 2) + "%，R " + signed(rv, 2) + "（60 日 z " + signed(zLast, 2) + "）" +
      " —— 板块资金" + (rv >= 0 ? "强于" : "弱于") + "大盘。";
    if (iR > off) {
      txt += " 近 " + (last - off + 1) + " 日 R 最近一次上穿 0 轴：" + SEC.dates[iR] + "。";
    } else {
      txt += " 近 " + (last - off + 1) + " 日 R 没有上穿 0 轴。";
    }
    // 价格口径：资金转强 ≠ 价格已经跑赢，两个口径分开说清楚
    var cl0 = null, k0;
    for (k0 = off; k0 < s.cl.length; k0++) if (s.cl[k0] !== null) { cl0 = s.cl[k0]; break; }
    var m0 = SEC.mkt.c[off];
    var clL = s.cl[last], mL = SEC.mkt.c[last];
    if (cl0 && clL && m0 && mL) {
      var excess = ((clL / cl0 - 1) - (mL / m0 - 1)) * 100;
      txt += " 同区间累计超额 <b>" + signed(excess, 1) + "%</b>（价格口径）。";
    }
    var f5 = 0, n5 = 0;
    for (var j = Math.max(0, last - 4); j <= last; j++) {
      var v5 = s.f[j];
      if (v5 === null || v5 === undefined) continue;
      f5 += v5; n5++;
    }
    if (n5 >= 3) txt += " 近 5 日累计净流入 " + flowText(f5, 1) + "。";
    return txt;
  }

  function drawSecCmp(s, st) {
    var c = charts["chart-sec-cmp"] || mkChart("chart-sec-cmp");
    if (!c) return;
    var cl = s.cl.slice(st.off);
    var baseS = null, i;
    for (i = 0; i < cl.length; i++) if (cl[i] !== null) { baseS = cl[i]; break; }
    var baseM = st.mktC[0];
    if (!baseS || !baseM) return;
    var sc = cl.map(function (v) { return v === null ? null : +(100 * v / baseS).toFixed(2); });
    var mc = st.mktC.map(function (v) { return v === null ? null : +(100 * v / baseM).toFixed(2); });
    // 累计超额（价格口径）= 板块区间涨幅 − 上证区间涨幅，>0 说明这段时间板块跑赢大盘
    var ex = sc.map(function (v, k) {
      if (v === null || mc[k] === null) return null;
      return +(v - mc[k]).toFixed(2);
    });
    function pctAt(arr, k) {
      if (k <= 0 || arr[k] === null || arr[k - 1] === null) return null;
      return (arr[k] / arr[k - 1] - 1) * 100;
    }

    c.setOption({
      grid: baseGrid(),
      tooltip: {
        trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 },
        formatter: function (ps) {
          var k = ps[0].dataIndex;
          var ds = pctAt(cl, k), dm = pctAt(st.mktC, k);
          return st.dates[k] + "<br/>" + esc(s.n) + " <b>" + num(sc[k], 1) + "</b>（" + num(cl[k], 2) + "，" +
                 (ds === null ? "--" : signed(ds, 2) + "%") + "）<br/>" +
                 "上证 <b>" + num(mc[k], 1) + "</b>（" + num(st.mktC[k], 2) + "，" +
                 (dm === null ? "--" : signed(dm, 2) + "%") + "）<br/>" +
                 "累计超额 <b>" + signed(ex[k], 1) + "</b>%";
        }
      },
      axisPointer: { lineStyle: { color: "rgba(255,255,255,.18)" } },
      xAxis: axisCat(st.dates),
      yAxis: [
        {
          type: "value", scale: true,
          splitLine: { lineStyle: { color: C.split } },
          axisLabel: { color: C.txt, fontSize: 9 }
        },
        {
          type: "value", scale: true,
          splitLine: { show: false },
          axisLabel: { color: C.yellow, fontSize: 9, formatter: "{value}%" }
        }
      ],
      series: [
        {
          name: s.n, type: "line", smooth: false, symbol: "none",
          lineStyle: { color: C.blue, width: 2 },
          itemStyle: { color: C.blue },
          data: sc
        },
        {
          name: "上证指数", type: "line", smooth: false, symbol: "none",
          lineStyle: { color: "rgba(255,255,255,.38)", width: 1.4, type: "dashed" },
          itemStyle: { color: "rgba(255,255,255,.38)" },
          data: mc
        },
        {
          name: "累计超额", type: "line", yAxisIndex: 1, smooth: true, symbol: "none",
          lineStyle: { color: C.yellow, width: 1.3, opacity: .9 },
          itemStyle: { color: C.yellow },
          data: ex,
          markLine: {
            silent: true, symbol: "none",
            data: [{ yAxis: 0, lineStyle: { color: "rgba(255,255,255,.16)", type: "dashed", width: 1 }, label: { show: false } }]
          }
        }
      ]
    }, true);
  }

  function secZ(s, win) {
    win = win || 60;
    var d = s.d, out = [];
    for (var i = 0; i < d.length; i++) {
      var start = Math.max(0, i - win + 1), vals = [];
      for (var j = start; j <= i; j++) {
        var v = d[j];
        if (v !== null && v !== undefined && isFinite(v)) vals.push(v);
      }
      if (d[i] === null || d[i] === undefined || vals.length < 20) { out.push(null); continue; }
      var m = 0, k;
      for (k = 0; k < vals.length; k++) m += vals[k];
      m /= vals.length;
      var vv = 0;
      for (k = 0; k < vals.length; k++) vv += (vals[k] - m) * (vals[k] - m);
      var sd = Math.sqrt(vv / vals.length);
      out.push(sd ? +((d[i] - m) / sd).toFixed(2) : null);
    }
    return out;
  }

  function drawSecFlow(s, st) {
    var c = charts["chart-sec-flow"] || mkChart("chart-sec-flow");
    if (!c) return;
    var R = s.d.slice(st.off), F = s.f.slice(st.off);
    var Z = secZ(s).slice(st.off);
    var pts = [], i;
    for (i = 1; i < R.length; i++) {
      var a = R[i - 1], b = R[i];
      if (a === null || b === null) continue;
      if ((a < 0 && b >= 0) || (a >= 0 && b < 0)) {
        pts.push({
          value: [st.dates[i], b],
          itemStyle: { color: b >= 0 ? C.red : C.green, borderColor: "#0b1017", borderWidth: 1 },
          label: { show: false }
        });
      }
    }
    var absMax = 1;
    F.forEach(function (v) { if (v !== null) absMax = Math.max(absMax, Math.abs(v)); });
    absMax = Math.ceil(absMax * 1.15);

    c.setOption({
      grid: baseGrid(),
      tooltip: {
        trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 },
        formatter: function (ps) {
          var k = ps[0].dataIndex;
          var ds = (k > 0 && s.cl[k] !== null && s.cl[k - 1] !== null) ? (s.cl[k] / s.cl[k - 1] - 1) * 100 : null;
          var dm = (k > 0 && st.mktC[k] !== null && st.mktC[k - 1] !== null) ? (st.mktC[k] / st.mktC[k - 1] - 1) * 100 : null;
          return st.dates[k] + "<br/>R <b>" + signed(R[k], 2) + "</b>（60 日 z " + signed(Z[k], 2) + "）<br/>" +
                 "板块净流入 " + flowText(F[k]) + "<br/>" +
                 "板块净占比 " + num(s.r.slice(st.off)[k], 2) + "% · 大盘 " + num(st.mktR[k], 2) + "%<br/>" +
                 "当日涨跌 " + (ds === null ? "--" : signed(ds, 2) + "%") + " vs 上证 " +
                 (dm === null ? "--" : signed(dm, 2) + "%");
        }
      },
      axisPointer: { lineStyle: { color: "rgba(255,255,255,.18)" } },
      xAxis: axisCat(st.dates),
      yAxis: [
        {
          type: "value", min: -absMax, max: absMax,
          splitLine: { lineStyle: { color: C.split } },
          axisLabel: { color: C.txt, fontSize: 9 }
        },
        {
          type: "value", scale: true,
          splitLine: { show: false },
          axisLabel: { color: C.txt, fontSize: 9 }
        }
      ],
      series: [
        {
          name: "净流入", type: "bar", yAxisIndex: 0, barMaxWidth: 12,
          data: F.map(function (v) {
            return {
              value: v,
              itemStyle: {
                color: v === null ? C.gray : (v >= 0 ? C.redSoft : C.greenSoft),
                borderRadius: v >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3]
              }
            };
          })
        },
        {
          name: "相对资金强度 R", type: "line", yAxisIndex: 1, smooth: true, symbol: "none",
          lineStyle: { color: C.yellow, width: 1.8 },
          itemStyle: { color: C.yellow },
          data: R,
          markLine: {
            silent: true, symbol: "none",
            data: [
              { yAxis: 0, lineStyle: { color: "rgba(255,255,255,.45)", width: 1 }, label: { show: false } }
            ]
          },
          markPoint: {
            symbol: "circle", symbolSize: 6, silent: true,
            data: pts
          }
        }
      ]
    }, true);
  }

  /* ---------- 累计：资金流 / 超额收益 ---------- */
  function drawSecCum(s, st) {
    var cl = s.cl.slice(st.off), F = s.f.slice(st.off);
    var baseS = null, i;
    for (i = 0; i < cl.length; i++) if (cl[i] !== null) { baseS = cl[i]; break; }
    var baseM = st.mktC[0];

    var cum = [], acc = 0;
    for (i = 0; i < F.length; i++) {
      acc += (F[i] === null || F[i] === undefined) ? 0 : F[i];
      cum.push(+acc.toFixed(1));
    }
    var ex = cl.map(function (v, k) {
      if (v === null || !baseS || !baseM || st.mktC[k] === null) return null;
      return +(((v / baseS - 1) - (st.mktC[k] / baseM - 1)) * 100).toFixed(2);
    });

    // 5 日均值：累计曲线的「均线」没有意义（只是把曲线右移两天），
    // 真正能看拐点的是「每日增量」的 5 日均，即最近 5 天平均每天流入多少、平均每天超额多少。
    function ma5(arr) {
      var out = [], i, j, sum, n;
      for (i = 0; i < arr.length; i++) {
        sum = 0; n = 0;
        for (j = Math.max(0, i - 4); j <= i; j++) {
          if (arr[j] === null || arr[j] === undefined) continue;
          sum += arr[j]; n++;
        }
        out.push(n >= 3 ? +(sum / n).toFixed(2) : null);
      }
      return out;
    }
    var ma5f = ma5(F);
    var dEx = ex.map(function (v, k) {
      if (v === null || k === 0 || ex[k - 1] === null) return null;
      return v - ex[k - 1];
    });
    var ma5x = ma5(dEx);

    var cf = charts["chart-sec-cumf"] || mkChart("chart-sec-cumf");
    if (cf) {
      cf.setOption({
        grid: { left: 48, right: 40, top: 16, bottom: 22 },
        tooltip: {
          trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
          textStyle: { color: "#e8eef6", fontSize: 11 },
          formatter: function (ps) {
            var k = ps[0].dataIndex;
            return st.dates[k] + "<br/>累计净流入 <b>" + flowText(cum[k], 0) + "</b><br/>" +
                   "当日净流入 " + flowText(F[k]) + "（净占比 " + num(s.r.slice(st.off)[k], 2) + "%）<br/>" +
                   "5 日均净流入 <b>" + (ma5f[k] === null ? "--" : flowText(ma5f[k], 1)) + "/日</b>";
          }
        },
        axisPointer: { lineStyle: { color: "rgba(255,255,255,.18)" } },
        xAxis: axisCat(st.dates),
        yAxis: [
          {
            type: "value", scale: true,
            splitLine: { lineStyle: { color: C.split } },
            axisLabel: { color: C.txt, fontSize: 9 }
          },
          {
            type: "value", scale: true,
            splitLine: { show: false },
            axisLabel: { color: C.yellow, fontSize: 8, formatter: "{value}" }
          }
        ],
        series: [
          {
            name: "累计净流入", type: "bar", barMaxWidth: 10,
            data: cum.map(function (v) {
              return {
                value: v,
                itemStyle: {
                  color: v >= 0 ? C.redSoft : C.greenSoft,
                  borderRadius: v >= 0 ? [2, 2, 0, 0] : [0, 0, 2, 2]
                }
              };
            }),
            markLine: {
              silent: true, symbol: "none",
              data: [{ yAxis: 0, lineStyle: { color: "rgba(255,255,255,.35)", width: 1 }, label: { show: false } }]
            }
          },
          {
            name: "5 日均净流入", type: "line", yAxisIndex: 1, smooth: true, symbol: "none",
            lineStyle: { color: C.yellow, width: 1.3, opacity: .9 },
            itemStyle: { color: C.yellow },
            data: ma5f,
            markLine: {
              silent: true, symbol: "none",
              data: [{ yAxis: 0, lineStyle: { color: "rgba(255,210,94,.35)", type: "dashed", width: 1 }, label: { show: false } }]
            }
          }
        ]
      }, true);
    }

    var cx = charts["chart-sec-cumx"] || mkChart("chart-sec-cumx");
    if (cx) {
      cx.setOption({
        grid: { left: 44, right: 34, top: 16, bottom: 22 },
        tooltip: {
          trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
          textStyle: { color: "#e8eef6", fontSize: 11 },
          formatter: function (ps) {
            var k = ps[0].dataIndex;
            return st.dates[k] + "<br/>累计超额 <b>" + signed(ex[k], 1) + "%</b><br/>" +
                   esc(s.n) + " 累计 " + signed(baseS ? (cl[k] / baseS - 1) * 100 : null, 1) + "% · 上证 累计 " +
                   signed(st.mktC[k] !== null ? (st.mktC[k] / baseM - 1) * 100 : null, 1) + "%<br/>" +
                   "5 日均超额 <b>" + (ma5x[k] === null ? "--" : signed(ma5x[k], 2) + "%/日") + "</b>";
          }
        },
        axisPointer: { lineStyle: { color: "rgba(255,255,255,.18)" } },
        xAxis: axisCat(st.dates),
        yAxis: [
          {
            type: "value", scale: true,
            splitLine: { lineStyle: { color: C.split } },
            axisLabel: { color: C.txt, fontSize: 9, formatter: "{value}%" }
          },
          {
            type: "value", scale: true,
            splitLine: { show: false },
            axisLabel: { color: C.blue, fontSize: 8, formatter: "{value}%" }
          }
        ],
        series: [{
          name: "累计超额", type: "line", smooth: true, symbol: "none",
          lineStyle: { color: C.yellow, width: 1.8 },
          itemStyle: { color: C.yellow },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "rgba(255,210,94,.22)" },
              { offset: 1, color: "rgba(255,210,94,0)" }
            ])
          },
          data: ex,
          markLine: {
            silent: true, symbol: "none",
            data: [{ yAxis: 0, lineStyle: { color: "rgba(255,255,255,.35)", width: 1 }, label: { show: false } }]
          }
        },
        {
          name: "5 日均超额", type: "line", yAxisIndex: 1, smooth: true, symbol: "none",
          lineStyle: { color: C.blue, width: 1.2, opacity: .85 },
          itemStyle: { color: C.blue },
          data: ma5x,
          markLine: {
            silent: true, symbol: "none",
            data: [{ yAxis: 0, lineStyle: { color: "rgba(77,141,255,.3)", type: "dashed", width: 1 }, label: { show: false } }]
          }
        }]
      }, true);
    }
  }

  /* ---------- 东财被封时的兜底：新浪当日板块资金流 ---------- */
  function renderSinaFallback() {
    var box = $("sina-box");
    if (!box) return;
    var s = window.THS_SECTORS || window.SINA_SECTORS;
    if (!s || !s.list || !s.list.length) { box.hidden = true; return; }
    var srcTag = (s.meta && /同花顺/.test(s.meta.source || "")) ? "同花顺" : "新浪";
    var titleEl = $("sina-title");
    if (titleEl) titleEl.textContent = "今日板块资金流 · " + srcTag;
    var subEl = $("sina-sub");
    if (subEl) subEl.textContent = "红=净流入，绿=净流出（亿，" + srcTag + "口径）";
    var secLast = (SEC && SEC.meta && SEC.meta.asOf) || "";
    var sinaLast = (s.meta && s.meta.asOf) || "";
    // 只在「东财数据落后于新浪快照」时显示，避免平时重复展示
    if (!sinaLast || (secLast && secLast >= sinaLast)) { box.hidden = true; return; }

    var today = sinaLast;
    function val(it) {
      var v = (it.net || {})[today];
      return (typeof v === "number") ? v : null;
    }
    var rows = s.list.slice().filter(function (it) { return val(it) !== null; });
    rows.sort(function (a, b) { return val(b) - val(a); });
    var top = rows.slice(0, 10);
    var bot = rows.slice(-10).reverse();
    function row(it) {
      var v = val(it);
      var c = (it.chg || {})[today];
      return '<div class="sina-row"><span class="sina-name">' + esc(it.n) +
        '<i class="heat-kind' + (it.k === "概念" ? " con" : "") + '">' + (it.k === "概念" ? "概" : "行") + "</i></span>" +
        '<span class="sina-net ' + (v >= 0 ? "up" : "dn") + '">' + (v >= 0 ? "+" : "") + num(v, 0) + " 亿</span>" +
        '<span class="sina-chg ' + ((c || 0) >= 0 ? "up" : "dn") + '">' +
        (c === null || c === undefined ? "--" : signed(c, 1) + "%") + "</span></div>";
    }
    $("sina-in").innerHTML = top.map(row).join("");
    $("sina-out").innerHTML = bot.map(row).join("");
    $("sina-asof").textContent = sinaLast + " · " + rows.length + " 个板块 · 已累积 " + (s.dates || []).length + " 天";
    $("sina-note").textContent = "东财接口被限流，上面的历史序列暂时停在 " +
      (secLast || "旧日期") + "。这里是" + srcTag + "口径（净额 = 流入 − 流出，全部成交），" +
      "与东财「主力净流入」不可直接比较，只用于看当天方向；已剔除融资融券、沪深股通、" +
      "业绩预告这类非题材板块。";

    // 今日板块净额 Top10 / Bottom10：横向柱（与其他卡同一套 ECharts 风格）
    var tcHost = $("chart-sina-top");
    if (tcHost && window.echarts) {
      var tin = rows.slice(0, 10);
      var tout = rows.slice(-10);
      // yAxis 索引 0 在底部：从最流出 → 最流入，流入排在上面
      var cats = tout.concat(tin.slice().reverse());
      var vals = cats.map(val);
      // 卡片一开始可能是隐藏的（宽度 0），ECharts 会按 100px 初始化；等到真正有宽度再画
      var paint = function () {
        if (tcHost.offsetWidth < 60) { setTimeout(paint, 150); return; }
        var tc = charts["chart-sina-top"] ||
          (charts["chart-sina-top"] = echarts.init(tcHost, null, { renderer: "canvas" }));
        tc.setOption({
        animationDuration: 300,
        grid: { left: 82, right: 46, top: 12, bottom: 26 },
        tooltip: {
          trigger: "axis", axisPointer: { type: "shadow" },
          backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
          textStyle: { color: "#e8eef6", fontSize: 11 },
          formatter: function (ps) {
            var p = ps[0];
            var it = cats[p.dataIndex];
            var c = (it.chg || {})[today];
            return esc(it.n) + "（" + (it.k || "") + "）<br/>净额 " +
              (p.value >= 0 ? "+" : "") + p.value.toFixed(1) + " 亿<br/>涨跌 " +
              (c === null || c === undefined ? "--" : signed(c, 2) + "%");
          }
        },
        xAxis: {
          type: "value",
          axisLine: { show: false }, axisTick: { show: false },
          axisLabel: { color: "#8b98a8", fontSize: 10 },
          splitLine: { lineStyle: { color: "rgba(255,255,255,.07)" } }
        },
        yAxis: {
          type: "category",
          data: cats.map(function (it) { return it.n; }),
          axisLine: { show: false }, axisTick: { show: false },
          axisLabel: { color: "#c9d4e2", fontSize: 10, width: 74, overflow: "truncate" }
        },
        series: [{
          type: "bar",
          barWidth: 11,
          data: vals.map(function (v) {
            return {
              value: v,
              itemStyle: {
                color: v >= 0 ? "#ff4d5e" : "#22c55e",
                borderRadius: v >= 0 ? [0, 3, 3, 0] : [3, 0, 0, 3]
              }
            };
          }),
          markLine: {
            silent: true, symbol: "none",
            data: [{ xAxis: 0, lineStyle: { color: "rgba(255,255,255,.28)", width: 1, type: "solid" }, label: { show: false } }]
          }
        }]
        }, true);
        tc.resize();
        requestAnimationFrame(function () { tc.resize(); });
        setTimeout(function () { try { tc.resize(); } catch (e) { /* 忽略 */ } }, 250);
        setTimeout(function () { try { tc.resize(); } catch (e) { /* 忽略 */ } }, 700);
      };
      paint();
    }

    // 攒够 3 天画一张「净流入板块数 + 合计净额」的小图
    var cv = $("chart-sina");
    var ds = s.dates || [];
    if (cv && ds.length >= 3 && window.echarts) {
      cv.parentNode.style.display = "";
      var cnt = [], sum = [];
      ds.forEach(function (d) {
        var c = 0, t = 0;
        s.list.forEach(function (it) {
          var v = (it.net || {})[d];
          if (typeof v === "number") { t += v; if (v > 0) c++; }
        });
        cnt.push(c); sum.push(+t.toFixed(1));
      });
      var ch = charts["chart-sina"] || (charts["chart-sina"] = echarts.init(cv, null, { renderer: "canvas" }));
      ch.setOption({
        grid: { left: 30, right: 34, top: 18, bottom: 22 },
        tooltip: {
          trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
          textStyle: { color: "#e8eef6", fontSize: 11 },
          formatter: function (ps) {
            var k = ps[0].dataIndex;
            return ds[k] + "<br/>净流入板块 <b>" + cnt[k] + "</b> 个（共 " + s.list.length + "）<br/>" +
                   "合计净额 " + signed(sum[k], 0) + " 亿";
          }
        },
        xAxis: axisCat(ds),
        yAxis: [
          { type: "value", splitLine: { lineStyle: { color: C.split } }, axisLabel: { color: C.txt, fontSize: 9 } },
          { type: "value", scale: true, splitLine: { show: false }, axisLabel: { color: C.yellow, fontSize: 8 } }
        ],
        series: [
          { name: "净流入板块数", type: "bar", barMaxWidth: 10,
            data: cnt.map(function (v) { return { value: v, itemStyle: { color: C.redSoft, borderRadius: [2, 2, 0, 0] } }; }) },
          { name: "合计净额", type: "line", yAxisIndex: 1, smooth: true, symbol: "none",
            lineStyle: { color: C.yellow, width: 1.4 }, itemStyle: { color: C.yellow }, data: sum }
        ]
      }, true);
    } else if (cv) {
      cv.parentNode.style.display = "none";
    }
    box.hidden = false;
  }

  /* ---------- 板块热力榜 ---------- */
  var HEAT_KEY = "f";
  var HEAT_ALL = false;

  function heatChg(s) {
    if (s.cl.length < 2) {
      // 索引里只有一天，用 cl2（前一日收盘）算涨跌幅
      if (s.cl[0] === null || s.cl[0] === undefined || s.cl2 === null || s.cl2 === undefined) return null;
      return (s.cl[0] / s.cl2 - 1) * 100;
    }
    var i = s.cl.length - 1;
    while (i > 0 && (s.cl[i] === null || s.cl[i - 1] === null)) i--;
    if (i <= 0) return null;
    return (s.cl[i] / s.cl[i - 1] - 1) * 100;
  }

  function heatKey(s, key) {
    if (key === "f5") {
      if (s.f5 !== undefined && s.f5 !== null) return s.f5;
      var sum = 0, n = 0, last = s.f.length - 1;
      for (var i = Math.max(0, last - 4); i <= last; i++) {
        var v = s.f[i];
        if (v === null || v === undefined) continue;
        sum += v; n++;
      }
      return n >= 3 ? sum : null;
    }
    var j = s.f.length - 1;
    return key === "f" ? s.f[j] : s.d[j];
  }

  function heatRow(s, rank, maxAbs, key) {
    var j = s.f.length - 1;
    var rv = s.d[j], chg = heatChg(s);
    var fv = key === "f5" ? heatKey(s, "f5") : s.f[j];
    var w = Math.min(100, Math.round(Math.abs(fv || 0) / maxAbs * 100));
    var chgTxt = chg === null ? "" : '<em class="' + (chg >= 0 ? "up" : "dn") + '">' +
      (chg >= 0 ? "+" : "") + chg.toFixed(1) + "%</em>";
    var kindTag = SEC_KIND === "all"
      ? '<i class="heat-kind' + (secKindOf(s) === "con" ? " con" : "") + '">' + secKindTag(s) + "</i>"
      : "";
    return '<div class="heat-row' + (s.c === SEC_CODE ? " on" : "") + '" data-code="' + s.c + '">' +
      '<span class="heat-rank">' + rank + "</span>" +
      '<span class="heat-name">' + esc(s.n) + kindTag + chgTxt + "</span>" +
      '<span class="heat-flow ' + (fv >= 0 ? "up" : "dn") + '">' + (fv >= 0 ? "+" : "") + Number(fv).toFixed(1) + "</span>" +
      '<span class="heat-r ' + (rv >= 0 ? "up" : "dn") + '">' + signed(rv, 2) + "</span>" +
      '<i class="heat-bar' + (fv < 0 ? " dn" : "") + '" style="width:' + w + '%"></i>' +
      "</div>";
  }

  function renderHeat() {
    var box = $("sec-heat");
    var src = secSource();
    if (!box || !src.list.length) return;
    var key = HEAT_KEY === "f" ? "f" : (HEAT_KEY === "f5" ? "f5" : "d");
    var arr = src.list.filter(function (s) {
      return SEC_KIND === "all" || secKindOf(s) === SEC_KIND;
    }).map(function (s) { return { s: s, k: heatKey(s, key) }; })
      .filter(function (o) { return o.k !== null && o.k !== undefined; });
    arr.sort(function (a, b) { return b.k - a.k; });
    var maxAbs = 1;
    if (key === "f5") {
      arr.forEach(function (o) { var v = Math.abs(o.k || 0); if (v > maxAbs) maxAbs = v; });
    } else {
      arr.forEach(function (o) {
        var v = Math.abs(o.s.f[o.s.f.length - 1] || 0);
        if (v > maxAbs) maxAbs = v;
      });
    }
    var rows = [];
    arr.forEach(function (o, i) { rows.push(heatRow(o.s, i + 1, maxAbs, key)); });
    box.innerHTML = rows.join("");
    var tabs = $("sec-heat-tabs");
    if (tabs) {
      Array.prototype.forEach.call(tabs.children, function (b) {
        b.classList.toggle("on", b.getAttribute("data-k") === HEAT_KEY);
      });
    }
    var rhead = $("heat-rhead");
    if (rhead) rhead.textContent = "R";
    var fhead = $("heat-fhead");
    if (fhead) fhead.textContent = key === "f5" ? "5日净流入(亿)" : "净流入(亿)";
  }

  function renderSector() {
    var src = secSource();
    if (!src.list.length) return;
    if (!src.full) {
      // 索引已到、完整序列还在下载：先把列表和标题显示出来
      $("sec-asof").textContent = "截至 " + (src.dates[src.dates.length - 1] || "") + " · " + src.list.length + " 板块 · 图表加载中…";
      return;
    }
    // 东财被限流时数据会停在某一天：把三张图撤掉，避免让人以为「今天没资金」
    var latestDay = (DATA && DATA.days && DATA.days.length) ? DATA.days[DATA.days.length - 1].date : null;
    var stale = !!(SEC.meta && SEC.meta.asOf && latestDay && SEC.meta.asOf < latestDay);
    ["chart-sec-cmp", "chart-sec-flow", "chart-sec-cumf", "chart-sec-cumx"].forEach(function (id) {
      var el = $(id);
      var card = el && el.closest ? el.closest(".card") : null;
      if (card) card.style.display = stale ? "none" : "";
    });
    var pick = document.querySelector(".sec-pick-card");
    if (pick) pick.style.display = stale ? "none" : "";
    var sn = $("sec-stale");
    if (sn) {
      sn.hidden = !stale;
      if (stale) {
        sn.innerHTML = "东财行情接口被限流，板块资金流的 60 天历史停在 <b>" + SEC.meta.asOf +
          "</b>（最新交易日 " + latestDay + "），三张图先撤了。上方「今日板块资金流 · 新浪口径」是替代来源，" +
          "图表用新浪快照从 12-02 起逐日累积，攒够天数会自动长出来；东财一解封就自动补回 60 天历史。";
      }
    }
    var off = Math.max(0, SEC.dates.length - RANGE);
    var st = secState(off);
    var s = secFind(SEC_CODE);
    // 当前板块被「行业/概念」筛选挡住时，自动跳到该分类里的第一个
    if (SEC_KIND !== "all" && secKindOf(s) !== SEC_KIND) s = secPool()[0] || s;
    SEC_CODE = s.c;
    drawSecCmp(s, st);
    drawSecFlow(s, st);
    drawSecCum(s, st);
    $("sec-brief").innerHTML = secBrief(s, off);
    $("sec-asof").textContent = "截至 " + SEC.meta.asOf.slice(5) + " · " + SEC.list.length + " 板块 · " + SEC.dates.length + " 日";
    var sel = $("sector-select");
    if (sel && sel.value !== s.c) sel.value = s.c;
    renderHeat();
  }

  function fillSectorSelect() {
    var sel = $("sector-select");
    if (!sel || !SEC) return;
    var pool = secPool();
    sel.innerHTML = pool.map(function (s) {
      return '<option value="' + s.c + '">' + esc(s.n) + "（" + secKindTag(s) + "）" +
        flowText(s.f[s.f.length - 1]) + "</option>";
    }).join("");
    sel.value = SEC_CODE;
    var quick = $("sec-quick");
    if (quick) {
      quick.innerHTML = SEC.list.slice(0, 4).map(function (s) {
        return '<button class="chip' + (s.c === SEC_CODE ? " on" : "") + '" data-code="' + s.c + '">' +
          esc(s.n) + "</button>";
      }).join("");
    }
  }

  function renderHits(q) {
    var box = $("sec-hits");
    if (!box || !SEC) return;
    q = (q || "").trim();
    if (!q) { box.hidden = true; box.innerHTML = ""; return; }
    var key = q.toUpperCase();
    var hits = secPool().filter(function (s) {
      return s.n.indexOf(q) >= 0 || s.c.toUpperCase() === key;
    });
    if (!hits.length) {
      box.hidden = false;
      box.innerHTML = '<span class="empty">没找到「' + esc(q) + '」，换个词试试</span>';
      return;
    }
    // 名称以关键字开头的排前面，其次按当日净流入绝对值
    hits.sort(function (a, b) {
      var pa = a.n.indexOf(q) === 0 ? 0 : 1, pb = b.n.indexOf(q) === 0 ? 0 : 1;
      if (pa !== pb) return pa - pb;
      return Math.abs(b.f[b.f.length - 1] || 0) - Math.abs(a.f[a.f.length - 1] || 0);
    });
    box.hidden = false;
    box.innerHTML = hits.slice(0, 18).map(function (s) {
      return '<button class="chip' + (s.c === SEC_CODE ? " on" : "") + '" data-code="' + s.c + '">' +
        esc(s.n) + '<em>' + secKindTag(s) + " " + flowText(s.f[s.f.length - 1]) + "</em></button>";
    }).join("");
  }

  function loadScript(src, cb) {
    var s = document.createElement("script");
    s.src = src;
    s.async = true;
    s.onload = function () { cb(null); };
    s.onerror = function () { cb(new Error("load fail: " + src)); };
    document.body.appendChild(s);
  }

  function renderSectorUI() {
    fillSectorSelect();
    renderHeat();
    renderSector();
    var q = $("sec-search");
    if (q && q.value) renderHits(q.value);
  }

  function initSectors() {
    if (secLoading) return;
    if (!document.body) return;
    if (SEC) {
      hydrateSEC();
      if (!SEC_CODE) {
        var ind0 = SEC.list.filter(function (s) { return secKindOf(s) === "ind"; })[0];
        SEC_CODE = (ind0 || SEC.list[0]).c;
      }
      renderSectorUI();
      return;
    }
    secLoading = true;
    var ver = "?d=" + dataVer();

    // 第一段：轻量索引（几十 KB），先把板块列表和热力榜铺出来
    loadScript("data/sectors_index.js" + ver, function (err) {
      SECI = window.SECTOR_INDEX || null;
      if (!SEC_CODE && SECI && SECI.list && SECI.list.length) {
        var ind = SECI.list.filter(function (s) { return (s.k || "ind") === "ind"; })[0];
        SEC_CODE = (ind || SECI.list[0]).c;
      }
      if (SECI) renderSectorUI();

      // 第二段：完整 60 天序列，到了再画图
      loadScript("data/sectors.js" + ver, function (err2) {
        secLoading = false;
        SEC = window.SECTOR_DATA || null;
        if (!SEC) {
          if ($("sec-brief")) {
            $("sec-brief").textContent = err || err2
              ? "板块数据加载失败，下拉刷新重试" : "板块数据为空，请运行 scripts/build_sectors.py";
          }
          return;
        }
        hydrateSEC();
        if (!SEC_CODE) {
          var ind2 = SEC.list.filter(function (s) { return secKindOf(s) === "ind"; })[0];
          SEC_CODE = (ind2 || SEC.list[0]).c;
        }
        renderSectorUI();
        // 东财被封、历史停在旧日期时，用同花顺（撮不到就退回新浪）当日快照兜底
        // 这两个文件每天都会变，按分钟打戳，避免手机拿到旧结构
        loadScript("data/ths_sectors.js?t=" + Math.floor(Date.now() / 60000), function () {
          loadScript("data/sina_sectors.js?t=" + Math.floor(Date.now() / 60000), function () {
            try { renderSinaFallback(); } catch (e) { /* 忽略 */ }
          });
        });
      });
    });
  }

  function bindSectors() {
    var sel = $("sector-select");
    if (sel) {
      sel.addEventListener("change", function () {
        SEC_CODE = this.value;
        var quick = $("sec-quick");
        if (quick) {
          Array.prototype.forEach.call(quick.children, function (b) {
            b.classList.toggle("on", b.getAttribute("data-code") === SEC_CODE);
          });
        }
        renderSector();
        renderHits(($("sec-search") || {}).value);
      });
    }
    var quick = $("sec-quick");
    if (quick) {
      quick.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b) return;
        SEC_CODE = b.getAttribute("data-code");
        Array.prototype.forEach.call(quick.children, function (x) { x.classList.remove("on"); });
        b.classList.add("on");
        renderSector();
        renderHits(($("sec-search") || {}).value);
      });
    }
    var se = $("sec-search");
    if (se) {
      se.addEventListener("input", function () { renderHits(this.value); });
      se.addEventListener("search", function () { renderHits(this.value); });
    }
    var kind = $("sec-kind");
    if (kind) {
      kind.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b) return;
        SEC_KIND = b.getAttribute("data-k") || "all";
        Array.prototype.forEach.call(kind.children, function (x) {
          x.classList.toggle("on", x === b);
        });
        fillSectorSelect();
        renderSector();
        renderHits(($("sec-search") || {}).value);
      });
    }
    var hits = $("sec-hits");
    if (hits) {
      hits.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b) return;
        SEC_CODE = b.getAttribute("data-code");
        renderSector();
        var sel = $("sector-select");
        if (sel) sel.value = SEC_CODE;
        renderHits(($("sec-search") || {}).value);
      });
    }
    var heat = $("sec-heat");
    if (heat) {
      heat.addEventListener("click", function (e) {
        var row = e.target.closest(".heat-row");
        if (!row) return;
        SEC_CODE = row.getAttribute("data-code");
        var s2 = $("sector-select");
        if (s2) s2.value = SEC_CODE;
        var q = $("sec-quick");
        if (q) Array.prototype.forEach.call(q.children, function (b) {
          b.classList.toggle("on", b.getAttribute("data-code") === SEC_CODE);
        });
        renderSector();
        var cmp = $("chart-sec-cmp");
        if (cmp && cmp.scrollIntoView) cmp.scrollIntoView({ behavior: "smooth", block: "center" });
      });
    }
    var heatTabs = $("sec-heat-tabs");
    if (heatTabs) {
      heatTabs.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b) return;
        HEAT_KEY = b.getAttribute("data-k");
        renderHeat();
      });
    }
    var heatMore = $("sec-heat-more");
    if (heatMore) heatMore.addEventListener("click", function () { HEAT_ALL = !HEAT_ALL; renderHeat(); });
  }


  /* ===== 期权 PCR ===== */
  var PCR = window.PCR_DATA || null;
  var pcrLoading = false;

  function pcrRat(put, call) {
    var out = [];
    for (var i = 0; i < put.length; i++) {
      out.push(call[i] ? put[i] / call[i] * 100 : null);
    }
    return out;
  }

  function pcrAvg(arr, n) {
    var s = arr.slice(Math.max(0, arr.length - n)).filter(function (v) { return v != null; });
    if (!s.length) return null;
    var t = 0;
    for (var i = 0; i < s.length; i++) t += s[i];
    return t / s.length;
  }

  function pcrZsc(arr) {
    if (arr.length < 6) return null;
    var m = 0, v = 0, i;
    for (i = 0; i < arr.length; i++) m += arr[i];
    m /= arr.length;
    for (i = 0; i < arr.length; i++) v += (arr[i] - m) * (arr[i] - m);
    v /= arr.length;
    if (!v) return null;
    return (arr[arr.length - 1] - m) / Math.sqrt(v);
  }

  function renderPCR() {
    if (!PCR || !PCR.dates || !PCR.dates.length) return;
    var vol = pcrRat(PCR.mkt.pv, PCR.mkt.cv);
    var oi = pcrRat(PCR.mkt.po, PCR.mkt.co);
    var n = PCR.dates.length - 1;
    var v5 = pcrAvg(vol, 5), o5 = pcrAvg(oi, 5);
    $('pcr-vol').textContent = vol[n] == null ? '–' : vol[n].toFixed(1);
    $('pcr-vol5').textContent = '5 日均 ' + (v5 == null ? '–' : v5.toFixed(1));
    $('pcr-oi').textContent = oi[n] == null ? '–' : oi[n].toFixed(1);
    $('pcr-oi5').textContent = '5 日均 ' + (o5 == null ? '–' : o5.toFixed(1));
    var z = pcrZsc(vol.slice(Math.max(0, vol.length - 20)).filter(function (v) { return v != null; }));
    $('pcr-z').textContent = z == null ? '–' : (z > 0 ? '+' : '') + z.toFixed(2);
    $('pcr-z').style.color = z != null && Math.abs(z) >= 2 ? C.yellow : '';
    $('pcr-zt').textContent = z == null ? '样本不足' : (Math.abs(z) >= 2 ? '情绪突变' : '正常区间');
    $('pcr-asof').textContent = '截至 ' + PCR.meta.asOf.slice(5) + ' · ' + PCR.und.length + ' 标的 · ' + PCR.dates.length + ' 日';
    drawPCR(vol, oi);
  }

  function drawPCR(vol, oi) {
    var c = charts['chart-pcr'] || mkChart('chart-pcr');
    if (!c) return;
    var off = Math.max(0, PCR.dates.length - RANGE);
    var dates = PCR.dates.slice(off);
    var vs = vol.slice(off).map(function (v) { return v == null ? null : +v.toFixed(1); });
    var os = oi.slice(off).map(function (v) { return v == null ? null : +v.toFixed(1); });
    var px = PCR.hs300.slice(off);
    c.setOption({
      grid: { left: 40, right: 40, top: 26, bottom: 24 },
      legend: {
        data: ['沪深300', '成交量PCR', '持仓量PCR'],
        top: 0, itemWidth: 12, itemHeight: 8,
        textStyle: { color: C.txt, fontSize: 9 }
      },
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(18,24,32,.96)',
        borderColor: '#2a3542',
        textStyle: { color: '#e8eef6', fontSize: 11 },
        formatter: function (ps) {
          var i = ps[0].dataIndex;
          return dates[i] + '<br/>沪深300 <b>' + (px[i] == null ? '--' : px[i].toFixed(2)) + '</b><br/>' +
            '成交量PCR <b>' + (vs[i] == null ? '--' : vs[i]) + '</b><br/>' +
            '持仓量PCR <b>' + (os[i] == null ? '--' : os[i]) + '</b>';
        }
      },
      xAxis: axisCat(dates),
      yAxis: [
        {
          type: 'value', scale: true,
          axisLabel: { color: C.txt, fontSize: 9 },
          splitLine: { lineStyle: { color: C.split } }
        },
        {
          type: 'value', scale: true,
          axisLabel: { color: C.txt, fontSize: 9 },
          splitLine: { show: false }
        }
      ],
      series: [
        {
          name: '沪深300', type: 'line', yAxisIndex: 0, data: px,
          symbol: 'none', smooth: true, lineStyle: { width: 1.2, color: '#6b7789' }
        },
        {
          name: '成交量PCR', type: 'line', yAxisIndex: 1, data: vs,
          symbol: 'none', lineStyle: { width: 1.7, color: C.red },
          markLine: {
            silent: true, symbol: 'none',
            data: [{ yAxis: 100, lineStyle: { color: '#4a5568', type: 'dashed', width: 1 }, label: { show: false } }]
          }
        },
        {
          name: '持仓量PCR', type: 'line', yAxisIndex: 1, data: os,
          symbol: 'none', lineStyle: { width: 1.2, color: C.blue, type: 'dashed' }
        }
      ]
    });
  }

  function initPCR() {
    if (!document.body || pcrLoading) return;
    if (PCR) { renderPCR(); return; }
    pcrLoading = true;
    var s = document.createElement('script');
    s.src = 'data/pcr.js?t=' + Math.floor(Date.now() / 60000);
    s.async = true;
    s.onload = function () {
      PCR = window.PCR_DATA || null;
      pcrLoading = false;
      if (!PCR) return;
      renderPCR();
    };
    s.onerror = function () { pcrLoading = false; };
    document.body.appendChild(s);
  }

  /* ===== 资金分层 ===== */
  var FLOW = window.FLOW_DATA || null;
  var flowLoading = false;

  function flowSum(arr, n) {
    var s = arr.slice(Math.max(0, arr.length - n));
    var t = 0;
    for (var i = 0; i < s.length; i++) t += s[i];
    return t;
  }

  function flowMa(arr, n) {
    var out = [];
    for (var i = 0; i < arr.length; i++) {
      var s = arr.slice(Math.max(0, i - n + 1), i + 1);
      var t = 0;
      for (var j = 0; j < s.length; j++) t += s[j];
      out.push(+(t / s.length).toFixed(2));
    }
    return out;
  }

  function renderFlow() {
    if (!FLOW || !FLOW.dates || !FLOW.dates.length) return;
    var t = FLOW.tiers;
    var big = [], retail = [], i;
    for (i = 0; i < FLOW.dates.length; i++) {
      big.push(+(t.xl[i] + t.l[i]).toFixed(2));
      retail.push(+(t.m[i] + t.s[i]).toFixed(2));
    }
    var n = big.length - 1;
    $('flow-big').textContent = big[n].toFixed(1);
    $('flow-big').style.color = big[n] >= 0 ? C.red : C.green;
    $('flow-big5').textContent = '5 日 ' + flowSum(big, 5).toFixed(0) + ' 亿';
    $('flow-retail').textContent = retail[n].toFixed(1);
    $('flow-retail').style.color = retail[n] >= 0 ? C.red : C.green;
    $('flow-retail5').textContent = '5 日 ' + flowSum(retail, 5).toFixed(0) + ' 亿';
    var s20 = flowSum(big, 20);
    $('flow-diff').textContent = (s20 >= 0 ? '+' : '') + s20.toFixed(0);
    $('flow-diff').style.color = s20 >= 0 ? C.yellow : C.blue;
    $('flow-diff5').textContent = s20 >= 0 ? '净流入' : '净流出';
    $('flow-asof').textContent = '截至 ' + FLOW.meta.asOf.slice(5) + ' · ' + FLOW.dates.length + ' 日';
    drawFlow(big, retail);
  }

  function drawFlow(big, retail) {
    var c = charts['chart-flow'] || mkChart('chart-flow');
    if (!c) return;
    var off = Math.max(0, FLOW.dates.length - RANGE);
    var dates = FLOW.dates.slice(off);
    var ma = flowMa(big, 5).slice(off);
    c.setOption({
      grid: { left: 44, right: 16, top: 26, bottom: 24 },
      legend: {
        data: ['大资金', '散户', '大资金 5 日均'],
        top: 0, itemWidth: 12, itemHeight: 8,
        textStyle: { color: C.txt, fontSize: 9 }
      },
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(18,24,32,.96)',
        borderColor: '#2a3542',
        textStyle: { color: '#e8eef6', fontSize: 11 },
        formatter: function (ps) {
          var i2 = ps[0].dataIndex;
          return dates[i2] + '<br/>大资金 <b>' + (big[off + i2] >= 0 ? '+' : '') + big[off + i2] + ' 亿</b><br/>' +
            '散户 <b>' + (retail[off + i2] >= 0 ? '+' : '') + retail[off + i2] + ' 亿</b><br/>' +
            '5 日均 <b>' + (ma[i2] >= 0 ? '+' : '') + ma[i2] + ' 亿</b>';
        }
      },
      xAxis: axisCat(dates),
      yAxis: {
        type: 'value',
        axisLabel: { color: C.txt, fontSize: 9 },
        splitLine: { lineStyle: { color: C.split } }
      },
      series: [
        {
          name: '大资金', type: 'bar', barMaxWidth: 7, barGap: '-10%', color: C.red,
          data: big.slice(off),
          itemStyle: { color: function (p) { return p.value >= 0 ? C.red : C.green; } }
        },
        {
          name: '散户', type: 'bar', barMaxWidth: 7, color: 'rgba(255,77,94,.45)',
          data: retail.slice(off),
          itemStyle: { color: function (p) { return p.value >= 0 ? 'rgba(255,77,94,.42)' : 'rgba(34,197,94,.42)'; } }
        },
        {
          name: '大资金 5 日均', type: 'line', data: ma,
          symbol: 'none', smooth: true, lineStyle: { width: 1.7, color: C.yellow },
          markLine: {
            silent: true, symbol: 'none',
            data: [{ yAxis: 0, lineStyle: { color: '#4a5568', type: 'dashed', width: 1 }, label: { show: false } }]
          }
        }
      ]
    });
  }

  function initFlow() {
    if (!document.body || flowLoading) return;
    if (FLOW) { renderFlow(); return; }
    flowLoading = true;
    var s = document.createElement('script');
    s.src = 'data/flow.js?t=' + Math.floor(Date.now() / 60000);
    s.async = true;
    s.onload = function () {
      FLOW = window.FLOW_DATA || null;
      flowLoading = false;
      if (!FLOW) return;
      renderFlow();
    };
    s.onerror = function () { flowLoading = false; };
    document.body.appendChild(s);
  }

  /* ---------- 席位持仓（中金所前20会员） ---------- */
  var SEATS = window.SEATS_DATA || null;

  function seatFmt(v, sign) {
    if (v == null || !isFinite(v)) return "--";
    var s = (sign && v > 0 ? "+" : "") + Math.round(v).toLocaleString("en-US");
    return s + " 手";
  }

  function seatDiff(arr, n) {
    var tail = (arr || []).filter(function (x) { return x != null; });
    if (tail.length < n + 1) return null;
    return tail[tail.length - 1] - tail[tail.length - 1 - n];
  }

  function seatAll() {
    if (!SEATS) return [];
    var out = [];
    for (var i = 0; i < SEATS.dates.length; i++) {
      var v = 0, ok = false;
      ["IF", "IH", "IC", "IM"].forEach(function (p) {
        var x = (SEATS[p] || [])[i];
        if (x != null) { v += x; ok = true; }
      });
      out.push(ok ? v : null);
    }
    return out;
  }

  function renderSeats() {
    if (!SEATS || !document.getElementById("seats-if")) return;
    var d = SEATS.dates || [];
    var ifa = SEATS.IF || [];
    var all = seatAll();
    var n = d.length;
    var last = n - 1;
    var asof = document.getElementById("seats-asof");
    if (asof) asof.textContent = "截至 " + d[last].slice(4, 6) + "-" + d[last].slice(6) + " · " + n + " 个交易日";

    var vIF = ifa[last];
    var el = document.getElementById("seats-if");
    el.textContent = seatFmt(vIF, true);
    el.className = "v " + (vIF >= 0 ? "up" : "dn");
    var d5 = seatDiff(ifa, 5);
    var e5 = document.getElementById("seats-if5");
    e5.textContent = "5 日 " + (d5 == null ? "--" : seatFmt(d5, true));

    var vAll = all[last];
    var ea = document.getElementById("seats-all");
    ea.textContent = seatFmt(vAll, true);
    ea.className = "v " + (vAll >= 0 ? "up" : "dn");
    var a5 = seatDiff(all, 5);
    document.getElementById("seats-all5").textContent = "5 日 " + (a5 == null ? "--" : seatFmt(a5, true));

    var L = (SEATS.IFL || [])[last], S = (SEATS.IFS || [])[last];
    var ratio = (L != null && S != null && (L + S) > 0) ? (100 * (L - S) / (L + S)) : null;
    var er = document.getElementById("seats-ratio");
    er.textContent = ratio == null ? "--" : (ratio > 0 ? "+" : "") + ratio.toFixed(2) + "%";
    er.className = "v " + (ratio >= 0 ? "up" : "dn");

    drawSeats(ifa, SEATS.hs300 || [], d);
  }

  function drawSeats(net, hs, dates) {
    var el = document.getElementById("chart-seats");
    if (!el || !window.echarts) return;
    var ch = echarts.getInstanceByDom(el) || echarts.init(el, null, { renderer: "canvas" });
    var lab = dates.map(function (x) { x = String(x).replace(/-/g, ""); return x.slice(4, 6) + "-" + x.slice(6); });
    ch.setOption({
      backgroundColor: "transparent",
      grid: { left: 46, right: 52, top: 18, bottom: 26 },
      tooltip: { trigger: "axis", backgroundColor: "rgba(15,20,28,.95)", borderColor: "rgba(255,255,255,.12)", textStyle: { color: "#dfe6f0", fontSize: 11 } },
      xAxis: { type: "category", data: lab, axisLine: { lineStyle: { color: "rgba(255,255,255,.15)" } }, axisLabel: { color: "#8b96a6", fontSize: 10, interval: Math.max(0, Math.floor(lab.length / 6) - 1) } },
      yAxis: [
        { type: "value", name: "", axisLabel: { color: "#8b96a6", fontSize: 10 }, splitLine: { lineStyle: { color: "rgba(255,255,255,.06)" } } },
        { type: "value", scale: true, axisLabel: { color: "#8b96a6", fontSize: 10 }, splitLine: { show: false } }
      ],
      series: [
        {
          name: "IF 净多单", type: "bar", barMaxWidth: 8, color: "#5b8cff",
          itemStyle: { color: function (p) { return p.value >= 0 ? "#ff4d5e" : "#39c28a"; } },
          data: net
        },
        { name: "沪深300", type: "line", yAxisIndex: 1, symbol: "none", smooth: true, lineStyle: { width: 1.4, color: "#e8b44a" }, data: hs }
      ]
    }, true);
  }

  function initSeats() {
    if (!document.body || !document.getElementById("seats-box")) return;
    if (!window.SEATS_DATA) {
      var s = document.createElement("script");
      s.src = "data/seats.js?t=" + Math.floor(Date.now() / 60000);
      s.onload = function () { SEATS = window.SEATS_DATA; renderSeats(); };
      document.body.appendChild(s);
    } else {
      SEATS = window.SEATS_DATA;
      renderSeats();
    }
  }


  /* ---------- 期货基差 / 期限结构 ---------- */
  var BASIS = window.BASIS_DATA || null;

  function basisPct(v) {
    if (v == null || !isFinite(v)) return "--";
    return (v > 0 ? "+" : "") + v.toFixed(2) + "%";
  }

  function basisNum(v) {
    if (v == null || !isFinite(v)) return "--";
    return (v > 0 ? "+" : "") + v.toFixed(2);
  }

  function renderBasis() {
    if (!BASIS || !document.getElementById("basis-near")) return;
    var d = BASIS.dates || [];
    var n = d.length;
    var i = n - 1;
    var asof = document.getElementById("basis-asof");
    if (asof) { var dz = String(d[i]).replace(/-/g, ""); asof.textContent = "截至 " + dz.slice(4, 6) + "-" + dz.slice(6) + " · " + n + " 个交易日"; }

    var nr = BASIS.near_r[i], fr = BASIS.far_r[i];
    var en = document.getElementById("basis-near");
    en.textContent = basisPct(nr);
    en.className = "v " + (nr >= 0 ? "up" : "dn");
    document.getElementById("basis-nearc").textContent = BASIS.near_c[i] || "--";

    var ef = document.getElementById("basis-far");
    ef.textContent = basisPct(fr);
    ef.className = "v " + (fr >= 0 ? "up" : "dn");
    document.getElementById("basis-farc").textContent = BASIS.far_c[i] || "--";

    var nb = BASIS.near_b[i], fb = BASIS.far_b[i];
    var sp = (nb != null && fb != null) ? (fb - nb) : null;
    var es = document.getElementById("basis-spread");
    es.textContent = basisNum(sp);
    es.className = "v " + (sp >= 0 ? "up" : "dn");

    drawBasis(BASIS.near_r, BASIS.far_r, d);
  }

  function drawBasis(near, far, dates) {
    var el = document.getElementById("chart-basis");
    if (!el || !window.echarts) return;
    var ch = echarts.getInstanceByDom(el) || echarts.init(el, null, { renderer: "canvas" });
    var lab = dates.map(function (x) { x = String(x).replace(/-/g, ""); return x.slice(4, 6) + "-" + x.slice(6); });
    ch.setOption({
      backgroundColor: "transparent",
      grid: { left: 42, right: 16, top: 18, bottom: 26 },
      legend: { right: 0, top: 0, itemWidth: 10, itemHeight: 8, textStyle: { color: "#9aa5b5", fontSize: 10 }, data: ["近月", "远月"] },
      tooltip: { trigger: "axis", backgroundColor: "rgba(15,20,28,.95)", borderColor: "rgba(255,255,255,.12)", textStyle: { color: "#dfe6f0", fontSize: 11 }, valueFormatter: function (v) { return v == null ? "--" : v.toFixed(2) + "%"; } },
      xAxis: { type: "category", data: lab, axisLine: { lineStyle: { color: "rgba(255,255,255,.15)" } }, axisLabel: { color: "#8b96a6", fontSize: 10, interval: Math.max(0, Math.floor(lab.length / 6) - 1) } },
      yAxis: { type: "value", axisLabel: { color: "#8b96a6", fontSize: 10, formatter: "{value}%" }, splitLine: { lineStyle: { color: "rgba(255,255,255,.06)" } } },
      series: [
        { name: "近月", type: "line", symbol: "none", smooth: true, data: near, lineStyle: { width: 1.6, color: "#5b8cff" },
          markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: "rgba(255,255,255,.25)", type: "dashed" }, data: [{ yAxis: 0 }] } },
        { name: "远月", type: "line", symbol: "none", smooth: true, data: far, lineStyle: { width: 1.6, color: "#e8b44a" } }
      ]
    }, true);
  }

  function initBasis() {
    if (!document.body || !document.getElementById("basis-box")) return;
    if (!window.BASIS_DATA) {
      var s = document.createElement("script");
      s.src = "data/basis.js?t=" + Math.floor(Date.now() / 60000);
      s.onload = function () { BASIS = window.BASIS_DATA; renderBasis(); };
      document.body.appendChild(s);
    } else {
      BASIS = window.BASIS_DATA;
      renderBasis();
    }
  }


  /* ---------- 风险共振总闸 ---------- */
  var RESON_READY = false;

  function resonLast(arr) {
    for (var i = arr.length - 1; i >= 0; i--) if (arr[i] != null) return arr[i];
    return null;
  }

  function resonZ(arr, n) {
    var vals = arr.filter(function (x) { return x != null && isFinite(x); }).slice(-n);
    if (vals.length < 5) return null;
    var m = vals.reduce(function (a, b) { return a + b; }, 0) / vals.length;
    var sd = Math.sqrt(vals.reduce(function (a, b) { return a + (b - m) * (b - m); }, 0) / vals.length);
    if (!sd) return null;
    return (vals[vals.length - 1] - m) / sd;
  }

  function resonSignals() {
    var out = [];
    var D = window.RADAR_DATA || null;
    if (D && D.days && D.days.length) {
      var d = D.days[D.days.length - 1];
      out.push({ n: "TRIN", v: (d.trin || 0).toFixed(2), dir: d.trin > 1.2 ? -1 : (d.trin < 0.8 ? 1 : 0), w: 1,
                 tip: "家数比 ÷ 金额比" });
      out.push({ n: "MCL", v: Math.round(d.mcl || 0), dir: d.mcl > 200 ? 1 : (d.mcl < -200 ? -1 : 0), w: 2,
                 tip: "家数动能 EMA19−EMA39" });
    }
    var S = window.SECTOR_DATA || null;
    if (S && S.list && S.list.length) {
      var pos = 0, tot = 0;
      S.list.forEach(function (x) { if (x.last != null) { tot++; if (Number(x.last) > 0) pos++; } });
      if (tot) {
        var share = pos / tot * 100;
        out.push({ n: "板块广度", v: Math.round(share) + "% 净流入", dir: share >= 60 ? 1 : (share <= 40 ? -1 : 0), w: 2,
                   tip: "净流入板块占比（全板块加总恒为 0，故看广度）" });
      }
    }
    var F = window.FLOW_DATA || null;
    if (F && F.tiers && F.tiers.main) {
      var mv = resonLast(F.tiers.main);
      if (mv != null) out.push({ n: "大资金", v: (mv > 0 ? "+" : "") + mv.toFixed(0) + " 亿", dir: mv > 0 ? 1 : -1, w: 2,
                                 tip: "超大单+大单当日净流入" });
    }
    var C = window.PCR_DATA || null;
    if (C && C.mkt && C.mkt.cv && C.mkt.pv) {
      var z = resonZ(C.mkt.pv.map(function (p, i) {
        var c = C.mkt.cv[i];
        return (c ? p / c * 100 : null);
      }), 20);
      if (z != null) {
        var dir = z >= 2 ? -1 : (z <= -2 ? 1 : 0);
        out.push({ n: "PCR z", v: (z > 0 ? "+" : "") + z.toFixed(2), dir: dir, w: 2,
                   tip: "认沽/认购 z-score，±2 为情绪突变" });
      }
    }
    var T = window.SEATS_DATA || null;
    if (T && T.IF && T.IF.length) {
      var ifa = T.IF.filter(function (x) { return x != null; });
      if (ifa.length >= 6) {
        var ch = ifa[ifa.length - 1] - ifa[ifa.length - 6];
        out.push({ n: "席位 IF", v: (ch > 0 ? "+" : "") + Math.round(ch) + " 手", dir: ch > 0 ? 1 : -1, w: 2,
                   tip: "前 20 会员净多单 5 日变化" });
      }
    }
    var B = window.BASIS_DATA || null;
    if (B && B.near_r && B.far_r) {
      var nr = resonLast(B.near_r), fr = resonLast(B.far_r);
      if (nr != null && fr != null) {
        out.push({ n: "近远基差", v: nr.toFixed(1) + "% / " + fr.toFixed(1) + "%",
                   dir: (fr < -3 && nr > 0) ? -1 : (fr > 0 && nr > 0 ? 1 : 0), w: 1,
                   tip: "近月 / 远月年化基差" });
      }
    }
    return out;
  }

  function renderReson() {
    var box = document.getElementById("reson-box");
    if (!box) return;
    var sig = resonSignals();
    if (!sig.length) return;
    var wb = 0, wu = 0, wt = 0;
    sig.forEach(function (s) {
      wt += s.w;
      if (s.dir < 0) wb += s.w;
      else if (s.dir > 0) wu += s.w;
    });
    var risk = Math.round(wb / wt * 100);

    var el = document.getElementById("reson-num");
    el.textContent = risk;
    var lamp = document.getElementById("reson-lamp");
    var txt = risk >= 60 ? "风险偏高" : (risk >= 35 ? "多空胶着" : "偏多");
    lamp.textContent = txt;
    box.className = "reson " + (risk >= 60 ? "hot" : (risk >= 35 ? "warm" : "cool"));

    var asof = document.getElementById("reson-asof");
    if (asof) asof.textContent = "综合 " + sig.length + " 项 · 权重 " + wt;

    var list = document.getElementById("reson-list");
    list.innerHTML = sig.map(function (s) {
      var cls = s.dir < 0 ? "dn" : (s.dir > 0 ? "up" : "mid");
      var lab = s.dir < 0 ? "偏空" : (s.dir > 0 ? "偏多" : "中性");
      return '<div class="reson-row"><span class="rn">' + s.n + '</span>' +
             '<span class="rv">' + s.v + '</span>' +
             '<span class="rd ' + cls + '">' + lab + '</span>' +
             '<span class="rt">' + s.tip + '</span></div>';
    }).join("");

    var det = document.getElementById("reson-detail");
    if (det) det.textContent = "空头证据权重 " + wb + " · 多头 " + wu + " · 中性 " + (wt - wb - wu);
  }

  function initReson() {
    if (!document.body || !document.getElementById("reson-box")) return;
    var tries = 0;
    (function poll() {
      tries++;
      var n = resonSignals().length;
      if (n >= 4) { renderReson(); }
      var have = window.RADAR_DATA && window.SECTOR_DATA && window.FLOW_DATA && window.PCR_DATA && window.SEATS_DATA && window.BASIS_DATA;
      if (have || tries > 40) { renderReson(); return; }
      setTimeout(poll, 300);
    })();
  }


  /* ---------- 资金价格（利率） ---------- */
  var RATES = window.RATES_DATA || null;

  function rateLast(arr) {
    for (var i = arr.length - 1; i >= 0; i--) if (arr[i] != null) return arr[i];
    return null;
  }

  function rateAvg(arr, n) {
    var v = arr.filter(function (x) { return x != null; }).slice(-n);
    if (!v.length) return null;
    return v.reduce(function (a, b) { return a + b; }, 0) / v.length;
  }

  function renderRates() {
    if (!RATES || !document.getElementById("rates-gc7")) return;
    var d = RATES.dates || [];
    if (!d.length) return;
    var asof = document.getElementById("rates-asof");
    if (asof) { var dz = String(d[d.length - 1]).replace(/-/g, ""); asof.textContent = "截至 " + dz.slice(4, 6) + "-" + dz.slice(6) + " · " + d.length + " 个交易日"; }

    var g7 = rateLast(RATES.gc7), g1 = rateLast(RATES.gc1);
    document.getElementById("rates-gc7").textContent = g7 == null ? "--" : g7.toFixed(2) + "%";
    var a5 = rateAvg(RATES.gc7, 5);
    document.getElementById("rates-gc7s").textContent = "5 日均 " + (a5 == null ? "--" : a5.toFixed(2) + "%");

    var sp = (g7 != null && g1 != null) ? (g7 - g1) * 100 : null;
    var esp = document.getElementById("rates-sp");
    esp.textContent = sp == null ? "--" : (sp > 0 ? "+" : "") + sp.toFixed(0) + " bp";
    esp.className = "v " + (sp >= 0 ? "up" : "dn");

    var sh = RATES.shibor || {};
    var esh = document.getElementById("rates-sh");
    esh.textContent = (sh.on != null ? sh.on.toFixed(2) : "--") + " / " + (sh.m3 != null ? sh.m3.toFixed(2) : "--");
    var eshd = document.getElementById("rates-shd");
    if (eshd && sh.date) eshd.textContent = sh.date + " · 中国货币网";

    drawRates(RATES.gc1 || [], RATES.gc7 || [], d);
  }

  function drawRates(g1, g7, dates) {
    var el = document.getElementById("chart-rates");
    if (!el || !window.echarts) return;
    var ch = echarts.getInstanceByDom(el) || echarts.init(el, null, { renderer: "canvas" });
    var lab = dates.map(function (x) { x = String(x).replace(/-/g, ""); return x.slice(4, 6) + "-" + x.slice(6); });
    ch.setOption({
      backgroundColor: "transparent",
      grid: { left: 40, right: 16, top: 18, bottom: 26 },
      tooltip: { trigger: "axis", backgroundColor: "rgba(15,20,28,.95)", borderColor: "rgba(255,255,255,.12)", textStyle: { color: "#dfe6f0", fontSize: 11 }, valueFormatter: function (v) { return v == null ? "--" : v.toFixed(2) + "%"; } },
      legend: { top: 0, right: 0, itemWidth: 10, itemHeight: 8, textStyle: { color: "#8b96a6", fontSize: 10 }, data: ["GC001", "GC007"] },
      xAxis: { type: "category", data: lab, axisLine: { lineStyle: { color: "rgba(255,255,255,.15)" } }, axisLabel: { color: "#8b96a6", fontSize: 10, interval: Math.max(0, Math.floor(lab.length / 6) - 1) } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#8b96a6", fontSize: 10, formatter: "{value}%" }, splitLine: { lineStyle: { color: "rgba(255,255,255,.06)" } } },
      series: [
        { name: "GC001", type: "line", symbol: "none", smooth: true, lineStyle: { width: 1.2, color: "#5b8cff" }, data: g1 },
        { name: "GC007", type: "line", symbol: "none", smooth: true, lineStyle: { width: 1.6, color: "#e8b44a" }, data: g7 }
      ]
    }, true);
  }

  function initRates() {
    if (!document.body || !document.getElementById("rates-box")) return;
    if (!window.RATES_DATA) {
      var s = document.createElement("script");
      s.src = "data/rates.js?t=" + Math.floor(Date.now() / 60000);
      s.onload = function () { RATES = window.RATES_DATA; renderRates(); };
      document.body.appendChild(s);
    } else {
      RATES = window.RATES_DATA;
      renderRates();
    }
  }

  function drawTurnover() {
    var T = window.TURNOVER_DATA;
    var c = charts["chart-turn"] || mkChart("chart-turn");
    if (!T || !c || !T.dates || !T.dates.length) return;
    var n = Math.min(RANGE, T.dates.length);
    var st = T.dates.length - n;
    var dates = T.dates.slice(st);
    var tt = T.total.slice(st), ts = T.sh.slice(st), tz = T.sz.slice(st);
    var at = T.amt.total.slice(st), ash = T.amt.sh.slice(st), asz = T.amt.sz.slice(st);

    c.setOption({
      grid: { left: 40, right: 14, top: 26, bottom: 24 },
      legend: {
        top: 0, right: 0, itemWidth: 10, itemHeight: 8, itemGap: 10,
        textStyle: { color: C.txt, fontSize: 9 },
        data: ["总成交额", "上证", "深证"]
      },
      tooltip: {
        trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 },
        formatter: function (ps) {
          var k = ps[0].dataIndex;
          function one(name, pct, amt, col) {
            return '<br/><span style="color:' + col + '">●</span> ' + name + " <b>" +
              (pct === null ? "--" : signed(pct, 2) + "%") + "</b>　" + num(amt, 0) + " 亿";
          }
          return dates[k] +
            one("总成交额", tt[k], at[k], C.blue) +
            one("上证", ts[k], ash[k], C.green) +
            one("深证", tz[k], asz[k], "#a855f7");
        }
      },
      axisPointer: { lineStyle: { color: "rgba(255,255,255,.18)" } },
      xAxis: axisCat(dates),
      yAxis: {
        type: "value", scale: true,
        splitLine: { lineStyle: { color: C.split } },
        axisLabel: { color: C.txt, fontSize: 9, formatter: "{value}%" }
      },
      series: [
        {
          name: "总成交额", type: "line", smooth: true, symbol: "circle", symbolSize: 4,
          lineStyle: { color: C.blue, width: 2 }, itemStyle: { color: C.blue }, data: tt,
          markLine: {
            silent: true, symbol: "none",
            data: [{ yAxis: 0, lineStyle: { color: "rgba(255,255,255,.32)", width: 1 }, label: { show: false } }]
          }
        },
        {
          name: "上证", type: "line", smooth: true, symbol: "none",
          lineStyle: { color: C.green, width: 1.5 }, itemStyle: { color: C.green }, data: ts
        },
        {
          name: "深证", type: "line", smooth: true, symbol: "none",
          lineStyle: { color: "#a855f7", width: 1.5 }, itemStyle: { color: "#a855f7" }, data: tz
        }
      ]
    }, true);
  }

  /* ---------------- 盘中资金斜率 ---------------- */
  var MD = null;

  function mdMins(t) {
    // 折算成「开盘后的交易分钟」，午休（11:30~13:00）不计入，否则斜率会被稀释
    var a = t.split(":");
    var m = parseInt(a[0], 10) * 60 + parseInt(a[1], 10);
    if (m <= 11 * 60 + 30) return m - 570;
    if (m < 13 * 60) return 120;
    return 120 + (m - 780);
  }

  function mdClock(t) {
    var a = String(t).split(":");
    return parseInt(a[0], 10) * 60 + parseInt(a[1], 10);
  }

  function mdPct(v, d) {
    if (v == null || isNaN(v)) return "--";
    return (v > 0 ? "+" : "") + v.toFixed(d == null ? 2 : d);
  }

  function renderMidday() {
    var box = $("midday-box");
    if (!box) return;
    box.hidden = false;
    var dates = (MD && MD.dates) || [];
    var day = dates.length ? dates[dates.length - 1] : null;
    var pts = day ? (MD.days[day] || []) : [];
    if (!pts.length) {
      $("midday-asof").textContent = "还没有快照";
      $("md-kpi").innerHTML = "";
      $("md-rows").innerHTML = "";
      $("md-line").textContent = "";
      $("md-verdict").innerHTML = '<span class="tag">待抓取</span>' +
        "这台电脑在交易时段的 10:02 / 11:02 / 11:32 / 13:32 / 14:32 会自动抓一次快照，" +
        "抓到的第一个点出现在这里；现在这个时间点还没有数据。";
      return;
    }

    var yest = MD.meta && MD.meta.yesterdayAmt;
    var last = pts[pts.length - 1];
    // 家数/资金流只在「完整快照」里有；没有就回退到最近一次带家数的点
    var lastB = null;
    for (var bi = pts.length - 1; bi >= 0; bi--) {
      if (pts[bi].up != null && pts[bi].down != null) { lastB = pts[bi]; break; }
    }
    var ratio = yest ? last.amt / yest : null;
    var exp = expectedShare(mdClock(last.t));
    var volState = ratio == null ? "未知" : (ratio > exp * 1.1 ? "放量" : (ratio < exp * 0.9 ? "缩量" : "正常"));
    var redRate = (lastB && (lastB.up + lastB.down)) ? lastB.up / (lastB.up + lastB.down) : null;
    var idxBig = last.idx && last.idx["沪深300"] ? last.idx["沪深300"].pct : null;
    var idxSmall = last.idx && last.idx["中证1000"] ? last.idx["中证1000"].pct : null;

    $("midday-asof").textContent = day + " · " + pts.length + " 个快照 · " + (last.src || "");

    var kpi = [
      ["量能比", ratio == null ? "--" : ratio.toFixed(2), "(" + (exp * 100).toFixed(0) + "% 常规) " + volState],
      ["红盘率", redRate == null ? "--" : (redRate * 100).toFixed(1) + "%",
        lastB ? (lastB.up + " / " + lastB.down + " · " + lastB.t) : "待完整快照"],
      ["主力净流入", !lastB || lastB.flow == null ? "--" : mdPct(lastB.flow, 1) + " 亿", "板块合计"],
      ["量 TRIN", last.trinv == null ? "--" : last.trinv.toFixed(2), "额 " + (last.trin == null ? "--" : last.trin.toFixed(2))]
    ];
    $("md-kpi").innerHTML = kpi.map(function (k) {
      var cls = /放量|^\+/.test(k[2]) ? "up" : (/(缩量|^-)/.test(k[2]) ? "dn" : "");
      return '<div class="md-k"><span>' + k[0] + '</span><b>' + k[1] + '</b><em>' + k[2] + "</em></div>";
    }).join("");

    var rows = ['<div class="md-row hd"><span>时间</span><span>上证</span><span>涨/跌</span><span>累计成交</span><span>亿/分钟</span></div>'];
    for (var i = 0; i < pts.length; i++) {
      var it = pts[i];
      var per = "";
      if (i > 0) {
        var dm = mdMins(it.t) - mdMins(pts[i - 1].t);
        if (dm > 0) per = ((it.amt - pts[i - 1].amt) / dm).toFixed(1);
      }
      var sp = it.idx && it.idx["上证"] ? it.idx["上证"].pct : null;
      var ud = (it.up == null || it.down == null) ? "—" : it.up + "/" + it.down;
      rows.push('<div class="md-row"><span>' + it.t + "</span>" +
        '<span class="' + (sp > 0 ? "up" : "dn") + '">' + mdPct(sp) + "</span>" +
        "<span>" + ud + "</span>" +
        "<span>" + it.amt.toFixed(0) + " 亿</span>" +
        "<span>" + per + "</span></div>");
    }
    $("md-rows").innerHTML = rows.join("");

    // 斜率：优先比最后两段
    var line = [];
    if (pts.length >= 2) {
      var a = pts[0], b = last;
      var mins = mdMins(b.t) - mdMins(a.t);
      if (mins > 0) {
        line.push(a.t + "→" + b.t + " 平均每分钟 <b>" + ((b.amt - a.amt) / mins).toFixed(1) + "</b> 亿");
      }
      if (pts.length >= 3) {
        var q1 = pts[pts.length - 3], q2 = pts[pts.length - 2], q3 = pts[pts.length - 1];
        var d1 = mdMins(q2.t) - mdMins(q1.t);
        var d2 = mdMins(q3.t) - mdMins(q2.t);
        if (d1 > 0 && d2 > 0) {
          var r1 = (q2.amt - q1.amt) / d1;
          var r2 = (q3.amt - q2.amt) / d2;
          if (r1 > 0) {
            var acc = r2 / r1 - 1;
            line.push("最后一段(" + q2.t + "→" + q3.t + ") 每分钟 " + r2.toFixed(1) + " 亿，比上一段" +
              (acc >= 0 ? "加快 " : "放缓 ") + Math.abs(acc * 100).toFixed(0) + "%");
          }
        }
      }
      if (idxBig != null && idxSmall != null) {
        line.push("权重(300) " + mdPct(idxBig) + "% / 小盘(1000) " + mdPct(idxSmall) + "%",
          idxSmall > idxBig ? "→ 小盘更强（进攻型）" : "→ 权重更强（防守型）");
      }
    }
    $("md-line").innerHTML = line.length ? line.join("；") : "只有一个快照，还看不出斜率。";

    // 结论
    var tag, txt;
    if (redRate == null) {
      tag = "只有分时";
      txt = "今天还没有完整快照（家数、板块主力净流入缺），只能看量能和指数斜率：" +
        "量能比 " + (ratio == null ? "--" : ratio.toFixed(2)) + "，" + volState +
        "；等下一次完整快照落地后再看多空。";
      $("md-verdict").innerHTML = '<span class="tag">' + tag + '</span>' + txt;
      return;
    }
    if (volState === "放量" && redRate != null && redRate > 0.6) {
      tag = "进攻"; txt = "放量 + 普涨，钱是真进来了。下午重点看斜率能不能维持，回踩不破上午低点可以接。";
    } else if (volState === "放量" && redRate != null && redRate < 0.4) {
      tag = "杀跌放量"; txt = "放量下跌，抛压集中释放。别接飞刀，等成交额明显缩下来再看。";
    } else if (volState === "缩量" && redRate != null && redRate > 0.6) {
      tag = "缩量上涨"; txt = "涨得广但没量，多半是超跌反抽。下午冲高容易回落，别追高。";
    } else if (volState === "缩量") {
      tag = "缩量阴跌"; txt = "没量的下跌，杀跌动能有限但也没人接。观望为主。";
    } else if (redRate != null && redRate > 0.7) {
      tag = "量能持平·普涨";
      txt = "红盘率 " + (redRate * 100).toFixed(0) + "% 却只有 " + ratio.toFixed(2) +
        " 倍量能，是存量资金轮动、不是增量进场。下午要盯成交额有没有比上午更陡，没有就得防冲高回落。";
    } else if (redRate != null && redRate < 0.3) {
      tag = "量能持平·普跌";
      txt = "超过七成个股在跌但量能没放大，属于阴跌磨人型。下午看有没有放量杀出恐慌盘，那才是转机。";
    } else {
      tag = "中性"; txt = "量能正常、涨跌参差，等下午 14:30 那一次快照确认方向。";
    }
    $("md-verdict").innerHTML = '<span class="tag">' + tag + '</span>' + txt;
  }

  function expectedShare(m) {
    var C = [[570, 0], [600, 0.22], [630, 0.33], [660, 0.40], [690, 0.45],
             [810, 0.62], [840, 0.72], [870, 0.82], [900, 1.0]];
    for (var i = 1; i < C.length; i++) {
      if (m <= C[i][0]) {
        var a = C[i - 1], b = C[i];
        return b[0] === a[0] ? b[1] : a[1] + (b[1] - a[1]) * (m - a[0]) / (b[0] - a[0]);
      }
    }
    return 1.0;
  }

  function initMidday() {
    loadScript("data/midday.js?t=" + Math.floor(Date.now() / 60000), function () {
      MD = window.MIDDAY || null;
      renderMidday();
    });
  }

  function drawAll() {
    if (!DATA || !DATA.days || !DATA.days.length) return;
    var all = DATA.days;
    var slice = all.slice(Math.max(0, all.length - RANGE));
    drawMain(slice);
    drawTrin(slice);
    drawMcl(slice);
    drawTurnover();
    if (SEC) renderSector();
    if (PCR) renderPCR();
    if (SEATS) renderSeats();
    if (BASIS) renderBasis();
    if (document.getElementById('reson-box')) setTimeout(renderReson, 1200);
    if (RATES) renderRates();
    if (FLOW) renderFlow();
  }

  /* ---------------- 表格 ---------------- */
  function renderTable(days) {
    var rows = days.slice(-12).reverse();
    var tb = $("tbl").querySelector("tbody");
    tb.innerHTML = rows.map(function (d) {
      return "<tr>" +
        "<td>" + d.date + "</td>" +
        "<td class='" + (d.up >= d.down ? "up" : "dn") + "'>" + d.up + "/" + d.down + "</td>" +
        "<td>" + num(d.redRate, 1) + "%</td>" +
        "<td class='" + (d.trin >= 1.2 ? "up" : (d.trin < 0.8 ? "dn" : "")) + "'>" + num(d.trin, 2) + "</td>" +
        "<td class='" + (d.mcl >= 0 ? "up" : "dn") + "'>" + num(d.mcl, 1) + "</td>" +
        "</tr>";
    }).join("");
  }

  /* ---------------- 交互 ---------------- */
  function bind() {
    var tabs = $("range-tabs");
    if (tabs) {
      tabs.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b) return;
        Array.prototype.forEach.call(tabs.children, function (x) { x.classList.remove("on"); });
        b.classList.add("on");
        RANGE = parseInt(b.getAttribute("data-n"), 10) || 40;
        drawAll();
      });
    }
    $("toggle-tbl").addEventListener("click", function () {
      var w = $("tbl-wrap");
      w.hidden = !w.hidden;
      this.textContent = w.hidden ? "展开" : "收起";
    });
    $("refresh").addEventListener("click", function () {
      var btn = this;
      btn.classList.add("spin");
      // 带随机参数重载：HTML、JS、数据全部重新下载，等于一次「清缓存刷新」
      var hardReload = function () {
        location.replace(location.pathname + "?r=" + Date.now());
      };
      var guard = setTimeout(hardReload, 2500); // 接口卡住时的兜底
      fetch("api/refresh", { method: "POST" })
        .then(function (r) { if (!r.ok) throw new Error("no api"); return r.json(); })
        .then(function (j) {
          clearTimeout(guard);
          toast("已更新：" + (j.date || "") + " 涨" + j.up + " 跌" + j.down, 900);
          setTimeout(hardReload, 800);
        })
        .catch(function () {
          clearTimeout(guard);
          toast("正在重新加载最新数据…", 600);
          setTimeout(hardReload, 300);
        })
        .then(function () { btn.classList.remove("spin"); });
    });
    window.addEventListener("resize", function () {
      Object.keys(charts).forEach(function (k) { charts[k] && charts[k].resize(); });
    });
  }

  /* ---------- ETF 份额变化 + 加仓指数 ---------- */
  var SHARE = null;
  var SHARE_CODE = null;

  function sharePick(code) {
    if (!SHARE || !SHARE.codes) return null;
    for (var i = 0; i < SHARE.codes.length; i++) {
      if (SHARE.codes[i].c === code) return SHARE.codes[i];
    }
    return SHARE.codes[0];
  }

  function shareSum(arr, n) {
    var t = 0, got = 0;
    for (var i = Math.max(0, arr.length - n); i < arr.length; i++) {
      if (arr[i] != null) { t += arr[i]; got += 1; }
    }
    return got ? t : null;
  }

  function shareRank(arr, v) {
    var seg = arr.filter(function (x) { return x != null; });
    if (seg.length < 20 || v == null) return null;
    var lo = Math.min.apply(null, seg), hi = Math.max.apply(null, seg);
    if (hi - lo < 1e-9) return 50;
    return 100 * (v - lo) / (hi - lo);
  }

  function renderShareTabs() {
    var host = $("share-tabs");
    if (!host || !SHARE) return;
    host.innerHTML = SHARE.codes.map(function (it) {
      return '<button class="share-tab' + (it.c === SHARE_CODE ? " on" : "") + '" data-code="' + it.c + '">' +
        esc(it.n) + "</button>";
    }).join("");
  }

  function renderShare() {
    if (!SHARE || !SHARE.codes || !SHARE.codes.length) return;
    var it = sharePick(SHARE_CODE);
    if (!it) return;
    var n = SHARE.dates.length - 1;
    var vol = it.vol[n], chg = it.chg[n], idx = it.idx[n];

    $("share-asof").textContent = "截至 " + SHARE.meta.asOf.slice(5) + " · " + it.n + " · " +
      SHARE.dates.length + " 日 · 份额 T+1 发布";

    var ev = $("share-vol");
    ev.textContent = vol == null ? "–" : vol.toFixed(1);
    $("share-volt").textContent = "亿份";

    var ec = $("share-chg");
    ec.textContent = chg == null ? "–" : (chg >= 0 ? "+" : "") + chg.toFixed(2);
    ec.className = chg == null ? "" : (chg >= 0 ? "up" : "dn");
    var d5 = shareSum(it.chg, 5);
    $("share-chgt").textContent = d5 == null ? "5 日 –" : "5 日 " + (d5 >= 0 ? "+" : "") + d5.toFixed(1) + " 亿份";

    var ei = $("share-idx");
    ei.textContent = idx == null ? "–" : idx.toFixed(1);
    ei.className = idx == null ? "" : (idx >= 50 ? "up" : "dn");
    $("share-idxt").textContent = idx == null ? "样本不足" :
      "一年 " + Math.round(idx) + "% 位置";

    // 一句话解读
    var words = [];
    if (idx != null) {
      if (idx >= 75) words.push("<b>份额处在一年高位</b>（" + Math.round(idx) + "%）：接近这一年最多的时候");
      else if (idx <= 25) words.push("<b>份额处在一年低位</b>（" + Math.round(idx) + "%）：接近这一年最少的时候");
      else words.push("份额在一年区间的 " + Math.round(idx) + "% 位置");
      var prev5 = it.idx[Math.max(0, n - 5)];
      if (prev5 != null) {
        var dl = idx - prev5;
        if (Math.abs(dl) >= 3) words.push(dl > 0 ? "近 5 日往上抬 " + dl.toFixed(1) + "，在申购" : "近 5 日往下掉 " + Math.abs(dl).toFixed(1) + "，在赎回");
        else words.push("近 5 日基本走平，资金没明确方向");
      }
    }
    if (d5 != null) {
      words.push(d5 >= 0 ? "近 5 日累计申购 <b>+" + d5.toFixed(1) + " 亿份</b>" : "近 5 日累计赎回 <b>" + d5.toFixed(1) + " 亿份</b>");
    }
    $("share-read").innerHTML = words.join("；") + "。";

    drawShareChart(it);
  }

  function drawShareChart(it) {
    // 这张卡固定看整段历史（约一年）：加仓指数本来就是一年的分位，跟着 20/40/90 拐没有意义
    var off = Math.max(0, SHARE.dates.length - 250);
    var allDates = SHARE.dates.slice(off);
    var shortDates = allDates.map(function (d) { return d.slice(5); });
    var chg = it.chg.slice(off);
    var idx = it.idx.slice(off).map(function (v) { return v == null ? null : +v.toFixed(2); });

    var labelStep = Math.max(0, Math.floor(allDates.length / 5) - 1);

    // 1) 份额变化：细柱，正红负蓝
    var c1 = charts["chart-share-chg"] || mkChart("chart-share-chg");
    if (c1) {
      var bars = chg.map(function (v, i) {
        return {
          value: v,
          itemStyle: { color: v == null ? "#5b6674" : (v >= 0 ? "#e0453a" : "#3f6fd8") }
        };
      });
      c1.setOption({
        grid: { left: 44, right: 14, top: 14, bottom: 24 },
        tooltip: {
          trigger: "axis",
          backgroundColor: "rgba(255,255,255,.97)", borderColor: "#dfe4ea",
          textStyle: { color: "#1f2630", fontSize: 11 },
          formatter: function (ps) {
            var p = ps[0], d = allDates[p.dataIndex] || "";
            if (p.value == null) return d + "<br/>份额变化 –";
            return d + "<br/>份额变化 " + (p.value >= 0 ? "+" : "") + (+p.value).toFixed(2) + " 亿份";
          }
        },
        xAxis: {
          type: "category", data: shortDates, boundaryGap: true,
          axisLine: { lineStyle: { color: "rgba(255,255,255,.14)" } },
          axisTick: { show: false },
          axisLabel: { color: "#8b98a8", fontSize: 9, interval: labelStep }
        },
        yAxis: {
          type: "value", splitNumber: 3,
          axisLine: { show: false }, axisTick: { show: false },
          axisLabel: { color: "#8b98a8", fontSize: 9 },
          splitLine: { lineStyle: { color: "rgba(255,255,255,.07)" } }
        },
        series: [{
          type: "bar", data: bars, barMaxWidth: 4,
          markLine: {
            silent: true, symbol: "none",
            lineStyle: { color: "rgba(255,255,255,.28)", width: 1, type: "solid" },
            label: { show: false }, data: [{ yAxis: 0 }]
          }
        }]
      }, true);
    }

    // 2) 加仓指数：单线 + 渐变面积
    var c2 = charts["chart-share-idx"] || mkChart("chart-share-idx");
    if (c2) {
      c2.setOption({
        grid: { left: 44, right: 14, top: 14, bottom: 24 },
        tooltip: {
          trigger: "axis",
          backgroundColor: "rgba(255,255,255,.97)", borderColor: "#dfe4ea",
          textStyle: { color: "#1f2630", fontSize: 11 },
          formatter: function (ps) {
            var p = ps[0], i = p.dataIndex, d = allDates[i] || "";
            if (p.value == null) return d + "<br/>加仓指数 –";
            var prev = i > 0 ? idx[i - 1] : null;
            var s = d + "<br/>加仓指数 " + (+p.value).toFixed(2);
            if (prev != null) {
              var dl = p.value - prev;
              s += "<br/>较前日 " + (dl >= 0 ? "+" : "") + dl.toFixed(2);
            }
            return s;
          }
        },
        xAxis: {
          type: "category", data: shortDates, boundaryGap: false,
          axisLine: { lineStyle: { color: "rgba(255,255,255,.14)" } },
          axisTick: { show: false },
          axisLabel: { color: "#8b98a8", fontSize: 9, interval: labelStep }
        },
        yAxis: {
          type: "value", min: 0, max: 100, splitNumber: 3,
          axisLine: { show: false }, axisTick: { show: false },
          axisLabel: { color: "#8b98a8", fontSize: 9 },
          splitLine: { lineStyle: { color: "rgba(255,255,255,.07)" } }
        },
        series: [{
          type: "line", data: idx, smooth: 0.15, symbol: "none", connectNulls: true,
          lineStyle: { color: "#e09b3d", width: 1.8 },
          areaStyle: {
            color: {
              type: "linear", x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: "rgba(224,155,61,.30)" },
                { offset: 1, color: "rgba(224,155,61,.02)" }
              ]
            }
          }
        }]
      }, true);
    }
  }

  function initShare() {
    loadScript("data/etf_share.js?t=" + Math.floor(Date.now() / 60000), function () {
      if (!window.ETF_SHARE || !window.ETF_SHARE.codes || !window.ETF_SHARE.codes.length) return;
      SHARE = window.ETF_SHARE;
      var box = $("share-box");
      if (box) box.hidden = false;
      SHARE_CODE = SHARE.codes[0].c;
      renderShareTabs();
      renderShare();
      var host = $("share-tabs");
      if (host) {
        host.addEventListener("click", function (e) {
          var b = e.target.closest ? e.target.closest(".share-tab") : null;
          if (!b) return;
          SHARE_CODE = b.getAttribute("data-code");
          renderShareTabs();
          renderShare();
        });
      }
    });
  }


  // ---------------- 宽基量能分层 ----------------
  function initSplit() {
    var box = $("split-box");
    if (!box) return;
    loadScript("data/split.js?t=" + Math.floor(Date.now() / 60000), function () {
      var S = window.SPLIT_DATA;
      if (!S || !S.list || !S.list.length) return;
      var G = S.meta.groups || {};
      var tagCls = { total: "tag-total", big: "tag-big", mid: "tag-mid", small: "tag-small", growth: "tag-growth" };
      var maxAbs = 1;
      S.list.forEach(function (it) { maxAbs = Math.max(maxAbs, Math.abs(it.volp || 0)); });

      function avgOf(g, key) {
        var xs = S.list.filter(function (it) { return it.g === g && typeof it[key] === "number"; });
        if (!xs.length) return null;
        return xs.reduce(function (a, b) { return a + b[key]; }, 0) / xs.length;
      }
      var bigV = avgOf("big", "volp"), smallV = avgOf("small", "volp");
      var bigC = avgOf("big", "chg"), smallC = avgOf("small", "chg");
      var sumTxt = "";
      if (bigV != null && smallV != null) {
        var bigWord = bigV >= 0 ? "放量" : "缩量";
        var smallWord = smallV >= 0 ? "放量" : "缩量";
        sumTxt = "<b>大盘权重</b>平均" + bigWord + " " + Math.abs(bigV).toFixed(1) + "%" +
          (bigC == null ? "" : "（" + (bigC >= 0 ? "涨 " : "跌 ") + Math.abs(bigC).toFixed(2) + "%）") + "，" +
          " <b>小盘</b>平均" + smallWord + " " + Math.abs(smallV).toFixed(1) + "%" +
          (smallC == null ? "" : "（" + (smallC >= 0 ? "涨 " : "跌 ") + Math.abs(smallC).toFixed(2) + "%）") + "。";
        var bigDown = bigC != null && bigC < 0, smallDown = smallC != null && smallC < 0;
        if (bigV > 0 && smallV > 0 && bigDown && smallDown) sumTxt += "两头都是<b>放量下跌</b>，资金在外逃、抛压集中释放。";
        else if (bigV > 0 && smallV > 0) sumTxt += "放量上行，属于增量资金进场。";
        else if (bigV < 0 && smallV < 0 && bigDown && smallDown) sumTxt += "缩量下跌，抛压不大但也看不到承接。";
        else if (bigV < 0 && smallV > 0) sumTxt += "权重缩量、小盘放量 —— 典型的小盘超跌反弹结构。";
        else if (bigV > 0 && smallV < 0) sumTxt += "资金从小盘往权重回流。";
        else sumTxt += "两头都在缩量，缺少增量资金。";
      }
      $("split-sum").innerHTML = sumTxt;
      $("split-asof").textContent = "截至 " + (S.meta.asOf || "").slice(5) + " · 成交量单位 亿手";

      $("split-list").innerHTML = S.list.map(function (it) {
        var w = Math.min(50, Math.max(2, Math.abs(it.volp || 0) / maxAbs * 50));
        var up = (it.volp || 0) >= 0;
        var chgUp = (it.chg || 0) >= 0;
        var gt = G[it.g] || "";
        var tc = tagCls[it.g] || "tag-total";
        return '<div class="split-row">' +
          '<span class="split-name"><span class="nm">' + esc(it.n) + '</span>' +
          '<i class="tag ' + tc + '">' + esc(gt) + '</i></span>' +
          '<span class="split-chg ' + (chgUp ? "up" : "dn") + '">' + (it.chg > 0 ? "+" : "") + it.chg + "%</span>" +
          '<span class="split-track"><i class="' + (chgUp ? "up" : "dn") + '" style="' +
          (up ? "left:50%;width:" + w + "%" : "right:50%;left:auto;width:" + w + "%") + '"></i></span>' +
          '<span class="split-amt ' + (chgUp ? "up" : "dn") + '"><b>' + (it.volp > 0 ? "+" : "−") +
          Math.abs(it.volp) + "%</b><em>" + it.vol.toFixed(2) + "亿手</em></span>" +
          '</div>';
      }).join("");
      box.hidden = false;
    });
  }


  // ================= 板块（同花顺口径） =================
  var THS = { d: null, idx: null, kind: "ind", sort: "net", code: null };

  function fmtMD(v) {
    v = String(v || "");
    return v.length === 8 ? v.slice(4, 6) + "-" + v.slice(6, 8) : v;
  }

  function thsDay() { return (THS.d && THS.d.meta && THS.d.meta.asOf) || ""; }
  function thsNet(it, d) { var v = (it.net || {})[d]; return typeof v === "number" ? v : null; }
  function thsAmt(it, d) { var v = (it.amt || {})[d]; return typeof v === "number" ? v : null; }
  function thsPct(it, d) {
    var n = thsNet(it, d), a = thsAmt(it, d);
    return (n !== null && a) ? n / a * 100 : null;
  }
  function thsSumN(it, d, n) {
    var ds = (THS.d && THS.d.dates) || [], i = ds.indexOf(d), sum = 0, c = 0;
    for (var k = Math.max(0, i - n + 1); k <= i && k >= 0; k++) {
      var v = thsNet(it, ds[k]);
      if (v !== null) { sum += v; c++; }
    }
    return c ? sum : null;
  }
  function thsFind(code) {
    var l = (THS.d && THS.d.list) || [];
    for (var i = 0; i < l.length; i++) { if (l[i].c === code || l[i].n === code) return l[i]; }
    return null;
  }
  function thsKindOf(it) { return it.k === "概念" ? "con" : "ind"; }

  function thsRow(it, rank, maxAbs) {
    var d = thsDay(), v = thsNet(it, d), p = thsPct(it, d), chg = (it.chg || {})[d];
    var key = THS.sort === "pct" ? (p || 0) : (THS.sort === "d5" ? (thsSumN(it, d, 5) || 0) : (v || 0));
    var w = Math.min(100, Math.round(Math.abs(key) / (maxAbs || 1) * 100));
    var chgTxt = (chg === null || chg === undefined) ? "" :
      '<em class="' + (chg >= 0 ? "up" : "dn") + '">' + (chg >= 0 ? "+" : "") + chg.toFixed(1) + "%</em>";
    var tag = THS.kind === "all"
      ? '<i class="heat-kind' + (thsKindOf(it) === "con" ? " con" : "") + '">' + (it.k === "概念" ? "概" : "行") + "</i>"
      : "";
    var main = THS.sort === "pct" ? (p === null ? "--" : (p >= 0 ? "+" : "") + p.toFixed(2)) :
      (THS.sort === "d5" ? (function () { var s5 = thsSumN(it, d, 5); return s5 === null ? "--" : (s5 >= 0 ? "+" : "") + s5.toFixed(0); })() :
        (v === null ? "--" : (v >= 0 ? "+" : "") + v.toFixed(1)));
    var side = THS.sort === "pct" ? (v === null ? "--" : (v >= 0 ? "+" : "") + v.toFixed(0)) :
      (p === null ? "--" : (p >= 0 ? "+" : "") + p.toFixed(2));
    return '<div class="heat-row' + (it.c === THS.code ? " on" : "") + '" data-code="' + (it.c || it.n) + '">' +
      '<span class="heat-rank">' + rank + "</span>" +
      '<span class="heat-name">' + esc(it.n) + tag + chgTxt + "</span>" +
      '<span class="heat-flow ' + (key >= 0 ? "up" : "dn") + '">' + main + "</span>" +
      '<span class="heat-r ' + (key >= 0 ? "up" : "dn") + '">' + side + "</span>" +
      '<i class="heat-bar' + (key < 0 ? " dn" : "") + '" style="width:' + w + '%"></i>' +
      "</div>";
  }

  function thsItems() {
    var l = (THS.d && THS.d.list) || [], d = thsDay();
    return l.filter(function (it) {
      if (THS.kind !== "all" && thsKindOf(it) !== THS.kind) return false;
      return thsNet(it, d) !== null;
    }).slice().sort(function (a, b) {
      var ka, kb;
      if (THS.sort === "pct") { ka = thsPct(a, d) || -1e9; kb = thsPct(b, d) || -1e9; }
      else if (THS.sort === "d5") { ka = thsSumN(a, d, 5) || -1e9; kb = thsSumN(b, d, 5) || -1e9; }
      else { ka = thsNet(a, d) || -1e9; kb = thsNet(b, d) || -1e9; }
      return kb - ka;
    });
  }

  function thsRenderList() {
    var box = $("ths-list");
    if (!box || !THS.d) return;
    var items = thsItems(), d = thsDay();
    var maxAbs = 1;
    items.forEach(function (it) {
      var k = THS.sort === "pct" ? Math.abs(thsPct(it, d) || 0)
        : (THS.sort === "d5" ? Math.abs(thsSumN(it, d, 5) || 0) : Math.abs(thsNet(it, d) || 0));
      if (k > maxAbs) maxAbs = k;
    });
    box.innerHTML = items.map(function (it, i) { return thsRow(it, i + 1, maxAbs); }).join("");
    var asof = $("ths-asof");
    if (asof) {
      asof.textContent = d + " · " + (THS.d.meta.count || items.length) + " 个板块 · 已累积 " +
        ((THS.d.dates || []).length) + " 天";
    }
  }

  function thsPlaceholder(id, text) {
    var host = $(id);
    if (!host) return;
    var c = charts[id] || (charts[id] = echarts.init(host));
    c.clear();
    c.setOption({
      graphic: { type: "text", left: "center", top: "middle", style: { text: text, fill: "#7f8b98", fontSize: 11 } }
    });
  }

  function thsDrawCmp(it) {
    var host = $("chart-ths-cmp");
    if (!host || !THS.idx) return;
    var idx = THS.idx, dates = idx.dates, sh = idx.sh;
    var want = it.ic || it.c;
    var row = (idx.list || []).filter(function (x) { return x.c === want; })[0];
    if (!row) { thsPlaceholder("chart-ths-cmp", "该板块没有指数序列，换一个试试"); return; }
    var c = charts["chart-ths-cmp"] || (charts["chart-ths-cmp"] = echarts.init(host));
    var b = row ? row.close.slice() : null;
    var off = Math.max(0, dates.length - 90);
    var xs = dates.slice(off), shv = sh.slice(off);
    var series = [{
      name: "上证", type: "line", data: shv.map(function (v) { return +(v / shv[0] * 100).toFixed(2); }),
      lineStyle: { width: 1, type: "dashed", color: "#8d99a6" }, itemStyle: { color: "#8d99a6" },
      symbol: "none", itemStyle: { color: "#8d99a6" }
    }];
    if (b) {
      var bb = b.slice(off);
      series.unshift({
        name: it.n, type: "line", data: bb.map(function (v) { return +(v / bb[0] * 100).toFixed(2); }),
        lineStyle: { width: 1.6, color: "#4f8bf0" }, itemStyle: { color: "#4f8bf0" }, symbol: "none",
        areaStyle: { color: "rgba(79,139,240,.10)" }
      });
    }
    c.setOption({
      animationDuration: 300,
      grid: { left: 44, right: 46, top: 28, bottom: 24 },
      legend: { top: 0, right: 6, textStyle: { color: "#9aa7b4", fontSize: 10 }, itemWidth: 14, itemHeight: 8 },
      tooltip: { trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 } },
      xAxis: { type: "category", data: xs, axisLabel: { color: "#7f8b98", fontSize: 9, formatter: fmtMD }, axisLine: { lineStyle: { color: "#2a3542" } } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#7f8b98", fontSize: 9 }, splitLine: { lineStyle: { color: "rgba(255,255,255,.05)" } } },
      series: series
    }, true);
  }

  function thsDrawCumx(it) {
    var host = $("chart-ths-cumx");
    if (!host || !THS.idx) return;
    var idx = THS.idx, dates = idx.dates, sh = idx.sh;
    var want2 = it.ic || it.c;
    var row = (idx.list || []).filter(function (x) { return x.c === want2; })[0];
    if (!row) { thsPlaceholder("chart-ths-cumx", "该板块没有指数序列，换一个试试"); return; }
    var c = charts["chart-ths-cumx"] || (charts["chart-ths-cumx"] = echarts.init(host));
    var off = Math.max(0, dates.length - 90);
    var xs = dates.slice(off);
    var cum = [], ma = [];
    if (row) {
      for (var i = off; i < dates.length; i++) {
        cum.push(+((row.close[i] / row.close[off]) / (sh[i] / sh[off]) * 100 - 100).toFixed(2));
      }
      for (var j = 0; j < cum.length; j++) {
        var seg = cum.slice(Math.max(0, j - 4), j + 1);
        ma.push(+(seg.reduce(function (a, b) { return a + b; }, 0) / seg.length).toFixed(2));
      }
    }
    c.setOption({
      animationDuration: 300,
      grid: { left: 44, right: 44, top: 16, bottom: 24 },
      tooltip: { trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 } },
      xAxis: { type: "category", data: xs, axisLabel: { color: "#7f8b98", fontSize: 9, formatter: fmtMD }, axisLine: { lineStyle: { color: "#2a3542" } } },
      yAxis: [{ type: "value", axisLabel: { color: "#7f8b98", fontSize: 9, formatter: "{value}%" }, splitLine: { lineStyle: { color: "rgba(255,255,255,.05)" } } },
              { type: "value", show: false }],
      series: row ? [
        { name: "累计超额", type: "line", data: cum, symbol: "none", lineStyle: { width: 1.4, color: "#f2c14e" },
          itemStyle: { color: "#f2c14e" }, areaStyle: { color: "rgba(242,193,78,.10)" },
          markLine: { silent: true, symbol: "none", lineStyle: { color: "rgba(255,255,255,.25)", type: "dashed" }, data: [{ yAxis: 0 }], label: { show: false } } },
        { name: "5 日均", type: "line", yAxisIndex: 1, data: ma, symbol: "none", lineStyle: { width: 1, color: "#4f8bf0" }, itemStyle: { color: "#4f8bf0" } }
      ] : []
    }, true);
  }

  function thsDrawDaily(it) {
    var host = $("chart-ths-daily");
    if (!host || !THS.d) return;
    var dates = THS.d.dates || [];
    if (dates.length < 2) {
      thsPlaceholder("chart-ths-daily", "从 12-11 起每天记一笔，攒够 2 个交易日就能画出柱子");
      return;
    }
    var c = charts["chart-ths-daily"] || (charts["chart-ths-daily"] = echarts.init(host));
    var nets = dates.map(function (d) { return thsNet(it, d); });
    var ma = [];
    var acc = [];
    nets.forEach(function (v) {
      acc.push(v);
      if (v === null) { ma.push(null); return; }
      var seg = acc.slice(-5).filter(function (x) { return x !== null; });
      ma.push(+(seg.reduce(function (a, b) { return a + b; }, 0) / seg.length).toFixed(2));
    });
    var off = Math.max(0, dates.length - 60);
    c.setOption({
      animationDuration: 300,
      grid: { left: 46, right: 16, top: 16, bottom: 24 },
      tooltip: { trigger: "axis", backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 },
        formatter: function (ps) {
          var p = ps[0];
          var v = p.value;
          return p.axisValue + "<br/>" + it.n + " 净额 " + (v > 0 ? "+" : "") + v + " 亿";
        } },
      xAxis: { type: "category", data: dates.slice(off), axisLabel: { color: "#7f8b98", fontSize: 9, formatter: fmtMD }, axisLine: { lineStyle: { color: "#2a3542" } } },
      yAxis: { type: "value", axisLabel: { color: "#7f8b98", fontSize: 9 }, splitLine: { lineStyle: { color: "rgba(255,255,255,.05)" } } },
      series: [
        { name: "净额", type: "bar", data: nets.slice(off).map(function (v) {
            return { value: v, itemStyle: { color: v >= 0 ? "#e5484d" : "#2fb37b" } }; }),
          barMaxWidth: 14,
          markLine: { silent: true, symbol: "none", lineStyle: { color: "rgba(255,255,255,.30)" },
            data: [{ yAxis: 0 }], label: { show: false } } },
        { name: "5 日均", type: "line", data: ma.slice(off), symbol: "none", smooth: true,
          lineStyle: { width: 1.2, color: "#f2c14e" }, itemStyle: { color: "#f2c14e" } }
      ]
    }, true);
  }

  function thsDrawNet() {
    var host = $("chart-ths-net");
    if (!host || !THS.d) return;
    var d = thsDay();
    var rows = (THS.d.list || []).filter(function (it) { return thsNet(it, d) !== null; })
      .slice().sort(function (a, b) { return thsNet(b, d) - thsNet(a, d); });
    var tin = rows.slice(0, 10), tout = rows.slice(-10);
    var cats = tout.concat(tin.slice().reverse());
    var vals = cats.map(function (it) { return thsNet(it, d); });
    var c = charts["chart-ths-net"] || (charts["chart-ths-net"] = echarts.init(host));
    c.setOption({
      animationDuration: 300,
      grid: { left: 92, right: 52, top: 12, bottom: 26 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" },
        backgroundColor: "rgba(18,24,32,.96)", borderColor: "#2a3542",
        textStyle: { color: "#e8eef6", fontSize: 11 },
        formatter: function (ps) {
          var p = ps[0], it = cats[p.dataIndex];
          var chg = (it.chg || {})[d];
          return esc(it.n) + "（" + (it.k || "") + "）<br/>净额 " + (p.value >= 0 ? "+" : "") + Number(p.value).toFixed(1) + " 亿" +
            (chg === null || chg === undefined ? "" : "<br/>涨跌 " + (chg >= 0 ? "+" : "") + chg.toFixed(1) + "%");
        } },
      xAxis: { type: "value", axisLabel: { color: "#7f8b98", fontSize: 9 }, splitLine: { lineStyle: { color: "rgba(255,255,255,.05)" } } },
      yAxis: { type: "category", data: cats.map(function (it) { return it.n; }),
        axisLabel: { color: "#c8d2dd", fontSize: 10 }, axisLine: { show: false }, axisTick: { show: false } },
      series: [{
        type: "bar", barWidth: "62%", data: vals.map(function (v) {
          return { value: v, itemStyle: { color: v >= 0 ? "#e5484d" : "#2fbf71", borderRadius: 3 } };
        }),
        label: { show: true, position: "right", color: "#9aa7b4", fontSize: 9,
          formatter: function (p) { return (p.value >= 0 ? "+" : "") + Number(p.value).toFixed(0); } }
      }]
    }, true);
  }

  function thsRenderDetail() {
    var d = thsDay();
    var it = thsFind(THS.code) || thsItems()[0];
    if (!it) return;
    THS.code = it.c || it.n;
    var net = thsNet(it, d), pct = thsPct(it, d), mkt = (THS.d.meta && THS.d.meta.mktPct);
    var r = (pct !== null && mkt !== null && mkt !== undefined) ? pct - mkt : null;
    var s5 = thsSumN(it, d, 5);
    var chg = (it.chg || {})[d];
    var bits = [];
    bits.push("<b>" + esc(it.n) + "</b>（" + (it.k || "") + (chg === null || chg === undefined ? "" : "，" + (chg >= 0 ? "+" : "") + chg.toFixed(2) + "%") + "）");
    if (net !== null) bits.push("最新 " + d + "：净额 <b>" + signed(net, 1) + " 亿</b>");
    if (pct !== null) bits.push("净占比 " + signed(pct, 2) + "%");
    if (r !== null) bits.push("大盘净占比 " + signed(mkt, 2) + "%，<b>相对 R " + signed(r, 2) + "pp</b>");
    if (s5 !== null) bits.push("近 5 日累计 " + signed(s5, 0) + " 亿");
    bits.push(direction(r, net));
    $("ths-brief").innerHTML = bits.join("，") + "。";
    thsDrawCmp(it);
    thsDrawCumx(it);
    thsDrawDaily(it);
    thsDrawNet();
  }

  function direction(r, net) {
    if (r === null) return "数据不足";
    if (r > 1) return "资金强于大盘，留意持续性";
    if (r < -1) return "资金弱于大盘，反弹优先看别的";
    return "资金与大盘基本同步" + (net !== null && net > 0 ? "（都在进）" : "（都在出）");
  }

  function thsBind() {
    var kind = $("ths-kind");
    if (kind) {
      kind.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b) return;
        THS.kind = b.getAttribute("data-k");
        [].forEach.call(kind.querySelectorAll("button"), function (x) { x.classList.toggle("on", x === b); });
        thsRenderList();
      });
    }
    var sort = $("ths-sort");
    if (sort) {
      sort.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b) return;
        THS.sort = b.getAttribute("data-k");
        [].forEach.call(sort.querySelectorAll("button"), function (x) { x.classList.toggle("on", x === b); });
        thsRenderList();
      });
    }
    var list = $("ths-list");
    if (list) {
      list.addEventListener("click", function (e) {
        var row = e.target.closest(".heat-row");
        if (!row) return;
        THS.code = row.getAttribute("data-code");
        thsRenderList();
        thsRenderDetail();
      });
    }
    var box = $("ths-search");
    if (box) {
      var timer = null, hits = $("ths-hits");
      box.addEventListener("input", function () {
        clearTimeout(timer);
        var q = box.value.trim();
        if (!q) { hits.hidden = true; hits.innerHTML = ""; return; }
        timer = setTimeout(function () {
          var d = thsDay(), found = (THS.d.list || []).filter(function (it) {
            return it.n.indexOf(q) >= 0;
          }).slice(0, 8);
          if (!found.length) { hits.hidden = false; hits.innerHTML = '<span class="hint">没找到「' + esc(q) + '」</span>'; return; }
          hits.hidden = false;
          hits.innerHTML = found.map(function (it) {
            var v = thsNet(it, d);
            return '<button class="sec-hit" data-code="' + (it.c || it.n) + '">' + esc(it.n) +
              '<em class="' + (v >= 0 ? "up" : "dn") + '">' + (v === null ? "--" : signed(v, 0) + " 亿") + "</em></button>";
          }).join("");
        }, 120);
      });
      hits.addEventListener("click", function (e) {
        var b = e.target.closest(".sec-hit");
        if (!b) return;
        THS.code = b.getAttribute("data-code");
        hits.hidden = true;
        thsRenderList();
        thsRenderDetail();
      });
    }
  }

  function initThs() {
    var v = "?t=" + Math.floor(Date.now() / 60000);
    loadScript("data/ths_sectors.js" + v, function () {
      THS.d = window.THS_SECTORS || null;
      if (!THS.d) { var b = $("sector-box"); if (b) b.hidden = true; return; }
      thsBind();
      thsRenderList();
      loadScript("data/ths_idx.js" + v, function () {
        THS.idx = window.THS_IDX || null;
        thsRenderDetail();
      });
    });
  }

  // ---------- 龙头候选（涨停复盘） ----------
  function ltClock(t) {
    if (!t) return "--";
    var s = String(t);
    while (s.length < 6) s = "0" + s;
    return s.slice(0, 2) + ":" + s.slice(2, 4);
  }

  function ltTags(tags) {
    return (tags || []).map(function (t) {
      var cls = "lt-tag";
      if (t === "身位龙" || t === "市场最高板") cls += " hot";
      else if (t === "一字" || t === "独苗") cls += " warn";
      else if (t === "换手龙" || t === "封单强" || t === "容量中军") cls += " good";
      return '<i class="' + cls + '">' + esc(t) + "</i>";
    }).join("");
  }

  var LHB_MAP = null;

  function lhbOf(c) {
    if (!window.LHB || !window.LHB.list) return null;
    if (!LHB_MAP) {
      LHB_MAP = {};
      window.LHB.list.forEach(function (x) { LHB_MAP[x.c] = x; });
    }
    return LHB_MAP[c] || null;
  }

  function lhbBadge(c) {
    var l = lhbOf(c);
    if (!l || l.net == null) return "";
    return '<span class="lt-lhb ' + (l.net >= 0 ? "up" : "dn") + '">龙虎榜 ' +
      (l.net > 0 ? "+" : "") + l.net.toFixed(2) + " 亿</span>";
  }

  function ltBadges(c) {
    var t = lhbBadge(c) + dzjyBadge(c) + anpanBadge(c) + chipsBadge(c);
    return t ? '<div class="lt-badges">' + t + "</div>" : "";
  }

  function ltRow(it) {
    var sub = it.k + " · 涨停 " + it.secN + " 家 / 最高 " + it.secMax + " 板 · 板块内第 " + it.rank + " 身位" +
      "（同花顺概念）";
    var allB = (it.boards || []).length > 1
      ? "<div class=\"lt-r2\">同花顺概念：" + esc((it.boards || []).join(" / ")) + "</div>" : "";
    var meta = "首封 " + ltClock(it.fbt) + " · 炸板 " + it.zbc + " 次 · 封单 " + it.fund.toFixed(2) + " 亿 · 封成比 " +
      it.fc + "% · 封流比 " + it.fl + "% · 成交 " + it.amt.toFixed(1) + " 亿 · 换手 " + it.hs + "% · 流通 " + it.ltsz + " 亿" +
      dzjyMeta(it.c);
    return '<div class="lt-row">' +
      '<div class="lt-r1"><b class="lt-name">' + esc(it.n) + '</b><span class="lt-code">' + it.c + "</span>" +
      '<span class="lt-lb">' + (it.lbc >= 2 ? it.lbc + " 板" : "首板") + "</span>" +
      
      '<span class="lt-score">' + it.score + " 分</span></div>" +
      '<div class="lt-r2">' + esc(sub) + "</div>" + allB +
      '<div class="lt-r3">' + ltTags(it.tags) + "</div>" + ltBadges(it.c) +
      '<div class="lt-r4">' + esc(meta) + "</div>" +
      "</div>";
  }

  function renderLongtou() {
    var box = $("longtou-box");
    if (!box) return;
    var Z = window.ZT;
    if (!Z || !Z.zt || !Z.zt.length) { box.hidden = true; return; }
    box.hidden = false;
    var e = Z.emotion || {};
    var d = (Z.meta && Z.meta.date) ? Z.meta.date : "";
    $("lt-asof").textContent = d.slice(4, 6) + "-" + d.slice(6, 8) + " 收盘 · 涨停 " + e.zt + " 只 · " + (Z.meta && Z.meta.source || "");
    var tp = e.temp;
    var tcls = tp == null ? "" : (tp >= 60 ? "hot" : tp >= 45 ? "mid" : "cold");
    $("lt-temp").innerHTML = tp == null ? "" :
      '<span class="lt-temp-n ' + tcls + '">' + tp.toFixed(0) + '</span>' +
      '<span class="lt-temp-l">市场情绪温度 <b>' + esc(e.tempLabel || "") + "</b>" +
      '<em>涨停/跌停 · 炸板率 · 晋级率 · 最高板 · 昨涨停今日</em></span>';
    $("lt-emo-line").innerHTML = "涨停 <b>" + e.zt + "</b> · 跌停 <b>" + e.dt + "</b> · 炸板 <b>" + e.zb +
      "</b>（炸板率 " + e.zbRate + "%） · 最高 <b>" + e.maxLbc + " 板</b> · 连板 " + e.lianban + " 只 · 首板 " + e.shouban + " 只";

    var tags = [];
    if (e.dt > e.zt) tags.push(["跌停多于涨停 · 退潮", "warn"]);
    else if (e.jjl != null && e.jjl >= 35) tags.push(["晋级率较高 · 情绪回暖", "good"]);
    else if (e.jjl != null && e.jjl < 20) tags.push(["晋级率偏低 · 接力难", "warn"]);
    if (e.zbRate != null && e.zbRate >= 35) tags.push(["炸板率高 · 分歧大", "warn"]);
    if (e.yestPremium != null) tags.push(["昨涨停今日 " + (e.yestPremium > 0 ? "+" : "") + e.yestPremium + "%", e.yestPremium > 0 ? "good" : "warn"]);
    if (e.jjl != null) tags.push(["连板晋级率 " + e.jjl + "%", "info"]);
    if (e.sbJjl != null) tags.push(["首板晋级率 " + e.sbJjl + "%", "info"]);
    $("lt-emo-tags").innerHTML = tags.map(function (t) {
      return '<i class="lt-tag ' + t[1] + '">' + esc(t[0]) + "</i>";
    }).join("");

    var secs = (Z.sectors || []).slice(0, 8);
    $("lt-sec-list").innerHTML = secs.map(function (s) {
      return '<div class="lt-sec"><span class="lt-sec-n">' + esc(s.n) + "</span>" +
        '<span class="lt-sec-v">涨停 <b>' + s.nzt + "</b> · 连板 " + s.nlb + " · 最高 <b>" + s.max + " 板</b>" +
        (s.net != null ? " · 资金 " + (s.net > 0 ? "+" : "") + (Math.round(s.net * 10) / 10) + "亿" : "") + "</span></div>";
    }).join("") || '<div class="lt-empty">暂无板块梯队</div>';

    $("lt-list").innerHTML = (Z.zt || []).slice(0, 15).map(ltRow).join("");

    $("lt-sec-emo").innerHTML = (Z.secEmo || []).map(function (x) {
      return '<div class="lt-row">' +
        '<div class="lt-r1"><b class="lt-name">' + esc(x.n) + '</b><span class="lt-lb">' + esc(x.stage || "") + '</span>' +
        '<span class="lt-score">' + x.score + " 分</span></div>" +
        '<div class="lt-r2">涨停 ' + x.zt + " · 连板 " + x.lb + " · 最高 " + x.max + " 板 · 炸板 " + x.zb +
        "（" + x.zbRate + "%）· 跌停 " + x.dt + "</div>" +
        '<div class="lt-r4">晋级率 ' + (x.jjl == null ? "-" : x.jjl + "%") + " · 昨涨停今 " +
        (x.prem == null ? "-" : (x.prem > 0 ? "+" : "") + x.prem + "%") + " · 涨跌 " +
        (x.chg == null ? "-" : (x.chg > 0 ? "+" : "") + x.chg + "%") + " · 资金 " +
        (x.net == null ? "-" : (x.net > 0 ? "+" : "") + (Math.round(x.net * 10) / 10) + " 亿") +
        (x.r == null ? "" : " · R " + (x.r > 0 ? "+" : "") + x.r + " pp") + "</div></div>";
    }).join("") || '<div class="lt-empty">暂无板块情绪</div>';

    var du = Z.duanban || [];
    $("lt-duan").innerHTML = du.length ? du.map(function (x) {
      return '<div class="lt-row">' +
        '<div class="lt-r1"><b class="lt-name">' + esc(x.n) + '</b><span class="lt-code">' + x.c + "</span>" +
        '<span class="lt-lb">昨日 ' + x.prevLbc + " 板</span>" +
        
        '<span class="lt-score ' + (x.pct > 0 ? "up" : (x.pct < 0 ? "dn" : "")) + '">' +
        (x.pct > 0 ? "+" : "") + x.pct + "%</span></div>" +
        '<div class="lt-r2">' + esc(x.k) + " · 收盘位置 " + x.closePos + "% · 成交 " + x.amt + " 亿 · 换手 " + x.hs + "%" +
        (x.res ? " · " + x.res : "") + dzjyMeta(x.c) +
"</div>" + ltBadges(x.c) + "</div>";
    }).join("") : '<div class="lt-empty">今日没有昨日连板断板的票</div>';

    var zbs = (Z.zb || []).slice(0, 12);
    $("lt-zb").innerHTML = zbs.length ? zbs.map(function (x) {
      return '<div class="lt-row">' +
        '<div class="lt-r1"><b class="lt-name">' + esc(x.n) + '</b><span class="lt-code">' + x.c + "</span>" +
        '<span class="lt-lb">' + (x.lbc >= 2 ? x.lbc + " 天" : "") + " 炸 " + x.zbc + " 次</span>" +
                '<span class="lt-score ' + (x.pct > 0 ? "up" : "dn") + '">' + (x.pct > 0 ? "+" : "") + x.pct + "%</span></div>" +
        '<div class="lt-r2">' + esc(x.k) + " · 首封 " + ltClock(x.fbt) + " · 成交 " + x.amt + " 亿 · 换手 " + x.hs + "%" +
        dzjyMeta(x.c) + "</div>" + ltBadges(x.c) + "</div>";
    }).join("") : '<div class="lt-empty">今日没有炸板股票</div>';
  }

  function lhbShort(r) {
    var t = String(r || "");
    if (t.indexOf("涨幅偏离值累计达到20%") >= 0) return "三日涨幅偏离 20%";
    if (t.indexOf("跌幅偏离值累计达到20%") >= 0) return "三日跌幅偏离 20%";
    if (t.indexOf("收盘价格涨幅偏离值达到7%") >= 0 || t.indexOf("日涨幅偏离值达到7%") >= 0) return "涨幅偏离 7%";
    if (t.indexOf("跌幅偏离值达到7%") >= 0 || t.indexOf("收盘价格跌幅偏离值达到7%") >= 0) return "跌幅偏离 7%";
    if (t.indexOf("换手率") >= 0) return t.replace(/.*换手率达到(\d+)%.*/, "高换手 $1%");
    if (t.indexOf("振幅") >= 0) return t.replace(/.*振幅达到(\d+)%.*/, "振幅 $1%");
    if (t.indexOf("涨幅达到15%") >= 0) return "20cm 涨幅 15%";
    if (t.indexOf("跌幅达到15%") >= 0) return "20cm 跌幅 15%";
    if (t.indexOf("无价格涨跌幅限制") >= 0) return "无涨跌幅限制";
    return t.length > 22 ? t.slice(0, 22) + "…" : t;
  }

  function lhbRow(x) {
    return '<div class="lt-row">' +
      '<div class="lt-r1"><b class="lt-name">' + esc(x.n) + '</b><span class="lt-code">' + x.c + "</span>" +
      '<span class="lt-score ' + (x.net >= 0 ? "up" : "dn") + '">' +
      (x.net > 0 ? "+" : "") + x.net.toFixed(2) + " 亿</span></div>" +
      '<div class="lt-r2">涨跌 ' + (x.pct > 0 ? "+" : "") + x.pct + "% · 买入 " + x.buy.toFixed(2) +
      " 亿 · 卖出 " + x.sell.toFixed(2) + " 亿 · 占总成交 " + x.ratio + "%" +
      (x.explain ? " · " + esc(x.explain) : "") + "</div>" +
      '<div class="lt-r4">上榜原因：' + esc(lhbShort((x.reasons || [])[0])) +
      ((x.reasons || []).length > 1 ? "（共 " + x.reasons.length + " 条）" : "") + "</div></div>";
  }

  function renderLhb() {
    var head = $("lt-lhb-head");
    if (!head) return;
    var L = window.LHB;
    var box = head.parentNode;
    if (!L || !L.list || !L.list.length) {
      head.textContent = "暂无龙虎榜数据";
      $("lt-lhb-top").innerHTML = "";
      $("lt-lhb-bot").innerHTML = "";
      return;
    }
    var lst = L.list.slice();
    var top = lst.slice(0, 10);
    var bot = lst.slice(-10).reverse();
    head.textContent = L.meta.date + " · " + L.meta.count + " 只上榜 · 来源：" + L.meta.source;
    $("lt-lhb-top").innerHTML = top.map(lhbRow).join("");
    $("lt-lhb-bot").innerHTML = bot.map(lhbRow).join("");
  }


  var DZ_MAP = null;

  function dzjyOf(c) {
    if (!window.DZJY || !window.DZJY.list) return null;
    if (!DZ_MAP) {
      DZ_MAP = {};
      window.DZJY.list.forEach(function (x) { DZ_MAP[x.c] = x; });
    }
    return DZ_MAP[c] || null;
  }

  function dzjyBadge(c) {
    var d = dzjyOf(c);
    if (!d) return "";
    var cls = d.netOrg > 0.0005 ? "up" : (d.netOrg < -0.0005 ? "dn" : "");
    return '<span class="lt-lhb lt-dzjy ' + cls + '">大宗 ' + d.amt.toFixed(2) + " 亿</span>";
  }

  var ANPAN_MAP = null;

  function anpanOf(c) {
    if (!window.ANPAN || !window.ANPAN.map) return null;
    if (!ANPAN_MAP) ANPAN_MAP = window.ANPAN.map;
    return ANPAN_MAP[c] || null;
  }

  // 通达信「暗盘资金」公式的日线复刻：A10=近3日形态加权成交额(亿)，M5/M10 为 EMA5/EMA20
  function anpanBadge(c) {
    var a = anpanOf(c);
    if (!a || a.v == null) return "";
    var up = a.st === "金叉" || a.st === "多头";
    return '<span class="lt-lhb lt-anpan ' + (up ? "up" : "dn") + '" title="暗盘资金公式值(亿，非净流入) ' +
      a.v.toFixed(2) + " · M5 " + a.m5.toFixed(2) + " · M10 " + a.m10.toFixed(2) +
      (a.x ? " · 最近交叉 " + a.x : "") + '">暗盘 ' + a.v.toFixed(2) +
      " · " + a.st + "</span>";
  }

  var CHIPS_MAP = null;

  function chipsOf(c) {
    if (!window.CHIPS || !window.CHIPS.map) return null;
    if (!CHIPS_MAP) CHIPS_MAP = window.CHIPS.map;
    return CHIPS_MAP[c] || null;
  }

  // 筹码分布（估算）：获利盘占比 + 平均成本，鼠标悬停看套牢盘/90%成本区间/筹码峰
  function chipsBadge(c) {
    var k = chipsOf(c);
    if (!k || k.profit == null) return "";
    var pct = Math.round(k.profit * 1000) / 10;
    var cls = k.profit >= 0.8 ? "up" : (k.profit <= 0.3 ? "dn" : "");
    return '<span class="lt-lhb lt-chips ' + cls + '" title="获利盘 ' + pct + '% · 套牢盘 ' +
      (100 - pct).toFixed(1) + '% · 平均成本 ' + k.avg.toFixed(2) + ' · 90%成本区间 ' +
      k.p5.toFixed(2) + "~" + k.p95.toFixed(2) + ' · 筹码峰 ' + k.peak.toFixed(2) +
      '（估算，' + k.days + '日窗口）">筹码 获利' + pct + "% · 成本" + k.avg.toFixed(2) + "</span>";
  }

  function dzjyMeta(c) {
    var d = dzjyOf(c);
    if (!d) return "";
    var t = " · 大宗折价 " + (d.prem > 0 ? "+" : "") + d.prem.toFixed(1) + "%";
    if (Math.abs(d.netOrg) >= 0.0005) {
      t += " · 机构" + (d.netOrg > 0 ? "净买 " : "净卖 ") + Math.abs(d.netOrg).toFixed(2) + " 亿";
    } else if (d.deals) {
      t += " · " + d.deals + " 笔（无机构专用席位）";
    }
    return t;
  }

  function dzjyRow(x) {
    var cls = x.netOrg > 0.0005 ? "up" : (x.netOrg < -0.0005 ? "dn" : "");
    var deals = (x.dl || []).map(function (d) {
      return '<div class="dz-d"><b>' + d.p + '</b> <span class="' + (d.pr > 0 ? "up" : (d.pr < 0 ? "dn" : "")) + '">' +
        (d.pr > 0 ? "+" : "") + d.pr + "%</span> · " + d.v + " 万股 · " + d.a.toFixed(2) + " 亿" +
        '<br><span class="dz-seat">买：' + esc(d.b) + "</span>" +
        '<br><span class="dz-seat">卖：' + esc(d.s) + "</span></div>";
    }).join("");
    return '<div class="lt-row dz-row">' +
      '<div class="lt-r1"><b class="lt-name">' + esc(x.n) + '</b><span class="lt-code">' + x.c + "</span>" +
      '<span class="lt-lb">' + (x.pct == null ? "" : (x.pct > 0 ? "+" : "") + x.pct.toFixed(2) + "%") + "</span>" +
      '<span class="lt-score ' + cls + '">机构 ' + (x.netOrg > 0 ? "+" : "") + x.netOrg.toFixed(2) + " 亿</span></div>" +
      '<div class="lt-r2">成交 ' + x.amt.toFixed(2) + " 亿 · " + x.deals + " 笔 · 折价 " +
      (x.prem > 0 ? "+" : "") + x.prem.toFixed(1) + "% · 收盘 " + (x.close == null ? "-" : x.close) +
      " · 占流通 " + (x.hs == null ? "-" : x.hs.toFixed(2)) + "% · 机构买 " + x.buyOrg.toFixed(2) +
      " / 卖 " + x.sellOrg.toFixed(2) + "</div>" +
      '<div class="dz-more">' + (x.dl || []).length + " 笔明细 · 点击展开 ▾</div>" +
      '<div class="dz-detail">' + deals + "</div></div>";
  }

  function renderDzjy() {
    var head = $("lt-dz-head");
    if (!head) return;
    var D = window.DZJY;
    var top = $("lt-dz-top"), bot = $("lt-dz-bot"), oth = $("lt-dz-oth");
    if (!D || !D.list || !D.list.length) {
      head.textContent = "暂无大宗交易数据（盘后 17 点前后发布）";
      top.innerHTML = ""; bot.innerHTML = ""; oth.innerHTML = "";
      return;
    }
    var lst = D.list.slice();
    var up = lst.filter(function (x) { return x.netOrg > 0.0005; }).slice(0, 10);
    var dn = lst.filter(function (x) { return x.netOrg < -0.0005; })
      .sort(function (a, b) { return a.netOrg - b.netOrg; }).slice(0, 10);
    var none = lst.filter(function (x) { return Math.abs(x.netOrg) < 0.0005; })
      .sort(function (a, b) { return b.amt - a.amt; }).slice(0, 10);
    head.textContent = D.meta.date + " · " + D.meta.count + " 只股票 · " + D.meta.deals + " 笔 · 合计 " +
      D.meta.amt + " 亿 · 来源：" + D.meta.source;
    top.innerHTML = up.map(dzjyRow).join("") || '<div class="lt-empty">今天没有机构净买入</div>';
    bot.innerHTML = dn.map(dzjyRow).join("") || '<div class="lt-empty">今天没有机构净卖出</div>';
    oth.innerHTML = none.map(dzjyRow).join("") || '<div class="lt-empty">今天没有机构未参与的</div>';
    var box = head.parentNode;
    Array.prototype.forEach.call(box.querySelectorAll(".dz-row"), function (row) {
      row.addEventListener("click", function () { row.classList.toggle("open"); });
    });
  }

  function boot() {
    if (!DATA || !DATA.days || !DATA.days.length) {
      $("subline").textContent = "暂无数据，请先运行 python scripts/build_history.py";
      return;
    }
    renderTop(DATA.days);
    renderTable(DATA.days);
    drawAll();
    bind();
    setTimeout(drawAll, 60);
    setTimeout(initThs, 500);
    setTimeout(initPCR, 700);
    setTimeout(initSeats, 800);
    setTimeout(initBasis, 900);
    setTimeout(initReson, 1000);
    setTimeout(initRates, 1100);
    setTimeout(initFlow, 900);
    setTimeout(initShare, 1200);
    setTimeout(initSplit, 1400);
    setTimeout(initMidday, 1500);
    renderLongtou();
    renderLhb();
    renderDzjy();
    loadScript("data/trin_vol.js?t=" + Math.floor(Date.now() / 60000), function () {
      TV = window.TRIN_VOL || null;
      if (!TV) return;
      renderTrinVol();
      drawAll();
    });
    // 兜底：所有图在布局稳定后再量一次（懒加载的卡片可能初次量到 0 宽）
    setTimeout(function () {
      Object.keys(charts).forEach(function (k) { try { charts[k] && charts[k].resize(); } catch (e) { /* 忽略 */ } });
    }, 1600);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();

