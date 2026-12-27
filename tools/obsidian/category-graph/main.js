// 图谱分堆：关系图谱里按类别分堆、上色，放大首页和分类页。
// 只改图谱怎么显示，不读写笔记，不联网，关掉插件就恢复原样。
// 类别 = 知识库里的第一层文件夹。分类页 = 和文件夹同名的页面，例如 学习/学习.md。
// 新增文件夹会自动成为一类。自己在图谱「颜色组」里设的颜色优先。
//
// 分堆的做法：Obsidian 在后台用连线计算圆点位置，跨类别的连线会把各类搅在一起。
// 这里只改交给后台的那份数据：首页固定在中间，各分类页围成一圈，每页只连自己的分类页。
// 屏幕上画的仍是笔记里真实的连线。
const { Plugin } = require("obsidian");

const HOME_PAGES = ["首页.md", "Home.md", "index.md"];
const HOME_SIZE = 32;     // 首页
const CATEGORY_SIZE = 23; // 分类页；普通页由 Obsidian 决定，通常 8 到 12
const HOME_COLOR = 0xe3b341;
// 常见类别用固定颜色，其他类别依次取剩下的颜色
const NAMED_COLORS = {
  "关于我": 0xe07a5f, "About": 0xe07a5f, "About me": 0xe07a5f,
  "项目": 0x9b7ede, "Projects": 0x9b7ede,
  "设备": 0x4f8fdc, "Devices": 0x4f8fdc,
  "生活": 0x4fae7b, "Life": 0x4fae7b,
  "学习": 0xe07bb0, "Learning": 0xe07bb0,
};
const MORE_COLORS = [0x3fb6b2, 0xd98a3d, 0x8a9a3b, 0xc75c5c, 0x6c7bd9, 0xb06fc4, 0x5aa0b8, 0xa58263];

const isHome = (path) => HOME_PAGES.includes(path);
const categoryOf = (path) => (path.endsWith(".md") && path.includes("/") ? path.split("/")[0] : "");
const categoryPage = (name) => `${name}/${name}.md`;

function fixedSize(path) {
  if (isHome(path)) return HOME_SIZE;
  const category = categoryOf(path);
  return category && path === categoryPage(category) ? CATEGORY_SIZE : 0;
}

const CENTER_FORCE = 0.02; // 向中心靠拢的力太大会把各类重新压到一起
const TIGHTEN = 0.6;         // 堆内连线比图谱设置里的短一些，每堆更紧凑
const PAGE_GAP = 66;       // 每页大约占的位置，用来估算一堆有多大

// 算出每一堆的中心、用来排位置的连线，以及新页面从哪里出现。类别不到两个时返回 null。
function planLayout(ids, realLinks, distance) {
  const groups = new Map();
  for (const id of ids) {
    const category = categoryOf(id);
    if (!category) continue;
    if (!groups.has(category)) groups.set(category, []);
    groups.get(category).push(id);
  }
  if (groups.size < 2) return null;
  const names = [...groups.keys()].sort();
  const radius = names.map((name) => Math.max(distance, PAGE_GAP * Math.sqrt(groups.get(name).length)) + 90);
  const total = radius.reduce((sum, r) => sum + r, 0);
  const ring = Math.max(total / Math.PI, Math.max(...radius) + 60);
  const pins = new Map();
  const starts = new Map();
  const links = [];
  const home = ids.find(isHome);
  if (home) pins.set(home, [0, 0]);
  let angle = -Math.PI / 2 - (radius[0] / total) * Math.PI; // 第一类放在正上方
  names.forEach((name, index) => {
    const share = (radius[index] / total) * 2 * Math.PI;
    const x = ring * Math.cos(angle + share / 2);
    const y = ring * Math.sin(angle + share / 2);
    angle += share;
    const members = groups.get(name);
    // 没有分类页的文件夹，用其中第一页当中心
    const center = members.includes(categoryPage(name)) ? categoryPage(name) : [...members].sort()[0];
    pins.set(center, [x, y]);
    members.forEach((id, i) => {
      if (id === center) return;
      links.push([id, center]);
      const spread = distance * 0.6;
      starts.set(id, [x + spread * Math.cos(i * 2.4), y + spread * Math.sin(i * 2.4)]);
    });
  });
  // 不在任何类别里的页面，保留它们自己的连线
  for (const link of realLinks) {
    if (link.some((id) => !categoryOf(id) && !isHome(id))) links.push(link);
  }
  return { pins, starts, links };
}

