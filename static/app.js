/* A股宽度雷达 · 前端渲染 */
(function () {
  "use strict";

  var DATA = window.RADAR_DATA || null;
  var RANGE = 40;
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
          return d.date + "<br/>TRIN <b>" + num(d.trin, 2) + "</b> " + trinZone(d.trin)[0] +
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
      }]
    }, true);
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

  function drawAll() {
    if (!DATA || !DATA.days || !DATA.days.length) return;
    var all = DATA.days;
    var slice = all.slice(Math.max(0, all.length - RANGE));
    drawMain(slice);
    drawTrin(slice);
    drawMcl(slice);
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
      fetch("api/refresh", { method: "POST" })
        .then(function (r) { if (!r.ok) throw new Error("no api"); return r.json(); })
        .then(function (j) {
          toast("已更新：" + (j.date || "") + " 涨" + j.up + " 跌" + j.down);
          setTimeout(function () { location.reload(); }, 600);
        })
        .catch(function () {
          toast("静态页面：数据由仓库每日自动更新，重新打开即可");
        })
        .then(function () { btn.classList.remove("spin"); });
    });
    window.addEventListener("resize", function () {
      Object.keys(charts).forEach(function (k) { charts[k] && charts[k].resize(); });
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
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
