(() => {
  const byId = id => document.getElementById(id);
  const data = JSON.parse(byId("replay-data").textContent);
  const canvas = byId("replay-diagram");
  const surface = canvas.parentElement;
  const context = canvas.getContext("2d");
  const progress = byId("replay-progress");
  const previous = byId("replay-previous");
  const next = byId("replay-next");
  const play = byId("replay-play");
  const speed = byId("replay-speed");
  const message = byId("replay-message");
  const count = byId("replay-count");
  const color = getComputedStyle(surface);
  const palette = ["active", "frontier", "visited", "path"].reduce((colors, state) => {
    colors[state] = [
      color.getPropertyValue("--diagram-" + state).trim(),
      color.getPropertyValue("--diagram-" + state + "-fill").trim(),
    ];
    return colors;
  }, {});
  const ink = color.getPropertyValue("--diagram-ink").trim();
  const muted = color.getPropertyValue("--diagram-line").trim();
  const isTree = data.kind === "tree";
  const treeKeys = isTree
    ? [...new Set([...data.before, ...data.after].map(node => node.id))].sort((a, b) => a - b)
    : [];
  const treeRanks = new Map(treeKeys.map((key, index) => [key, index]));
  const treeNodeWidth = Math.max(44, ...treeKeys.map(key => String(key).length * 8 + 20));
  const treeDepth = Math.max(0, ...(isTree ? [...data.before, ...data.after].map(node => node.depth) : []));
  const links = isTree ? new Set() : new Set(data.edges.map(([a, b]) => JSON.stringify([a, b])));
  let index = 0;
  let timer = null;
  let layout;
  let width;
  let height;

  function graphPositions() {
    const points = new Map(data.nodes.map((id, i) => {
      const angle = 2 * Math.PI * i / data.nodes.length - Math.PI / 2;
      return [id, {
        x: width / 2 + Math.cos(angle) * (width / 2 - 62),
        y: height / 2 + Math.sin(angle) * (height / 2 - 62),
      }];
    }));
    const nodes = [...points.values()];
    // Keep unrelated nodes separated while pulling linked neighbors together.
    for (let tick = 0; tick < 80; tick++) {
      const movement = new Map(nodes.map(node => [node, {x: 0, y: 0}]));
      function push(a, b, strength) {
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distance = Math.max(1, Math.hypot(dx, dy));
        const x = strength(distance) * dx / distance;
        const y = strength(distance) * dy / distance;
        movement.get(a).x += x;
        movement.get(a).y += y;
        movement.get(b).x -= x;
        movement.get(b).y -= y;
      }
      nodes.forEach((a, i) => {
        for (let j = i + 1; j < nodes.length; j++) {
          push(a, nodes[j], distance => -2400 / distance);
        }
      });
      for (const [a, b] of data.edges) {
        if (a !== b) push(points.get(a), points.get(b), distance => (distance - 110) * .12);
      }
      for (const node of nodes) {
        const delta = movement.get(node);
        const step = Math.max(.1, (80 - tick) / 80);
        const vx = delta.x + (width / 2 - node.x) * .12;
        const vy = delta.y + (height / 2 - node.y) * .12;
        node.x = Math.max(43, Math.min(width - 43, node.x + Math.max(-15, Math.min(15, vx)) * step));
        node.y = Math.max(64, Math.min(height - 48, node.y + Math.max(-15, Math.min(15, vy)) * step));
      }
    }
    return points;
  }

  function sizeDiagram() {
    const slot = treeNodeWidth + 26;
    width = Math.max(surface.clientWidth, isTree ? treeKeys.length * slot + 24 : Math.max(285, Math.sqrt(data.nodes.length) * 105));
    height = isTree ? Math.max(230, treeDepth * 66 + 112) : Math.max(310, Math.sqrt(data.nodes.length) * 95);
    // Limit the backing store for large scrollable trees and high-DPI screens.
    const scale = Math.min(window.devicePixelRatio || 1, 2, Math.sqrt(8000000 / (width * height)));
    canvas.width = Math.floor(width * scale);
    canvas.height = Math.floor(height * scale);
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";
    context.setTransform(canvas.width / width, 0, 0, canvas.height / height, 0, 0);
    if (isTree) {
      layout = node => ({
        x: width / 2 + (treeRanks.get(node.id) - (treeKeys.length - 1) / 2) * slot,
        y: 54 + node.depth * 66,
      });
    } else {
      layout = graphPositions();
    }
    render();
  }

  function text(label, x, y, { font = "600 13px system-ui", fill = ink, maxWidth = width, halo = false } = {}) {
    context.font = font;
    context.textAlign = "center";
    context.textBaseline = "middle";
    if (halo) {
      context.lineJoin = "round";
      context.strokeStyle = "#f7faf8";
      context.lineWidth = 5;
      context.strokeText(label, x, y, maxWidth);
    }
    context.fillStyle = fill;
    context.fillText(label, x, y, maxWidth);
  }

  function drawNode(point, label, state, detail) {
    const [stroke, fill] = palette[state] || [muted, "#fff"];
    const radius = isTree ? treeNodeWidth / 2 : 22;
    context.beginPath();
    if (isTree) {
      context.roundRect(point.x - radius, point.y - 18, treeNodeWidth, 36, 12);
    } else {
      context.arc(point.x, point.y, radius, 0, Math.PI * 2);
    }
    context.fillStyle = fill;
    context.fill();
    context.strokeStyle = stroke;
    context.lineWidth = state === "active" ? 3 : 1.5;
    context.stroke();
    const shortLabel = !isTree && label.length > 7 ? label.slice(0, 4) + "…" + label.slice(-2) : label;
    text(shortLabel, point.x, point.y, {maxWidth: radius * 2 - 8});
    if (detail) {
      text(detail, point.x, point.y + 35, {font: "600 12px system-ui", fill: stroke === muted ? ink : stroke, halo: true});
    }
  }

  function arrow(x, y, dx, dy, fill) {
    const angle = Math.atan2(dy, dx);
    context.beginPath();
    context.moveTo(x, y);
    context.lineTo(x - 9 * Math.cos(angle - .45), y - 9 * Math.sin(angle - .45));
    context.lineTo(x - 9 * Math.cos(angle + .45), y - 9 * Math.sin(angle + .45));
    context.closePath();
    context.fillStyle = fill;
    context.fill();
  }

  function graphEdge(edge, state) {
    const [from, to, weight] = edge;
    const a = layout.get(from);
    const b = layout.get(to);
    const stroke = palette[state]?.[0] || "#819b92";
    context.beginPath();
    context.strokeStyle = stroke;
    context.lineWidth = state ? 3 : 1.35;
    let label;
    let tip;
    if (from === to) {
      context.moveTo(a.x - 15, a.y - 16);
      context.bezierCurveTo(a.x - 42, a.y - 62, a.x + 42, a.y - 62, a.x + 15, a.y - 16);
      tip = [a.x + 15, a.y - 16, -27, 46];
      label = [a.x, a.y - 57];
    } else {
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const distance = Math.max(1, Math.hypot(dx, dy));
      const offset = data.directed && links.has(JSON.stringify([to, from])) ? 24 : 0;
      const middle = {
        x: (a.x + b.x) / 2 - dy / distance * offset,
        y: (a.y + b.y) / 2 + dx / distance * offset,
      };
      const tangent = Math.max(1, Math.hypot(b.x - middle.x, b.y - middle.y));
      const startX = a.x + (middle.x - a.x) / tangent * 23;
      const startY = a.y + (middle.y - a.y) / tangent * 23;
      const endX = b.x - (b.x - middle.x) / tangent * 23;
      const endY = b.y - (b.y - middle.y) / tangent * 23;
      context.moveTo(startX, startY);
      context.quadraticCurveTo(middle.x, middle.y, endX, endY);
      tip = [endX, endY, endX - middle.x, endY - middle.y];
      label = [(startX + 2 * middle.x + endX) / 4 - dy / distance * 10,
               (startY + 2 * middle.y + endY) / 4 + dx / distance * 10];
    }
    context.stroke();
    if (data.directed) arrow(...tip, stroke);
    return { weight, label, state };
  }

  function stepState() {
    const visited = new Set();
    const frontier = new Set();
    const distances = new Map();
    for (let i = 0; i <= index; i++) {
      const step = data.steps[i];
      if (step.queued !== undefined) frontier.add(step.queued);
      if (step.visited !== undefined) {
        visited.add(step.visited);
        frontier.delete(step.visited);
      }
      if (step.distance) distances.set(...step.distance);
    }
    return { visited, frontier, distances };
  }

  function renderGraph(step, {visited, frontier, distances}) {
    const path = step.path || [];
    const pathNodes = new Set(path);
    const pathEdges = new Set(path.slice(1).map((node, i) => JSON.stringify([path[i], node])));
    const activeEdge = step.edge ? JSON.stringify(step.edge) : "";
    const inactive = [];
    const highlighted = [];
    for (const edge of data.edges) {
      const [a, b] = edge;
      const forward = JSON.stringify([a, b]);
      const reverse = data.directed ? forward : JSON.stringify([b, a]);
      if (pathEdges.has(forward) || pathEdges.has(reverse)) highlighted.push([edge, "path"]);
      else if (activeEdge === forward || activeEdge === reverse) highlighted.push([edge, "active"]);
      else inactive.push(edge);
    }
    const labels = inactive.map(edge => graphEdge(edge));
    for (const [edge, state] of highlighted) labels.push(graphEdge(edge, state));
    if (data.weighted) {
      for (const {weight, label, state} of labels) {
        if (state || data.edges.length <= 24) text(weight, ...label, {halo: true});
      }
    }
    for (const id of data.nodes) {
      const state = id === step.active ? "active" : pathNodes.has(id) ? "path" :
        visited.has(id) ? "visited" : frontier.has(id) ? "frontier" : "";
      const role = id === data.source && id === data.destination ? "S/T" : id === data.source ? "S" : id === data.destination ? "T" : "";
      const distance = data.weighted ? distances.get(id) ?? "∞" : "";
      drawNode(layout.get(id), id, state, [role, distance].filter(Boolean).join(" · "));
    }
  }

  function renderTree(step, {visited}) {
    const nodes = step.final ? data.after : data.before;
    if (!nodes.length) text("Empty tree", width / 2, height / 2);
    const points = new Map(nodes.map(node => [node.id, layout(node)]));
    for (const node of nodes) {
      if (node.parent === null) continue;
      const from = points.get(node.parent);
      const to = points.get(node.id);
      context.beginPath();
      context.moveTo(from.x, from.y + 18);
      context.lineTo(to.x, to.y - 18);
      context.strokeStyle = node.id === step.active ? palette.active[0] : "#819b92";
      context.lineWidth = node.id === step.active ? 3 : 1.5;
      context.stroke();
    }
    for (const node of nodes) {
      const state = node.id === step.active ? "active" : visited.has(node.id) ? "visited" : "";
      drawNode(points.get(node.id), String(node.id), state);
    }
  }

  function render() {
    const step = data.steps[index];
    context.clearRect(0, 0, width, height);
    if (isTree) renderTree(step, stepState());
    else renderGraph(step, stepState());
    progress.value = index + 1;
    count.value = "Step " + (index + 1) + " of " + data.steps.length;
    message.textContent = step.message;
    previous.disabled = index === 0;
    next.disabled = index === data.steps.length - 1;
  }

  function stop() {
    clearInterval(timer);
    timer = null;
    play.textContent = "Play";
    message.setAttribute("aria-live", "polite");
  }

  function revealActive(step) {
    const graphNode = isTree ? null : layout.get(step.active);
    const treeNode = isTree
      ? (step.final ? data.after : data.before).find(node => node.id === step.active)
      : null;
    const point = treeNode ? layout(treeNode) : graphNode;
    if (!point) return;
    const margin = 34;
    const outside = point.x - margin < surface.scrollLeft ||
      point.x + margin > surface.scrollLeft + surface.clientWidth ||
      point.y - margin < surface.scrollTop ||
      point.y + margin > surface.scrollTop + surface.clientHeight;
    if (outside) {
      surface.scrollTo(point.x - surface.clientWidth / 2, point.y - surface.clientHeight / 2);
    }
  }

  function seek(step) {
    index = Math.max(0, Math.min(step, data.steps.length - 1));
    if (index === data.steps.length - 1) stop();
    render();
    revealActive(data.steps[index]);
  }

  function start() {
    timer = setInterval(() => seek(index + 1), Number(speed.value));
    play.textContent = "Pause";
    message.setAttribute("aria-live", "off");
  }

  previous.addEventListener("click", () => { stop(); seek(index - 1); });
  next.addEventListener("click", () => { stop(); seek(index + 1); });
  progress.addEventListener("input", () => { stop(); seek(Number(progress.value) - 1); });
  speed.addEventListener("change", () => {
    if (timer !== null) {
      stop();
      start();
    }
  });
  play.addEventListener("click", () => {
    if (timer !== null) {
      stop();
    } else {
      if (index === data.steps.length - 1) seek(0);
      start();
    }
  });
  sizeDiagram();
  let availableWidth = surface.clientWidth;
  new ResizeObserver(() => {
    if (surface.clientWidth !== availableWidth) {
      availableWidth = surface.clientWidth;
      sizeDiagram();
    }
  }).observe(surface);
})();
