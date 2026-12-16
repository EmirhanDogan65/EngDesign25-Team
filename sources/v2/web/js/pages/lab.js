// Laboratuvar: aynı arama dört yöntemle yan yana. Tasarım kararının kanıtı bu sayfa.
import { api } from '../api.js';
import { el, icon, svg } from '../ui.js';

const ROWS = 5;
const STEP = 52;

export default async function lab(ctx) {
  ctx.setTitle('Arama laboratuvarı');
  const results = await api.labResults();
  const input = el('input', {
    class: 'field',
    type: 'search',
    'aria-label': 'Denenecek arama',
    value: 'veritabanı kilitlenmesi',
    maxlength: 160,
  });
  const board = el('div', { class: 'board' });
  const summary = el('p', { class: 'board-note', 'aria-live': 'polite' });
  let timer;
  let ticket = 0;
  input.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(run, 250);
  });
  ctx.onLeave(() => clearTimeout(timer));

  async function run() {
    const mine = (ticket += 1);
    const { methods, target } = await api.lab(input.value.trim());
    if (mine !== ticket) return;
    board.replaceChildren(
      ...methods
        .flatMap((method, i) => [i > 0 && bridge(methods[i - 1], method, target?.id), column(method, target?.id)])
        .filter(Boolean),
    );
    if (!target) {
      summary.textContent = 'Kendi aramanı denedin. Hazır sorgulardan birini seçersen doğru cevap yeşil görünür.';
      return;
    }
    const places = methods
      .filter((m) => m.ids)
      .map((m) => `${m.name}: ${m.ids.indexOf(target.id) < 0 ? 'bulamadı' : `${m.ids.indexOf(target.id) + 1}. sıra`}`);
    summary.textContent = `Doğru cevap “${target.title}”. ${places.join(', ')}.`;
  }

  const column = (method, targetId) =>
    el(
      'div',
      { class: method.ids ? 'method' : 'method off' },
      el('h3', {}, method.name),
      el('p', {}, method.note),
      el(
        'ol',
        {},
        Array.from({ length: ROWS }, (_, i) => {
          const item = method.items?.[i];
          if (!item)
            return el(
              'li',
              { class: i ? 'blank none' : 'blank' },
              i ? '' : method.ids ? 'Bulamadı' : 'Gemini bağlanınca dolacak',
            );
          return el(
            'li',
            { class: item.id === targetId ? 'hit' : '' },
            el('b', {}, i + 1),
            el('a', { href: `#/konu/${item.id}`, title: item.title }, item.title),
          );
        }),
      ),
    );

  /** Doğru cevabın iki yöntem arasında nasıl yer değiştirdiğini çizer. */
  function bridge(left, right, targetId) {
    const y = (method) => {
      const at = method.ids ? method.ids.indexOf(targetId) : -1;
      return at < 0 || at >= ROWS ? null : at * STEP + STEP / 2 - 4;
    };
    const a = y(left);
    const b = y(right);
    const drawing = svg('svg', {
      viewBox: `0 0 40 ${ROWS * STEP}`,
      width: 40,
      height: ROWS * STEP,
      'aria-hidden': 'true',
    });
    if (b !== null && a !== null) drawing.append(svg('path', { d: `M0 ${a}C20 ${a} 20 ${b} 40 ${b}`, class: 'climb' }));
    else if (b !== null) drawing.append(svg('path', { d: `M14 ${b}H40`, class: 'climb born' }));
    return el('div', { class: 'between' }, drawing);
  }

  const bars = (set) =>
    el(
      'div',
      { class: 'bars' },
      el('h3', {}, set.name),
      el('p', {}, set.note),
      set.scores.map((score) =>
        el(
          'div',
          { class: score.hits == null ? 'bar wait' : 'bar' },
          el('span', {}, score.name),
          el(
            'div',
            { class: 'bar-track' },
            score.hits != null && el('i', { class: score.best ? 'best' : '', style: `width:${(score.hits / set.total) * 100}%` }),
          ),
          el('b', {}, score.hits == null ? 'ölçülecek' : `${score.hits} / ${set.total}`),
        ),
      ),
    );

  await run();
  return el(
    'div',
    { class: 'wide' },
    el('h1', { class: 'page-title' }, 'Arama laboratuvarı'),
    el('p', { class: 'page-lead' }, 'Aynı kelimeleri farklı yöntemlere verip doğru sorunun kaçıncı sırada çıktığına bakıyoruz.'),
    el(
      'div',
      { class: 'lab-try' },
      el('label', { class: 'ask' }, icon('search'), input),
      el(
        'div',
        { class: 'samples' },
        results.samples.map((q) =>
          el(
            'button',
            {
              type: 'button',
              class: 'tag',
              onclick: () => {
                input.value = q;
                run();
              },
            },
            q,
          ),
        ),
      ),
    ),
    el('div', { class: 'board-scroll' }, board),
    summary,
    el('h2', { class: 'lab-title' }, 'Doğru soru kaç aramada ilk üçe girdi?'),
    el('div', { class: 'bar-sets' }, results.sets.map(bars)),
    el(
      'p',
      { class: 'prevented' },
      el('b', {}, results.prevented),
      ' tekrar soru, “Bu sorunumu çözdü” düğmesiyle daha sorulmadan önlendi.',
    ),
  );
}