module.exports = class CategoryGraph extends Plugin {
  onload() {
    this.nodePatches = new Map();
    this.workerPatches = new Map();
    this.colors = new Map();
    const run = () => this.attachAll();
    this.app.workspace.onLayoutReady(run);
    this.registerEvent(this.app.workspace.on("layout-change", run));
    this.registerEvent(this.app.workspace.on("active-leaf-change", run));
    // 图谱的圆点是陆续生成的，等第一个圆点出现后才能接上
    this.registerInterval(window.setInterval(run, 1000));
  }

  attachAll() {
    for (const type of ["graph", "localgraph"]) {
      for (const leaf of this.app.workspace.getLeavesOfType(type)) {
        const renderer = leaf.view && leaf.view.renderer;
        if (!renderer) continue;
        // 局部图谱只有当前页附近几页，按真实连线排更清楚，不分堆
        if (type === "graph") this.patchLayout(leaf, renderer);
        this.patchNodes(renderer);
      }
    }
    for (const [worker, patch] of this.workerPatches) {
      if (patch.renderer.destroyed) this.workerPatches.delete(worker);
    }
  }

  patchLayout(leaf, renderer) {
    const worker = renderer.worker;
    if (!worker || this.workerPatches.has(worker) || !Array.isArray(renderer.nodes)) return;
    if (!renderer.nodes.length || !Array.isArray(renderer.links)) return;
    const original = worker.postMessage;
    const send = (message) => original.call(worker, message);
    const engine = leaf.view.dataEngine;
    const options = (engine && engine.getOptions && engine.getOptions()) || {};
    let distance = (options.linkDistance || 250) * TIGHTEN;
    let pinned = new Map();
    const moved = new Map(); // 用户拖动过的首页和分类页，留在拖到的地方

    const arrange = (message, everyNode) => {
      const ids = renderer.nodes.map((node) => node.id);
      const plan = planLayout(ids, message.links, distance);
      const release = [...pinned.keys()].filter((id) => !plan || !plan.pins.has(id));
      if (plan) {
        const nodes = {};
        for (const id of ids) {
          const isNew = everyNode || (message.nodes && message.nodes[id]);
          nodes[id] = isNew ? plan.starts.get(id) || (message.nodes && message.nodes[id]) || false : false;
        }
        message = { ...message, nodes, links: plan.links, forces: { centerStrength: CENTER_FORCE, linkDistance: distance } };
      }
      send(message);
      for (const id of release) send({ forceNode: { id, x: null, y: null } });
      pinned = plan ? plan.pins : new Map();
      for (const [id, [x, y]] of pinned) {
        const [px, py] = moved.get(id) || [x, y];
        send({ forceNode: { id, x: px, y: py } });
      }
    };
    const again = (everyNode) => {
      const links = renderer.links.map((link) => [link.source.id, link.target.id]);
      arrange({ links, alpha: 1, run: true }, everyNode);
    };

    worker.postMessage = (message, ...rest) => {
      if (message && Array.isArray(message.links)) return arrange(message, false);
      if (message && message.forces && pinned.size) {
        const forces = { ...message.forces };
        if ("centerStrength" in forces) forces.centerStrength = Math.min(forces.centerStrength, CENTER_FORCE);
        const changed = forces.linkDistance && forces.linkDistance * TIGHTEN !== distance;
        if (changed) forces.linkDistance = distance = forces.linkDistance * TIGHTEN;
        else delete forces.linkDistance;
        original.call(worker, { ...message, forces }, ...rest);
        if (changed) again(false);
        return undefined;
      }
      const drag = message && message.forceNode;
      if (drag && pinned.has(drag.id)) {
        if (drag.x === null) message = { ...message, forceNode: undefined }; // 松手后停在原地
        else moved.set(drag.id, [drag.x, drag.y]);
      }
      return original.call(worker, message, ...rest);
    };
    this.workerPatches.set(worker, { leaf, renderer });
    again(true);
  }

  patchNodes(renderer) {
    const node = renderer.nodes && renderer.nodes[0];
    const proto = node && Object.getPrototypeOf(node);
    if (!proto || this.nodePatches.has(proto)) return;
    const { getSize, getFillColor } = proto;
    if (typeof getSize !== "function" || typeof getFillColor !== "function") return;
    const plugin = this;
    proto.getSize = function () {
      const normal = getSize.call(this);
      const size = fixedSize(this.id || "");
      return size ? Math.max(normal, size * (this.renderer.fNodeSizeMult || 1)) : normal;
    };
    proto.getFillColor = function () {
      const normal = getFillColor.call(this);
      // 鼠标指着的、当前打开的、自己设过颜色的，保持原样
      if (this.color || this.type === "focused" || this.renderer.getHighlightNode() === this) return normal;
      const rgb = plugin.colorOf(this.id || "");
      return rgb === null ? normal : { a: 1, rgb };
    };
    this.nodePatches.set(proto, { getSize, getFillColor });
    if (renderer.changed) renderer.changed();
  }

  colorOf(path) {
    if (isHome(path)) return HOME_COLOR;
    const category = categoryOf(path);
    if (!category) return null;
    if (category in NAMED_COLORS) return NAMED_COLORS[category];
    if (!this.colors.has(category)) {
      // 按文件夹名排序取色，每次打开都是同样的颜色
      const others = this.app.vault.getRoot().children
        .filter((item) => item.children && !item.name.startsWith(".") && !(item.name in NAMED_COLORS))
        .map((item) => item.name).sort();
      this.colors = new Map(others.map((name, i) => [name, MORE_COLORS[i % MORE_COLORS.length]]));
      if (!this.colors.has(category)) return null;
    }
    return this.colors.get(category);
  }

  onunload() {
    for (const [proto, original] of this.nodePatches) Object.assign(proto, original);
    this.nodePatches.clear();
    for (const [worker, { leaf, renderer }] of this.workerPatches) {
      delete worker.postMessage;
      // 重新打开一次图谱，让 Obsidian 按自己的方式从头排
      if (!renderer.destroyed && leaf.rebuildView) leaf.rebuildView();
    }
    this.workerPatches.clear();
  }
};
