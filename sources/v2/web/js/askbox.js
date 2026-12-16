// Tek kutu: arama ve soru sorma aynı yerden başlar.
// Böylece öğrenci, daha önce çözülmüş bir soruyu görmeden yenisini açamaz.
import { api } from './api.js';
import { el, icon, marked } from './ui.js';
import { go } from './route.js';

let counter = 0;

export function askBox({ big = false, value = '', onLeave } = {}) {
  const listId = `oneri-${(counter += 1)}`;
  const input = el('input', {
    type: 'search',
    role: 'combobox',
    'aria-expanded': 'false',
    'aria-controls': listId,
    'aria-label': 'Ara veya soru sor',
    autocomplete: 'off',
    maxlength: 160,
    placeholder: big ? 'Örneğin: SQLite kilitlendi hatası alıyorum' : 'Ara veya soru sor',
  });
  input.value = value;
  const panel = el('div', { class: 'ask-panel', id: listId, role: 'listbox', hidden: true });
  let ticket = 0;
  let timer;
  let active = -1;

  const leave = () => {
    panel.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    onLeave?.();
  };
  const open = (hash) => {
    leave();
    input.blur();
    go(hash);
  };
  const askPage = () => open(`#/sor?baslik=${encodeURIComponent(input.value.trim())}`);
  const options = () => [...panel.querySelectorAll('[role=option]')];

  const option = (hash, ...content) =>
    el(
      'a',
      {
        role: 'option',
        class: 'ask-option',
        href: hash,
        tabindex: '-1',
        onclick: (event) => {
          event.preventDefault();
          open(hash);
        },
      },
      content,
    );

  async function update() {
    const q = input.value.trim();
    const mine = (ticket += 1);
    if (q.length < 3) {
      panel.hidden = true;
      input.setAttribute('aria-expanded', 'false');
      return;
    }
    const found = await api.suggestions(q).catch(() => []);
    if (mine !== ticket) return; // geç gelen eski yanıtı gösterme
    active = -1;
    panel.replaceChildren(
      el(
        'p',
        { class: 'ask-hint' },
        found.length ? 'Bunlar sorulmuş, belki çözümün hazırdır' : 'Buna benzeyen soru yok. İlk soran sen olabilirsin.',
      ),
      ...found.map((p) =>
        option(
          `#/konu/${p.id}`,
          el('span', { class: 'ask-title' }, marked(p.title, q)),
          p.solution_id
            ? el('span', { class: 'state ok' }, icon('check'), 'Çözüldü')
            : el('span', { class: 'state' }, p.comments_count ? `${p.comments_count} yanıt` : 'Yanıt yok'),
        ),
      ),
      el(
        'a',
        {
          role: 'option',
          class: 'ask-option ask-new',
          href: '#/sor',
          tabindex: '-1',
          onclick: (event) => {
            event.preventDefault();
            askPage();
          },
        },
        icon('plus'),
        el('span', { class: 'ask-title' }, 'Yeni soru olarak sor'),
      ),
    );
    panel.hidden = false;
    input.setAttribute('aria-expanded', 'true');
  }

  input.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(update, 250);
  });
  input.addEventListener('focus', () => {
    if (input.value.trim().length > 2) update();
  });
  input.addEventListener('keydown', (event) => {
    const all = options();
    if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && !panel.hidden) {
      event.preventDefault();
      active = (active + (event.key === 'ArrowDown' ? 1 : -1) + all.length) % all.length;
      all.forEach((node, i) => node.setAttribute('aria-selected', String(i === active)));
    } else if (event.key === 'Escape' && !panel.hidden) {
      event.stopPropagation();
      leave();
    } else if (event.key === 'Enter' && active >= 0 && !panel.hidden) {
      event.preventDefault();
      all[active].click();
    }
  });

  const form = el(
    'form',
    {
      class: `ask ${big ? 'big' : ''}`,
      role: 'search',
      onsubmit: (event) => {
        event.preventDefault();
        const q = input.value.trim();
        open(q ? `#/?q=${encodeURIComponent(q)}` : '#/');
      },
    },
    icon('search'),
    input,
    big ? el('button', { type: 'button', class: 'btn primary', onclick: askPage }, 'Soru sor') : el('kbd', {}, 'Ctrl K'),
    panel,
  );
  form.addEventListener('focusout', (event) => {
    if (!form.contains(event.relatedTarget))
      setTimeout(() => {
        panel.hidden = true;
      }, 120);
  });
  form.focusInput = () => input.focus();
  form.setValue = (text) => {
    input.value = text;
  };
  return form;
}
