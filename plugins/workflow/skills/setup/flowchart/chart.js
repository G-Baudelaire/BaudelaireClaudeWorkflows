(() => {
  const { kinds, commands, routes } = JSON.parse(document.getElementById("flowchart-data").textContent);
  const find = (name) => document.querySelector(`#flowchart ${name}`);
  const [chart, details, back, forward] = [".chart", ".details", ".back", ".forward"].map(find);
  const steps = new Map(routes.flatMap((route) => route.steps.map((step) => [step.id, { ...step, route }])));
  const visited = [];
  const boxes = new Map();
  let selected;

  function start() {
    find(".routes").append(...routes.map(createRouteButton));
    back.addEventListener("click", goBack);
    forward.addEventListener("click", () => selected.next.length && visit(selected.next[0].to));
    new ResizeObserver(drawArrows).observe(chart);
    select(routes[0].steps[0].id);
  }

  function visit(id) {
    if (id === selected.id) return;
    visited.push(selected.id);
    select(id);
    boxes.get(id).scrollIntoView({ block: "nearest" });
  }

  function goBack() {
    if (!visited.length) return;
    select(visited.pop());
    boxes.get(selected.id).scrollIntoView({ block: "nearest" });
  }

  function select(id) {
    const step = steps.get(id);
    if (step.route !== selected?.route) showRoute(step.route);
    selected = step;
    boxes.forEach((box, name) => mark(box, "aria-current", name === id && "step"));
    back.setAttribute("aria-disabled", !visited.length);
    forward.setAttribute("aria-disabled", !step.next.length);
    showDetails(step);
    drawArrows();
  }

  function mark(element, name, value) {
    if (value) element.setAttribute(name, value);
    else element.removeAttribute(name);
  }

  function showRoute(route) {
    find(".summary").replaceChildren(...format(route.summary));
    find(".routes").childNodes.forEach((button) => button.setAttribute("aria-pressed", button.value === route.id));
    boxes.clear();
    const ordered = [...route.steps].sort((a, b) => a.row - b.row || a.column.localeCompare(b.column));
    ordered.forEach((step) => boxes.set(step.id, createBox(step)));
    chart.replaceChildren(...boxes.values());
  }

  function create(tag, className, ...content) {
    const element = document.createElement(tag);
    element.className = className;
    element.append(...content);
    return element;
  }

  function createButton(className, action, ...content) {
    const button = create("button", className, ...content);
    button.type = "button";
    button.addEventListener("click", action);
    return button;
  }

  function createRouteButton(route) {
    const button = createButton("", () => visit(route.steps[0].id), route.name);
    button.value = route.id;
    return button;
  }

  function createBox(step) {
    const box = createButton(`step kind-${step.kind}`, () => visit(step.id), createKind(step), step.title);
    box.style.gridArea = `${step.row} / ${step.column === "main" ? 1 : 2}`;
    return box;
  }

  function createKind(step) {
    return create("span", `kind kind-${step.kind}`, kinds[step.kind]);
  }

  function format(text) {
    return text.split("`").map((part, index) => (index % 2 ? create("code", "", part) : part));
  }

  function showDetails(step) {
    const title = create("h3", "", step.title);
    title.tabIndex = -1;
    details.replaceChildren(createKind(step), title, ...describe("What happens", step.runs));
    (step.commands ?? []).forEach((name) => details.append(...describeCommands(name, step.only_without)));
    const failing = { check: "If it fails", start: "Exceptions" }[step.kind] ?? "If something goes wrong";
    if (step.fails) details.append(...describe(failing, step.fails));
    details.append(create("h4", "", "Where it goes next"), ...createChoices(step));
    details.parentElement.scrollTop = 0;
  }

  function describe(heading, text) {
    return [create("h4", "", heading), create("p", "", ...format(text))];
  }

  function describeCommands(name, replacement) {
    const heading = create("h4", "", "This repo's ", create("code", "", name));
    if (commands[replacement]?.length) {
      return [heading, create("p", "", "Not run here, because ", create("code", "", replacement), " is set.")];
    }
    if (!commands[name].length) return [heading, create("p", "", "None is set, so nothing runs here.")];
    return [heading, create("ul", "", ...commands[name].map((line) => create("li", "", create("code", "", line))))];
  }

  function createChoices(step) {
    const choices = step.next.map(({ to, label }) => createChoice(to, `${label ? `${label}: ` : ""}${steps.get(to).title}`));
    if (step.see) {
      const { route } = steps.get(`${step.see}-start`);
      choices.push(createChoice(route.steps[0].id, `See the route: ${route.name}`));
    }
    return choices.length ? choices : [create("p", "", "This route ends here.")];
  }

  function createChoice(id, text) {
    return createButton("", () => { visit(id); details.querySelector("h3").focus({ preventScroll: true }); }, text);
  }

  function drawArrows() {
    chart.querySelectorAll("svg, .label").forEach((old) => old.remove());
    const drawing = createShape("svg", { "aria-hidden": "true" });
    chart.prepend(drawing);
    const arrows = selected.route.steps.flatMap((step) => step.next.map((arrow) => ({ from: step, ...arrow })));
    arrows.sort((a, b) => isChosen(a) - isChosen(b));
    arrows.forEach((arrow) => drawArrow(drawing, arrow));
  }

  function isChosen({ from }) {
    return from.id === selected.id;
  }

  function createShape(tag, attributes) {
    const shape = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.entries(attributes).forEach(([name, value]) => shape.setAttribute(name, value));
    return shape;
  }

  function drawArrow(drawing, { from, to, label }) {
    const chosen = isChosen({ from }) ? " chosen" : "";
    const { points, place } = findPath(from, steps.get(to));
    const group = createShape("g", { class: `arrow${chosen}` });
    group.append(createShape("path", { d: `M${points.join("L")}` }), createShape("path", { class: "head", d: describeHead(points) }));
    drawing.append(group);
    if (label) chart.append(createLabel(label, place, chosen));
  }

  function describeHead(points) {
    const [[x1, y1], [x2, y2]] = points.slice(-2);
    const [x, y] = [Math.sign(x2 - x1) * 5, Math.sign(y2 - y1) * 5];
    return `M${x2},${y2}L${x2 - 2 * x + y},${y2 - 2 * y + x}L${x2 - 2 * x - y},${y2 - 2 * y - x}Z`;
  }

  function createLabel(text, { x, y, shift }, chosen) {
    const label = create("span", `label${chosen}`, text);
    label.setAttribute("aria-hidden", "true");
    Object.assign(label.style, { left: `${x}px`, top: `${y}px`, transform: `translate(${shift}%, -50%)` });
    return label;
  }

  function measure(step) {
    const { offsetLeft: left, offsetTop: top, offsetWidth: width, offsetHeight: height } = boxes.get(step.id);
    return { left, top, right: left + width, bottom: top + height, x: left + width / 2, y: top + height / 2 };
  }

  function findPath(from, to) {
    const [a, b, rows] = [measure(from), measure(to), to.row - from.row];
    if (from.column === to.column) return Math.abs(rows) === 1 ? goStraight(a, b, from.column) : goAround(a, b);
    if (from.column === "main") return goAside(a, b);
    if (rows === 0) return { points: [[a.left, a.y], [b.right, b.y]], place: { x: (a.left + b.right) / 2, y: a.y - 10, shift: -50 } };
    return rows > 0 ? goAhead(a, b) : goBackUp(a, b);
  }

  function goStraight(a, b, column) {
    const [y1, y2] = b.y > a.y ? [a.bottom, b.top] : [a.top, b.bottom];
    const beside = column === "main" ? { x: a.x + 6, shift: 0 } : { x: a.x - 6, shift: -100 };
    return { points: [[a.x, y1], [b.x, y2]], place: { ...beside, y: (y1 + y2) / 2 } };
  }

  function goAround(a, b) {
    return { points: [[a.left, a.y], [6, a.y], [6, b.y], [b.left, b.y]], place: { x: a.left, y: a.bottom + 14, shift: 0 } };
  }

  function goAside(a, b) {
    const lane = b.left - 14;
    const points = a.y === b.y ? [[a.right, a.y], [b.left, b.y]] : [[a.right, a.y], [lane, a.y], [lane, b.y], [b.left, b.y]];
    return { points, place: { x: (a.right + b.left) / 2, y: a.y - 11, shift: -50 } };
  }

  function goAhead(a, b) {
    const [x, y, lane] = [a.left + 14, a.bottom + 14, a.left - 28];
    return { points: [[x, a.bottom], [x, y], [lane, y], [lane, b.y + 12], [b.right, b.y + 12]], place: { x: x + 6, y, shift: 0 } };
  }

  function goBackUp(a, b) {
    const lane = a.right + 12;
    return { points: [[a.right, a.y], [lane, a.y], [lane, b.y + 10], [b.right, b.y + 10]], place: { x: a.right, y: a.top - 14, shift: -100 } };
  }

  start();
})();
