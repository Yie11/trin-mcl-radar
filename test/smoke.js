/* 无浏览器的前端冒烟测试：用假 DOM + 假 echarts 跑一遍 static/app.js
 * 用法: node test/smoke.js
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const root = path.join(__dirname, "..");
const dataSrc = fs.readFileSync(path.join(root, "data", "history.js"), "utf8");
const appSrc = fs.readFileSync(path.join(root, "static", "app.js"), "utf8");

function mkEl(tag) {
  const e = {
    tagName: tag || "div",
    textContent: "",
    innerHTML: "",
    className: "",
    hidden: false,
    style: {},
    children: [],
    _h: {},
    classList: { add() {}, remove() {}, contains() { return false; } },
    addEventListener(t, f) { (this._h[t] = this._h[t] || []).push(f); },
    querySelector() { return mkEl(); },
    querySelectorAll() { return []; },
    getAttribute() { return "40"; },
    setAttribute() {},
    closest() { return null; },
    appendChild(c) { this.children.push(c); },
  };
  return e;
}

const nodes = {};
const getNode = (id) => (nodes[id] = nodes[id] || mkEl());

const chartCalls = [];
const echarts = {
  init() {
    return {
      setOption(opt) { chartCalls.push(opt); },
      resize() {},
      dispose() {},
    };
  },
};

const doc = {
  readyState: "complete",
  getElementById: (id) => getNode(id),
  addEventListener() {},
  createElement: (t) => mkEl(t),
  querySelector: () => mkEl(),
  querySelectorAll: () => [],
  body: mkEl(),
  documentElement: mkEl(),
};

const ctx = {
  window: {},
  document: doc,
  echarts,
  console,
  setTimeout: (f) => f(),
  clearTimeout() {},
  fetch: () => Promise.reject(new Error("no fetch")),
  location: { reload() {} },
  Number, Math, Date, JSON, Array, Object, isNaN, parseInt, parseFloat,
};
ctx.window.addEventListener = () => {};
ctx.window.document = doc;

vm.createContext(ctx);
vm.runInContext(dataSrc, ctx);
vm.runInContext(appSrc, ctx);

const DATA = ctx.window.RADAR_DATA;
if (!DATA || !DATA.days || !DATA.days.length) {
  console.error("FAIL: 没有数据");
  process.exit(1);
}

const last = DATA.days[DATA.days.length - 1];
const problems = [];
function expect(id, want, label) {
  const got = String(getNode(id).textContent).trim();
  if (want !== undefined && got !== want) problems.push(`${label || id}: 期望 ${want}, 实际 ${got}`);
  if (got === "" || got === "--") problems.push(`${label || id}: 空值`);
  return got;
}

expect("trin-value", last.trin.toFixed(2));
expect("mcl-value", last.mcl.toFixed(2));
expect("red-rate", last.redRate.toFixed(1) + "%");
expect("updown", `${last.up} / ${last.down}`);
expect("amount");
expect("subline");

if (chartCalls.length < 3 || chartCalls.length % 3 !== 0) {
  problems.push(`图表渲染次数: 期望 3 的倍数, 实际 ${chartCalls.length}`);
}
chartCalls.slice(0, 3).forEach((opt, i) => {
  if (!opt.series || !opt.series.length) problems.push(`图 ${i} 没有 series`);
  else if (!opt.series[0].data || !opt.series[0].data.length) problems.push(`图 ${i} 没有数据`);
});

console.log("最新交易日:", last.date, "TRIN", last.trin, "MCL", last.mcl);
console.log("图表调用次数:", chartCalls.length);
if (problems.length) {
  console.error("问题:\n" + problems.map((p) => " - " + p).join("\n"));
  process.exit(1);
}
console.log("SMOKE OK");
