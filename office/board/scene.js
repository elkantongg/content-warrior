// The office as a small isometric model, drawn once as SVG. Where a person is and what the person does comes only from Board's states; nobody moves unless a record moved.
// Scene.plan and Scene.route are pure and tested. Scene.mount draws. No library, no 3D engine; a frame is drawn only while somebody walks and the page is visible.
"use strict";
const Scene = (() => {
  const U = 40, C = 0.866, ROOM = [15, 11.6], OX = 432, OY = 132, W = 990, H = 712;
  const at = (x, y, z = 0) => [OX + (x - y) * U * C, OY + (x + y) * U / 2 - z * U];
  // Workstations. The person sits at (x, y - .8) and faces the room.
  const DESKS = {
    "project-lead": [2.3, 2.5, "Direction"], "systems-architect": [5.1, 2.5, "Architecture"], "ui-ux-designer": [7.9, 2.5, "Design"], "product-strategist": [10.7, 2.5, "Product"],
    "developer": [2.3, 6.3, "Development"], "qa-engineer": [5.1, 6.3, "Quality"], "security-cost-auditor": [2.3, 10.1, "Security & cost"], "operations": [5.1, 10.1, "Operations"]};
  const KEYS = Object.keys(DESKS), YOU = [13.4, 2.6];
  const LOUNGE = [[10.1, 9.2], [11.25, 9.2], [12.4, 9.2], [13.6, 7.5], [13.6, 8.7], [13.6, 9.9], [11.3, 11.1], [9.9, 11.1]], SOFA = 3;
  const LOOKS = {  // skin, hair, clothes, trousers, hair shape, extra
    "project-lead": ["#d9a47c", "#2b2320", "#24476b", "#2c3036", "short", "tie"], "developer": ["#f0c7a0", "#4a2f22", "#3f7d58", "#38424f", "messy", "headphones"],
    "qa-engineer": ["#8a5a3c", "#1d1715", "#f2efe6", "#5a6472", "bun", "glasses"], "systems-architect": ["#e8bb95", "#a9a49b", "#b4552f", "#40352f", "side", "beard"],
    "ui-ux-designer": ["#c98d63", "#6b2f1d", "#e0a526", "#2f4a4a", "long", "scarf"], "product-strategist": ["#6f452d", "#171210", "#2a8a89", "#d8cbb0", "curls", null],
    "security-cost-auditor": ["#ecc6a6", "#33363b", "#4b4f57", "#23262b", "hood", null], "operations": ["#b97a50", "#201815", "#d4573a", "#3a4150", "cap", "badge"]};

  // Where each person belongs, from the state that the record gives. mark: how sure the drawing may look.
  function plan(m) {
    let sofa = 0;
    return m.team.map((a, k) => {
      const desk = { key: a.key, state: a.state, planned: !!a.planned, x: DESKS[a.key][0], y: DESKS[a.key][1] - 0.8, pose: "sit", spot: "desk", mark: "sure", screen: false };
      if (a.state === "working") return { ...desk, pose: "type", screen: true };
      if (a.state === "testing" || a.state === "reviewing") return { ...desk, pose: "check", screen: true };
      if (a.state === "unverified" || a.state === "stalled") return { ...desk, mark: "unsure" };
      const near = { ...desk, pose: "stand", x: YOU[0] - 1.9, y: YOU[1] + 0.7 + (k % 3) * 0.55, spot: "you" };
      if (a.state === "blocked") return near;
      if (a.state === "waiting") return m.office.title === "Waiting for you" ? near : { ...desk, pose: "stand", x: 8.1 + (k % 2), y: 5.3, spot: "meeting" };
      if (a.state === "quota") return { ...desk, pose: "stand", x: 13.4, y: 5.4, spot: "clock" };
      if (a.recent || a.state === "completed" || a.state === "recovering") return desk;
      const n = sofa++, [x, y] = LOUNGE[n];
      return { ...desk, x, y, pose: n < SOFA ? "lounge" : "stand", spot: "lounge" };
    });
  }

  // Time alone moves nobody. With the same records as before, or when it is unsure, a person stays where seen last; only outline, screen and plate change.
  // walk is false where the clock, not a record, explains the new place (a day without work: desk to lounge).
  function keep(s, home, same) {
    if (!home) return { ...s, walk: false };
    if (same || s.mark === "unsure") return { ...s, x: home.x, y: home.y, spot: home.spot, pose: home.spot === "desk" && s.spot === "desk" ? s.pose : home.pose === "type" || home.pose === "check" ? "sit" : home.pose, walk: false };
    return { ...s, walk: !(["available", "completed"].includes(s.state) && ["available", "completed"].includes(home.state)) };
  }

  // From one spot to another along the aisles, never through furniture.
  function route(a, b) {
    if (a.x === b.x && a.y === b.y) return [[a.x, a.y]];
    const aisle = p => p.y < 4.6 ? 4.2 : p.y < 7.6 ? 8 : 8, out = p => p.spot === "desk" || p.spot === "visit" ? [[p.x + 1.25, p.y], [p.x + 1.25, aisle(p)]] : [[p.x, aisle(p)]];
    const there = [[a.x, a.y], ...out(a)], back = [[b.x, b.y], ...out(b)].reverse(), cross = 6.6;
    const ya = there[there.length - 1][1], yb = back[0][1];
    return [...there, ...(ya === yb ? [] : [[cross, ya], [cross, yb]]), ...back].filter((p, k, all) => !k || p[0] !== all[k - 1][0] || p[1] !== all[k - 1][1]);
  }

  function mount(svg, tags, team, pick) {
    const NS = "http://www.w3.org/2000/svg", still = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const mk = (tag, attrs, ...kids) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); e.append(...kids); return e; };
    const pts = list => list.map(p => at(...p).map(n => n.toFixed(1)).join(",")).join(" ");
    const face = (cls, ...p) => mk("polygon", { class: cls, points: pts(p) });
    // A block: top, left side (towards the viewer's left) and right side. c names a colour in board.css.
    const box = (c, x, y, z, w, d, h) => mk("g", {}, face(c + "-t", [x, y, z + h], [x + w, y, z + h], [x + w, y + d, z + h], [x, y + d, z + h]),
      face(c + "-l", [x, y + d, z + h], [x + w, y + d, z + h], [x + w, y + d, z], [x, y + d, z]), face(c + "-r", [x + w, y, z + h], [x + w, y + d, z + h], [x + w, y + d, z], [x + w, y, z]));
    const disc = (cls, x, y, z, r) => { const [cx, cy] = at(x, y, z); return mk("ellipse", { class: cls, cx, cy, rx: r * U * 1.22, ry: r * U * 0.71 }); };
    const floorText = (t, x, y, cls = "zone") => { const [e, f] = at(x, y); return mk("text", { class: cls, transform: "matrix(.866 .5 -.866 .5 " + e.toFixed(1) + " " + f.toFixed(1) + ")" }, t); };
    const things = mk("g", {}), sorted = [];
    const put = (depth, node) => { sorted.push({ depth, node }); return node; };

    // Shell
    const [RX, RY] = ROOM;
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    svg.append(face("slab-l", [0, RY, 0], [RX, RY, 0], [RX, RY, -0.35], [0, RY, -0.35]), face("slab-r", [RX, 0, 0], [RX, RY, 0], [RX, RY, -0.35], [RX, 0, -0.35]), face("floor", [0, 0], [RX, 0], [RX, RY], [0, RY]));
    for (let y = 0.6; y < RY; y += 0.6) svg.append(mk("polyline", { class: "plank", points: pts([[0, y], [RX, y]]) }));
    svg.append(face("wall-b", [0, 0, 0], [RX, 0, 0], [RX, 0, 2.9], [0, 0, 2.9]), face("wall-a", [0, 0, 0], [0, RY, 0], [0, RY, 2.9], [0, 0, 2.9]),
      face("cap", [0, 0, 2.9], [RX, 0, 2.9], [RX, -0.18, 2.9], [-0.18, -0.18, 2.9], [-0.18, RY, 2.9], [0, RY, 2.9]));
    const onB = (cls, x, w, z, h) => face(cls, [x, 0, z + h], [x + w, 0, z + h], [x + w, 0, z], [x, 0, z]), onA = (cls, y, w, z, h) => face(cls, [0, y, z + h], [0, y + w, z + h], [0, y + w, z], [0, y, z]);
    for (const x of [6.2, 8.4, 10.6]) svg.append(onB("frame", x, 1.9, 0.95, 1.55), onB("glass", x + 0.08, 0.83, 1.03, 1.39), onB("glass", x + 0.99, 0.83, 1.03, 1.39));
    svg.append(onA("door", 8.6, 1.15, 0, 2.2), onA("frame", 1.0, 4.4, 0.85, 1.7), onA("board", 1.08, 4.24, 0.93, 1.54));
    const cards = mk("g", {}), clock = mk("g", {}), light = {}, person = {}, lamp = {};
    svg.append(cards, clock);
    // Rugs and names of the departments
    for (const k of KEYS) { const [x, y, zone] = DESKS[k]; svg.append(face("rug", [x - 1.25, y - 1.5], [x + 1.25, y - 1.5], [x + 1.25, y + 0.95], [x - 1.25, y + 0.95]), floorText(zone, x - 1.15, y + 0.85)); }
    svg.append(disc("rug", 8.6, 6.3, 0, 1.75), floorText("Meeting", 6.75, 7.9), face("rug", [9.5, 7.1], [14.6, 7.1], [14.6, 11.2], [9.5, 11.2]), floorText("Lounge", 9.7, 11.05), face("rug-you", [12.1, 0.9], [14.8, 0.9], [14.8, 3.7], [12.1, 3.7]), floorText("Founder", 12.25, 3.6));

    // Furniture
    for (const k of KEYS) {
      const [x, y] = DESKS[k], g = mk("g", { class: "desk" });
      put(x + y - 1.45, mk("g", {}, box("chair", x - 0.28, y - 1.2, 0.42, 0.56, 0.1, 0.75)));
      g.append(box("leg", x - 0.9, y - 0.38, 0, 0.09, 0.76, 0.7), box("leg", x + 0.81, y - 0.38, 0, 0.09, 0.76, 0.7), box("wood", x - 1, y - 0.42, 0.7, 2, 0.84, 0.07));
      const lid = face("lid", [x - 0.34, y + 0.02, 1.2], [x + 0.34, y + 0.02, 1.2], [x + 0.34, y + 0.1, 0.78], [x - 0.34, y + 0.1, 0.78]), [mx, my] = at(x, y + 0.06, 0.99);
      light[k] = mk("circle", { class: "mark", cx: mx, cy: my, r: 3 });
      const [lx, ly] = at(x + 0.8, y - 0.15, 0.77);
      lamp[k] = mk("g", { class: "lamp" }, mk("ellipse", { class: "glow", cx: lx - 14, cy: ly + 1, rx: 20, ry: 9 }), mk("path", { class: "arm", d: "M" + lx + " " + ly + "l-2 -17l-8 -5" }), mk("path", { class: "shade", d: "M" + (lx - 6) + " " + (ly - 26) + "l-10 5l3 5l10 -5z" }));
      g.append(lid, light[k], lamp[k], own(k, x, y));
      put(x + y, g);
    }
    function own(k, x, y) {  // one thing on each desk that belongs to the trade
      const g = mk("g", {});
      if (k === "project-lead") g.append(box("paper", x - 0.85, y - 0.1, 0.77, 0.4, 0.3, 0.1), box("accent", x - 0.8, y - 0.05, 0.87, 0.3, 0.2, 0.03));
      if (k === "developer") g.append(box("dark", x - 0.88, y - 0.15, 0.77, 0.34, 0.34, 0.34), box("green", x - 0.8, y - 0.05, 1.11, 0.12, 0.12, 0.05));
      if (k === "qa-engineer") for (const [d, c] of [[0, "green"], [0.17, "amber"], [0.34, "red"]]) g.append(box(c, x - 0.88 + d, y, 0.77, 0.1, 0.1, 0.3));
      if (k === "systems-architect") g.append(box("paper", x - 0.92, y - 0.2, 0.77, 0.55, 0.5, 0.03), box("stone", x - 0.85, y - 0.12, 0.8, 0.2, 0.2, 0.42), box("stone", x - 0.6, y + 0.04, 0.8, 0.16, 0.16, 0.24));
      if (k === "ui-ux-designer") ["amber", "red", "teal", "accent"].forEach((c, n) => g.append(box(c, x - 0.92 + n * 0.14, y + 0.02 - n * 0.05, 0.77 + n * 0.02, 0.3, 0.2, 0.02)));
      if (k === "product-strategist") g.append(disc("teal-t", x - 0.7, y + 0.05, 0.98, 0.17), mk("path", { class: "arm", d: "M" + at(x - 0.7, y + 0.05, 0.8).join(" ") + "v6" }));
      if (k === "security-cost-auditor") g.append(box("dark", x - 0.9, y - 0.15, 0.77, 0.45, 0.4, 0.42), disc("amber-t", x - 0.55, y + 0.26, 0.98, 0.06));
      if (k === "operations") g.append(box("dark", x - 0.9, y, 0.77, 0.6, 0.1, 0.42));
      return g;
    }
    const rack = mk("g", {}, box("dark", 0.35, 9.9, 0, 0.8, 0.9, 2.1)), pulse = [];
    for (let n = 0; n < 6; n++) { const [cx, cy] = at(1.15, 10.5, 0.4 + n * 0.28); const c = mk("circle", { class: "led", cx, cy, r: 2 }); pulse.push(c); rack.append(face("slot", [1.15, 10, 0.34 + n * 0.28], [1.15, 10.7, 0.34 + n * 0.28], [1.15, 10.7, 0.32 + n * 0.28], [1.15, 10, 0.32 + n * 0.28]), c); }
    put(10.9, rack);
    const [px, py] = at(8.6, 6.3);
    put(14.9, mk("g", {}, mk("rect", { class: "pole", x: px - 4, y: py - 28, width: 8, height: 28 }), disc("wood-l", 8.6, 6.3, 0.68, 0.98), disc("wood-t", 8.6, 6.3, 0.75, 0.98)));
    for (const [x, y] of [[7.1, 6.3], [8.6, 7.75], [10.1, 6.3]]) put(x + y, mk("g", {}, box("cloth", x - 0.24, y - 0.24, 0, 0.48, 0.48, 0.45)));
    put(18.2, mk("g", {}, box("sofa", 9.55, 8.2, 0, 0.2, 1.15, 0.62), box("sofa", 9.75, 8.2, 0, 3.3, 0.3, 0.95), box("sofa", 9.75, 8.5, 0, 3.3, 0.85, 0.45)));
    put(21.6, box("wood", 10.3, 10, 0.3, 1.7, 0.75, 0.08));
    put(23.4, mk("g", {}, box("wood", 14.1, 7.3, 0, 0.6, 2.9, 0.95), box("dark", 14.2, 7.5, 0.95, 0.4, 0.45, 0.5), box("paper", 14.3, 8.4, 0.95, 0.14, 0.14, 0.16), box("red", 14.3, 8.8, 0.95, 0.14, 0.14, 0.16)));
    const plant = (x, y, s = 1) => { const [cx, cy] = at(x, y, 0.42); return put(x + y, mk("g", {}, box("clay", x - 0.2, y - 0.2, 0, 0.4, 0.4, 0.42), ...[[-11, -12, -34], [0, -18, 0], [11, -12, 34], [-6, -24, -14], [7, -25, 16]].map(([a, b, r]) =>
      mk("ellipse", { class: r % 4 ? "leaf-a" : "leaf-b", cx: cx + a * s, cy: cy + b * s, rx: 6 * s, ry: 15 * s, transform: "rotate(" + r + " " + (cx + a * s) + " " + (cy + b * s) + ")" })))); };
    plant(0.7, 0.7, 1.2); plant(14.4, 0.6, 1.2); plant(6.7, 4.75); plant(14.4, 6.6); plant(6.9, 10.9);
    // The founder's desk: the tray shows how many decisions wait
    const tray = mk("g", {}), you = mk("g", { class: "you" }, box("walnut", YOU[0] - 1.1, YOU[1] - 0.45, 0, 2.2, 0.9, 0.78), tray);
    you.addEventListener("click", () => pick("you"));
    put(YOU[0] + YOU[1] - 1.5, box("chair", YOU[0] - 0.3, YOU[1] - 1.3, 0.4, 0.6, 0.12, 1));
    put(YOU[0] + YOU[1], you);

    // People: a flat figure, feet at (0, 0)
    function figure(k) {
      const [skin, hair, cloth, legs, cut, extra] = LOOKS[k], p = (d, fill, more) => mk("path", { d, fill, ...more }), c = (cx, cy, r, fill) => mk("circle", { cx, cy, r, fill });
      const head = mk("g", { class: "head" });
      if (cut === "long") head.append(p("M-10 -57q0 -12 10 -12t10 12v15h-20z", hair));
      if (cut === "bun") head.append(c(0, -70, 5, hair));
      if (cut === "curls") for (const [x, y] of [[-8, -62], [-4, -68], [4, -68], [8, -62], [-10, -56], [10, -56]]) head.append(c(x, y, 5, hair));
      if (cut === "hood") head.append(p("M-12 -48q-2 -23 12 -23t12 23z", cloth));
      head.append(c(0, -57, 9, skin));
      if (cut === "hood") head.append(p("M-9 -57q0 -10 9 -10t9 10q-4 -5 -9 -5t-9 5z", hair));
      else if (cut === "cap") head.append(p("M-9.5 -58q0 -10 9.5 -10t9.5 10z", cloth), p("M-9 -59h15l5 3h-20z", "#8f3522"));
      else if (cut === "side") head.append(p("M-9.5 -57q-1 -11 10 -11q9 0 9 9q-7 1 -12 -4q-2 4 -7 6z", hair));
      else if (cut === "messy") head.append(p("M-9.5 -57l-1 -6l4 -1l0 -4l5 1l3 -3l4 3l4 0l0 5l2 5q-6 -4 -11 -3q-6 -1 -10 3z", hair));
      else head.append(p("M-9.5 -57q0 -11 9.5 -11t9.5 11q-4 -5 -9.5 -5t-9.5 5z", hair));
      head.append(c(-3.2, -56, 1.1, "#231c18"), c(3.6, -56, 1.1, "#231c18"));
      if (extra === "glasses") head.append(mk("path", { d: "M-6.4 -56a3 3 0 1 0 6 0a3 3 0 1 0 -6 0M.6 -56a3 3 0 1 0 6 0a3 3 0 1 0 -6 0", fill: "none", stroke: "#f6d98a", "stroke-width": 1.2 }));
      if (extra === "beard") head.append(p("M-7 -53q7 6 14 0q0 8 -7 8t-7 -8z", hair));
      if (extra === "headphones") head.append(mk("path", { d: "M-10 -57q0 -12 10 -12t10 12", fill: "none", stroke: "#22262b", "stroke-width": 2.4 }), p("M-12 -60h4v8h-4zM8 -60h4v8h-4z", "#e0a526"));
      const body = mk("g", { class: "body" }, p("M-11 -22v-16q0 -9 11 -9t11 9v16q-11 5 -22 0z", cloth));
      if (extra === "tie") body.append(p("M-4 -47l4 5l4 -5l-2 -1h-4z", "#f4efe2"), p("M-1.5 -42h3l1 10l-2.500 3l-2.500 -3z", "#d4573a"));
      if (extra === "scarf") body.append(p("M-8 -47q8 6 16 0v4q-8 5 -16 0z", "#d4573a"));
      if (extra === "badge") body.append(p("M3 -38h5v6h-5z", "#f4efe2"));
      if (cut === "hood") body.append(p("M-7 -30h14v6h-14z", "#3c4047"));
      return mk("g", { class: "figure" }, mk("ellipse", { class: "shadow", cx: 0, cy: 0, rx: 14, ry: 6 }), mk("g", { class: "leg one" }, p("M-8 -24h7v23h-7z", legs), p("M-9 -3h9v4h-9z", "#1f1d1b")), mk("g", { class: "leg two" }, p("M1 -24h7v23h-7z", legs), p("M1 -3h9v4h-9z", "#1f1d1b")),
        body, mk("g", { class: "hand one" }, p("M-14 -39q3 -4 5 0l1 14h-6z", cloth), c(-10.5, -24, 2.8, skin)), mk("g", { class: "hand two" }, p("M14 -39q-3 -4 -5 0l-1 14h6z", cloth), c(10.5, -24, 2.8, skin)), head);
    }
    team.forEach(([key, call, role]) => {
      const node = mk("g", { class: "person" }, figure(key)), tag = document.createElement("button");
      node.addEventListener("click", () => pick(key));
      tag.className = "tag"; tag.value = "see-" + key; tag.onclick = () => pick(key);
      const name = document.createElement("b"), state = document.createElement("span");
      name.append(call); tag.append(name, state); tag.title = role;
      tags.append(tag);
      person[key] = { key, node, tag, state, name: call + ", " + role, spot: null, depth: 0, walk: null };
      sorted.push(person[key]);
    });
    const yours = document.createElement("button");
    yours.className = "tag you"; yours.value = "see-you"; yours.onclick = () => pick("you"); tags.append(yours);
    svg.append(things);
    sorted.filter(s => !s.key).sort((a, b) => a.depth - b.depth).forEach(s => things.append(s.node));
    const fixed = sorted.filter(s => !s.key).sort((a, b) => a.depth - b.depth);
    const label = (tag, x, y, z) => { const [sx, sy] = at(x, y, z); tag.style.left = (sx / W * 100).toFixed(2) + "%"; tag.style.top = (sy / H * 100).toFixed(2) + "%"; };
    label(yours, YOU[0], YOU[1], 1.55);
    function apart() {  // people may stand close or in one place; their plates are moved down until each can be read
      if (!yours.getBoundingClientRect) return;  // nothing is laid out, as in the tests
      const plates = [yours, ...Object.values(person).map(p => p.tag)], done = [];
      for (const t of plates) t.style.marginTop = "";
      for (const [t, r] of plates.map(t => [t, t.getBoundingClientRect()]).sort((a, b) => a[1].top - b[1].top)) {
        let top = r.top, hit;
        while ((hit = done.find(d => r.left < d.right && d.left < r.right && top < d.bottom && d.top < top + r.height))) top = hit.bottom + 1;
        if (top !== r.top) t.style.marginTop = top - r.top + "px";
        done.push({ left: r.left, right: r.right, top, bottom: top + r.height });
      }
    }
    if (window.addEventListener) window.addEventListener("resize", apart);

    function stand(p, x, y) {  // the drawing order follows the depth, so that people pass behind and before furniture
      const lift = p.pose === "lounge" ? 0.3 : p.pose === "stand" ? 0 : 0.12, [sx, sy] = at(x, y, lift), depth = x + y + (p.pose === "lounge" ? 0.4 : 0), next = fixed.find(f => f.depth > depth) || null;
      p.node.setAttribute("transform", "translate(" + sx.toFixed(1) + " " + sy.toFixed(1) + ")");
      if (p.before !== next || !p.placed) { things.insertBefore(p.node, next && next.node); p.before = next; p.placed = true; }
      p.x = x; p.y = y; label(p.tag, x, y, lift + 1.9);
    }
    const pose = (p, name) => { p.pose = name; p.node.setAttribute("class", "person " + name + " " + p.mark); };

    let frame = 0, last = 0, record = null;
    function step(t) {
      frame = 0;
      if (document.visibilityState === "hidden") return settle();
      const dt = Math.min(0.1, Math.max(0, (t - last) / 1000)); last = t;
      let going = false;
      for (const p of Object.values(person)) if (p.walk) {
        let left = dt * 2.6;
        while (p.walk && left > 0) {
          const [x, y] = p.walk[0], dx = x - p.x, dy = y - p.y, far = Math.hypot(dx, dy);
          if (far > left) { p.node.setAttribute("data-way", dx - dy < 0 ? "left" : "right"); stand(p, p.x + dx / far * left, p.y + dy / far * left); left = 0; }
          else { left -= far; stand(p, x, y); p.walk.shift(); if (!p.walk.length) { p.walk = null; pose(p, p.goal.pose); stand(p, p.goal.x, p.goal.y); if (p.then) { const f = p.then; p.then = null; p.wait = setTimeout(f, 1200); } } }
        }
        going = going || !!p.walk;
      }
      apart();
      if (going || Object.values(person).some(p => p.walk)) frame = requestAnimationFrame(step);
    }
    const run = () => { if (!frame) { last = performance.now(); frame = requestAnimationFrame(step); } };
    function settle() { for (const p of Object.values(person)) clearTimeout(p.wait); for (const p of Object.values(person)) if (p.home && (p.walk || p.then || p.goal !== p.home)) { p.walk = null; p.then = null; pose(p, p.home.pose); p.goal = p.home; stand(p, p.home.x, p.home.y); } apart(); }
    function go(p, goal, then = null) {
      const from = { ...(p.goal || goal), x: p.x, y: p.y };
      p.goal = goal; p.then = then;
      p.walk = route(from, goal).slice(1);
      if (!p.walk.length) { p.walk = null; pose(p, goal.pose); if (then) { p.then = null; then(); } return; }
      pose(p, "stand"); p.node.setAttribute("class", "person walk " + p.mark); run();
    }

    // Shows a state. id: names the records behind it. handovers: [from, to] for each new record that passed the work on; those people walk over and back, one after another.
    // move: false puts everybody in place at once. id null: a replay. Its places are never taken for where somebody was seen last (p.seen).
    function show(m, { handovers = [], move = true, when = null, id = null } = {}) {
      const spots = plan(m).map(s => id === null ? keep(s, person[s.key].home, false) : (person[s.key].seen = keep(s, person[s.key].seen, id === record))), walks = move && !still() && document.visibilityState !== "hidden";
      for (const s of spots) {
        const p = person[s.key], word = (typeof Board !== "undefined" ? Board.word(s.state) : s.state) + (s.planned ? ", planned" : ""), here = p.home && p.home.x === s.x && p.home.y === s.y;
        p.mark = s.mark; p.tag.className = "tag " + s.state; p.state.textContent = word; p.tag.setAttribute("aria-label", p.name + ": " + word);
        light[s.key].setAttribute("class", "mark " + (s.screen ? "on" : "")); lamp[s.key].setAttribute("class", "lamp " + (s.screen ? "on" : ""));
        p.home = s;
        if (!p.placed || !walks || (!here && !s.walk)) { clearTimeout(p.wait); p.walk = null; p.then = null; p.goal = s; p.x = s.x; p.y = s.y; pose(p, s.pose); stand(p, s.x, s.y); }
        else if (here && !p.walk) { p.goal = s; pose(p, s.pose); }
        else if (!here) go(p, s);
      }
      if (id !== null) record = id;
      const relay = ([first, ...rest]) => {
        if (!first) return;
        const p = person[first[0]], [x, y] = DESKS[first[1]];
        go(p, { ...p.home, x: x + 0.35, y: y + 1.05, pose: "stand", spot: "aisle" }, () => go(p, p.home, () => relay(rest)));
      };
      if (walks) relay(handovers.filter(h => h.every(k => Object.hasOwn(DESKS, k))));
      const n = m.attention ? m.attention.length : 0;  // null: a replay, for which it is not on record
      yours.replaceChildren(Object.assign(document.createElement("b"), { textContent: "You" }), Object.assign(document.createElement("span"), { textContent: n ? n + (n === 1 ? " decision waits" : " things wait") : !m.attention ? "not on record" : ["Reading failed", "Not up to date"].includes(m.office.title) ? "unknown" : "nothing waits" }));
      yours.className = "tag you" + (n ? " waits" : "");
      tray.replaceChildren(...Array.from({ length: Math.min(n, 6) }, (_, k) => box("paper", YOU[0] - 0.8, YOU[1] - 0.2, 0.78 + k * 0.06, 0.55, 0.42, 0.04)));
      const cols = [m.queue.length, m.office.active.length, m.office.review.length, m.office.blocked.length], paint = ["amber-t", "green-t", "teal-t", "red-t"];
      cards.replaceChildren(...cols.flatMap((c, k) => [onA("rule", 1.25 + k * 1.02, 0.8, 2.22, 0.05), ...Array.from({ length: Math.min(c, 4) }, (_, n) => onA(paint[k], 1.32 + k * 1.02, 0.62, 1.9 - n * 0.28, 0.2))]));
      const d = new Date(+(when || Date.now()) + 8 * 3600000), hand = (a, r) => { const [cx, cy] = at(4.9, 0, 2.05); return mk("path", { class: "hand", d: "M" + cx + " " + cy + "l" + (Math.sin(a) * r * C).toFixed(1) + " " + (Math.sin(a) * r * 0.5 - Math.cos(a) * r).toFixed(1) }); };
      const round = Array.from({ length: 24 }, (_, k) => { const a = k * Math.PI / 12; return [4.9 + Math.sin(a) * 0.42, 0, 2.05 + Math.cos(a) * 0.42]; });
      clock.replaceChildren(face("dial", ...round), hand(d.getUTCHours() * Math.PI / 6 + d.getUTCMinutes() * Math.PI / 360, 9), hand(d.getUTCMinutes() * Math.PI / 30, 14));
      const tone = { working: "good", testing: "good", reviewing: "good", waiting: "info", idle: "", blocked: "bad", stalled: "bad" }[m.office.state] ?? "warn";
      pulse.forEach(c => c.setAttribute("class", "led " + tone));
      apart();
    }
    return { show, settle, chosen: key => { for (const p of Object.values(person)) p.node.setAttribute("data-chosen", p.key === key ? "yes" : "no"); }, moving: () => !!frame, person };
  }
  return { DESKS, YOU, LOUNGE, ROOM, plan, keep, route, mount };
})();
if (typeof module !== "undefined") module.exports = Scene;
