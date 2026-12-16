// Yanıt ağacı: düz listeden ağaç kurma, çözüme giden yol ve tartışma haritası.
// Her yanıt yalnızca kime yazıldığını (parent_id) bilir. Ağaç buradan kurulur.
import { el, svg, icon } from './ui.js';

/** Yanıtları okunma sırasına dizer. Özyineleme yok, bu yüzden çok derin tartışma da sorun olmaz. */
export function order(comments) {
  const children = new Map([[null, []]]);
  for (const c of comments) children.set(c.id, []);
  for (const c of comments) (children.get(c.parent_id) || children.get(null)).push(c);
  const out = [];
  const stack = [...children.get(null)].reverse();
  while (stack.length) {
    const c = stack.pop();
    out.push(c);
    stack.push(...[...children.get(c.id)].reverse());
  }
  return { list: out, children };
}

/** Çözümden başlayıp parent_id zincirini yukarı izler. */
export function pathTo(comments, id) {
  const byId = new Map(comments.map((c) => [c.id, c]));
  const path = new Set();
  for (let c = byId.get(id); c && !path.has(c.id); c = byId.get(c.parent_id)) path.add(c.id);
  return path;
}

const ROW = 27;
const TOP = 18;

export function discussionMap({ comments, author, solutionId, onPick }) {
  const { list } = order(comments);
  const path = pathTo(comments, solutionId);
  const deepest = Math.max(0, ...list.map((c) => c.depth));
  const step = Math.min(17, 112 / (deepest + 1));
  const x = (depth) => 13 + (depth + 1) * step;
  const row = new Map(list.map((c, i) => [c.id, TOP + (i + 1) * ROW]));
  const edge = (c) => {
    const fromX = c.parent_id ? x(c.depth - 1) : 13;
    const fromY = c.parent_id ? row.get(c.parent_id) : TOP;
    const y = row.get(c.id);
    const bend = Math.min(8, step);
    return svg('path', {
      d: `M${fromX} ${fromY}V${y - bend}Q${fromX} ${y} ${fromX + bend} ${y}H${x(c.depth)}`,
      class: path.has(c.id) ? 'edge on' : 'edge',
    });
  };
  const ordered = [...list].sort((a, b) => path.has(a.id) - path.has(b.id)); // yeşil yol üstte kalsın
  const height = TOP + list.length * ROW + 16;
  const drawing = svg(
    'svg',
    { width: 160, height, viewBox: `0 0 160 ${height}`, 'aria-hidden': 'true' },
    ordered.map(edge),
    svg('circle', { cx: 13, cy: TOP, r: 7, class: 'root' }),
    list.map((c) =>
      c.id === solutionId
        ? svg(
            'g',
            { class: 'goal', transform: `translate(${x(c.depth)} ${row.get(c.id)})` },
            svg('circle', { r: 9 }),
            svg('path', { d: 'm-4 .3 2.8 2.8L4.3-3' }),
          )
        : svg('circle', {
            cx: x(c.depth),
            cy: row.get(c.id),
            r: 5,
            class: path.has(c.id) ? 'node on' : 'node',
          }),
    ),
  );
  const names = el(
    'ol',
    { class: 'map-names' },
    el('li', {}, el('button', { type: 'button', style: 'padding-left:30px', onclick: () => onPick(null) }, `${author} sordu`)),
    list.map((c) =>
      el(
        'li',
        {},
        el(
          'button',
          {
            type: 'button',
            'data-map': c.id,
            class: c.id === solutionId ? 'goal-name' : '',
            style: `padding-left:${x(c.depth) + 15}px`,
            onclick: () => onPick(c.id),
          },
          c.deleted ? 'silindi' : c.author_name,
        ),
      ),
    ),
  );
  return el('div', { class: 'map' }, drawing, names);
}

/** Sağa en fazla bu kadar kayar, sonrası aynı hizada "@kişi" ile sürer. */
export const MAX_INDENT = 4;

/** Her yanıtın hangi kutuya gireceğini bulur ve render ile ürettiği öğeyi yerleştirir. */
export function layThread(comments, host, render) {
  const { list, children } = order(comments);
  const slots = new Map([[null, host]]);
  for (const c of list) {
    const slot = slots.get(c.parent_id) || host;
    const parent = comments.find((p) => p.id === c.parent_id);
    const { node, kids } = render(c, {
      flat: c.depth > MAX_INDENT,
      parent,
      hasKids: children.get(c.id).length > 0,
      size: countUnder(c.id, children),
    });
    slot.append(node);
    slots.set(c.id, c.depth < MAX_INDENT ? kids : slot);
  }
}

/** Dikey çizgi son yanıtta biter. Yeşil kısmı, çözüm yolundaki yanıta kadar uzanır. */
export function fitLines(thread) {
  for (const line of thread.querySelectorAll('.line')) {
    const kids = [...line.closest('.comment').querySelector(':scope > .comment-main > .fold > .kids').children];
    const start = line.getBoundingClientRect().top;
    const reach = (node) => (node ? `${Math.max(0, node.getBoundingClientRect().top - start)}px` : '0px');
    line.style.setProperty('--end', reach(kids.at(-1)));
    line.style.setProperty('--green', reach(kids.find((node) => node.classList.contains('on-path'))));
  }
}

function countUnder(id, children) {
  let total = 0;
  const stack = [...children.get(id)];
  while (stack.length) {
    const c = stack.pop();
    total += 1;
    stack.push(...children.get(c.id));
  }
  return total;
}

export const mapLegend = () => el('p', { class: 'map-legend' }, icon('check'), 'Yeşil yol, sorudan çözüme gidiyor.');
