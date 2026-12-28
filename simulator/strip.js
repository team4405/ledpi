// The drawing of the strip. Every section is drawn at its place in the layout.

// The most of the drawing's longer side that one LED may cover.
const LARGEST_LED = 0.03;

// How much of the space between two LEDs one LED may cover, so they don't touch.
const FILLED_SPACE = 0.9;

const distance = ([x1, y1], [x2, y2]) => Math.hypot(x2 - x1, y2 - y1);

/**
 * Find a section's place, in the layout's own units: a point for each LED, a
 * point for its name, and which way its LEDs run ("up", "across" or "around").
 */
function findPlace({ name, leds, start, end, center, radius }) {
  if (start && end) {
    const [right, up] = [end[0] - start[0], end[1] - start[1]];
    const pointAlong = (part) => [start[0] + part * right, start[1] + part * up];
    return {
      points: Array.from({ length: leds }, (_, led) => pointAlong(leds > 1 ? led / (leds - 1) : 0)),
      namePoint: pointAlong(0.5),
      runs: Math.abs(up) > Math.abs(right) ? "up" : "across",
    };
  }
  if (center && radius) {
    return {
      points: Array.from({ length: leds }, (_, led) => {
        const angle = (2 * Math.PI * led) / leds;
        return [center[0] + radius * Math.sin(angle), center[1] + radius * Math.cos(angle)];
      }),
      namePoint: center,
      runs: "around",
    };
  }
  throw new Error(
    `The section '${name}' needs a place in season/layout.py: ` +
      "a start and an end for a line, or a center and a radius for a ring.",
  );
}

/** Choose which way to move a name off its LEDs: toward the middle of the drawing. */
function findNameMove({ namePoint: [x, y], runs }, [middleX, middleY]) {
  if (runs === "up") return [x > middleX ? -1 : 1, 0];
  if (runs === "across") return [0, y > middleY ? 1 : -1];
  return [0, 0]; // A ring's name stays in its center.
}

/** Move each name that is over another one down, until it is under it. */
function spreadNames(labels) {
  const placed = [];
  for (const label of labels) {
    label.style.marginBlockStart = "";
    const { left, right, top, bottom } = label.getBoundingClientRect();
    let down = 0;
    for (const other of placed.toSorted((one, two) => one.top - two.top)) {
      const isBeside = right <= other.left || left >= other.right;
      const isAboveOrBelow = bottom + down <= other.top || top + down >= other.bottom;
      if (!isBeside && !isAboveOrBelow) down = other.bottom - top;
    }
    label.style.marginBlockStart = `${down}px`;
    placed.push({ left, right, top: top + down, bottom: bottom + down });
  }
}

/**
 * Draw every LED in the layout, all dark.
 *
 * Return a function that paints them. Give it one [red, green, blue] for every
 * LED in wiring order, or nothing to make them all dark.
 */
export function drawStrip(drawing, layout) {
  const places = layout.map((section) => ({ ...section, ...findPlace(section) }));

  const all = places.flatMap(({ points }) => points);
  const [left, right] = [Math.min(...all.map(([x]) => x)), Math.max(...all.map(([x]) => x))];
  const [low, high] = [Math.min(...all.map(([, y]) => y)), Math.max(...all.map(([, y]) => y))];
  const largest = LARGEST_LED * Math.max(right - left, high - low) || 1;
  const width = right - left + largest;
  const height = high - low + largest;
  drawing.style.aspectRatio = `${width} / ${height}`;
  drawing.style.setProperty("--ratio", width / height); // The stylesheet limits its height.

  const put = (element, [x, y]) => {
    element.style.left = `${(100 * (x - left + largest / 2)) / width}%`;
    element.style.top = `${(100 * (high - y + largest / 2)) / height}%`;
  };

  const sections = places.map((section) => {
    const { name, leds, points } = section;
    const group = document.createElement("div");
    group.setAttribute("role", "img");

    const spacing = leds > 1 ? distance(points[0], points[1]) : Infinity;
    const size = Math.min(largest, FILLED_SPACE * spacing);
    const lights = points.map((point) => {
      const light = document.createElement("span");
      light.className = "led";
      light.style.inlineSize = `${(100 * size) / width}%`;
      put(light, point);
      return light;
    });

    const label = document.createElement("span");
    label.className = "name";
    label.textContent = name;
    put(label, section.namePoint);
    const move = findNameMove(section, [(left + right) / 2, (low + high) / 2]);
    // -50% centers the name on its point. 0% or -100% puts it all on one side.
    label.style.translate = move.map((way) => `${50 * way - 50}%`).join(" ");

    group.append(...lights, label);
    drawing.append(group);
    return { name, group, lights, label };
  });

  const paint = (colors = all.map(() => [0, 0, 0])) => {
    let first = 0;
    for (const { name, group, lights } of sections) {
      const shown = colors
        .slice(first, first + lights.length)
        .map(([red, green, blue]) => `rgb(${red}, ${green}, ${blue})`);
      lights.forEach((light, index) => {
        light.style.backgroundColor = shown[index];
      });
      const summary = new Set(shown).size === 1 ? `all ${shown[0]}` : "more than one color";
      group.setAttribute("aria-label", `${name}, ${lights.length} LEDs, ${summary}`);
      first += lights.length;
    }
  };
  paint();
  // A smaller drawing has less room between the names, but they keep their size.
  const labels = sections.map(({ label }) => label);
  new ResizeObserver(() => spreadNames(labels)).observe(drawing);
  return paint;
}
