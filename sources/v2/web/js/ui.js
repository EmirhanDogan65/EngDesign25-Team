// Ortak arayüz parçaları.
// Kural: kullanıcı metni her zaman düz metin olarak eklenir, hiçbir yerde HTML olarak çalışmaz.

const SVG = 'http://www.w3.org/2000/svg';

/** Öğe üretir. Metin çocuklar textNode olur, bu yüzden içlerindeki etiketler çalışmaz. */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value == null || value === false) continue;
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key === 'class') node.className = value;
    else node.setAttribute(key, value === true ? '' : value);
  }
  node.append(...children.flat(Infinity).filter((c) => c != null && c !== false));
  return node;
}

export function svg(tag, props = {}, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(props)) if (value != null) node.setAttribute(key, value);
  node.append(...children.flat());
  return node;
}

const ICONS = {
  back: 'm14 6-6 6 6 6',
  bell: 'M6 16v-6a6 6 0 0 1 12 0v6l1.5 2h-15zM10 21h4',
  check: 'm5 12.5 4.5 4.5L19 7.5',
  code: 'm8 7-5 5 5 5M16 7l5 5-5 5',
  copy: 'M9 9h11v11H9zM5 15H4V4h11v1',
  down: 'm6 10 6 6 6-6',
  edit: 'M4 20h4L19 9l-4-4L4 16zM13 7l4 4',
  flag: 'M6 21V4h12l-2.5 4L18 12H6',
  flask: 'M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3M7.5 15h9',
  home: 'M4 11 12 4l8 7v9h-5v-6H9v6H4z',
  map: 'M6 5v14M6 9h6a3 3 0 0 1 3 3v7M6 4.5a1.5 1.5 0 1 0 0 .1M15 20.5a1.5 1.5 0 1 0 0-.1',
  moon: 'M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z',
  orange: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 3v18M3 12h18M5.6 5.6l12.8 12.8M18.4 5.6 5.6 18.4',
  out: 'M14 4h5v16h-5M4 12h10M10 8l4 4-4 4',
  plus: 'M12 5v14M5 12h14',
  reply: 'M9 7 4 12l5 5M4 12h10a6 6 0 0 1 6 6',
  save: 'M6 4h12v16l-6-4-6 4z',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16.2 16.2l4.3 4.3',
  shield: 'M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M19 5l-1.5 1.5M6.5 17.5 5 19',
  trash: 'M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13',
  up: 'm6 14 6-6 6 6',
  user: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 21c0-4 3.5-6 8-6s8 2 8 6',
  x: 'm6 6 12 12M18 6 6 18',
};

export function icon(name, cls = '') {
  return svg('svg', { viewBox: '0 0 24 24', class: `icon ${cls}`, 'aria-hidden': 'true' }, svg('path', { d: ICONS[name] }));
}

/** Aynı kişi her yerde aynı rengi alır. */
export function avatar(name, size = '') {
  const tone = [...name].reduce((sum, ch) => sum + ch.codePointAt(0), 0) % 6;
  const initials = name
    .split(/\s+/)
    .map((part) => part[0])
    .slice(0, 2)
    .join('');
  return el('span', { class: `avatar tone-${tone} ${size}`, 'aria-hidden': 'true' }, initials);
}

export const person = (name, username) => el('a', { class: 'person-link', href: `#/uye/${username}` }, name);

export function ago(iso) {
  const minutes = Math.round((Date.now() - new Date(iso)) / 60000);
  if (minutes < 1) return 'az önce';
  if (minutes < 60) return `${minutes} dk önce`;
  if (minutes < 60 * 24) return `${Math.round(minutes / 60)} saat önce`;
  const days = Math.round(minutes / 1440);
  if (days === 1) return 'dün';
  if (days < 30) return `${days} gün önce`;
  return new Date(iso).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' });
}

const CATEGORY_KEYS = { 1: 'software', 2: 'data', 3: 'ai', 4: 'hardware', 5: 'campus' };
export const category = (id, name) =>
  el('span', { class: 'category' }, el('i', { class: `swatch ${CATEGORY_KEYS[id] || ''}` }), name);
export const swatch = (id) => el('i', { class: `swatch ${CATEGORY_KEYS[id] || ''}` });
export const tagLink = (name) => el('a', { class: 'tag', href: `#/?tag=${encodeURIComponent(name)}` }, name);

/** Sekiz dilimlik portakal: her kabul edilen çözüm bir dilim. */
export function orange(solutions, size = 34) {
  const filled = solutions === 0 ? 0 : ((solutions - 1) % 8) + 1;
  const slices = Array.from({ length: 8 }, (_, i) => {
    const point = (angle, r) => `${(20 + r * Math.sin(angle)).toFixed(2)} ${(20 - r * Math.cos(angle)).toFixed(2)}`;
    const from = (i * Math.PI) / 4 + 0.07;
    const to = ((i + 1) * Math.PI) / 4 - 0.07;
    return svg('path', {
      d: `M${point((from + to) / 2, 2.6)}L${point(from, 14)}A14 14 0 0 1 ${point(to, 14)}Z`,
      class: i < filled ? 'slice on' : 'slice',
    });
  });
  return svg(
    'svg',
    {
      viewBox: '0 0 40 40',
      width: size,
      height: size,
      class: 'orange',
      role: 'img',
      'aria-label': `${solutions} kabul edilen çözüm`,
    },
    svg('circle', { cx: 20, cy: 20, r: 17.5, class: 'peel' }),
    slices,
  );
}

export function toast(message, action) {
  const node = el('div', { class: 'toast' }, message);
  const close = () => node.remove();
  if (action)
    node.append(
      el(
        'button',
        {
          type: 'button',
          onclick: () => {
            close();
            action.run();
          },
        },
        action.label,
      ),
    );
  document.getElementById('toasts').append(node);
  setTimeout(close, 6000);
}

export function dialog(title, ...content) {
  const node = el(
    'dialog',
    { class: 'dialog', 'aria-label': title },
    el(
      'div',
      { class: 'dialog-head' },
      el('h2', {}, title),
      el('button', { class: 'icon-btn', type: 'button', 'aria-label': 'Kapat', onclick: () => node.close() }, icon('x')),
    ),
    ...content,
  );
  node.addEventListener('close', () => node.remove());
  node.addEventListener('click', (event) => {
    if (event.target === node) node.close();
  });
  document.body.append(node);
  node.showModal();
  return node;
}

/* Kod gösterimi: ``` ile blok, ` ile satır içi. Renklendirme yalnızca <span> üretir. */
const KEYWORDS = new Set(
  (
    'def return if else elif for while in with as import from class try except finally not and or is None True False lambda ' +
    'SELECT FROM WHERE INSERT INTO VALUES UPDATE SET DELETE CREATE INDEX ON TABLE JOIN LEFT INNER GROUP ORDER BY EXPLAIN QUERY PLAN PRAGMA ' +
    'const let function new await async'
  ).split(' '),
);
const TOKEN =
  /(#[^\n]*|--[^\n]*|\/\/[^\n]*)|("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')|(\b\d+(?:\.\d+)?\b)|([\p{L}_][\p{L}\p{N}_]*)|([^\p{L}\p{N}_]+?)/gu;

function highlight(source) {
  return [...source.matchAll(TOKEN)].map(([text, comment, string, number, word]) => {
    const kind = comment ? 'c' : string ? 's' : number ? 'n' : KEYWORDS.has(word) ? 'k' : '';
    return kind ? el('span', { class: `tok-${kind}` }, text) : text;
  });
}

function codeBlock(source, language) {
  const copy = el('button', {
    type: 'button',
    class: 'copy',
    onclick: async () => {
      try {
        await navigator.clipboard.writeText(source);
        label.textContent = 'Kopyalandı';
      } catch {
        label.textContent = 'Seçip kopyala';
      }
      setTimeout(() => {
        label.textContent = 'Kopyala';
      }, 1800);
    },
  });
  const label = el('span', {}, 'Kopyala');
  copy.append(icon('copy'), label);
  return el(
    'figure',
    { class: 'code' },
    el('figcaption', {}, language || 'kod', copy),
    el('pre', { tabindex: '0' }, el('code', {}, highlight(source))),
  );
}

function inline(text) {
  return text
    .split(/(`[^`\n]+`)/)
    .filter(Boolean)
    .map((part) =>
      part.length > 2 && part.startsWith('`') && part.endsWith('`') ? el('code', { class: 'inline' }, part.slice(1, -1)) : part,
    );
}

/** Yazıyı paragraf ve kod bloklarına ayırır. */
export function rich(text) {
  const parts = text.replace(/\r/g, '').split(/```(\w*)\n?([\s\S]*?)```/g);
  const out = [];
  for (let i = 0; i < parts.length; i += 3) {
    for (const paragraph of parts[i].split(/\n{2,}/)) if (paragraph.trim()) out.push(el('p', {}, inline(paragraph.trim())));
    if (i + 2 < parts.length) out.push(codeBlock(parts[i + 2].replace(/\n$/, ''), parts[i + 1]));
  }
  return el('div', { class: 'rich' }, out);
}

/** Listede gösterilecek düz özet. */
export const plain = (text) =>
  text
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`/g, '')
    .replace(/\s+/g, ' ')
    .trim();

const fold = (ch) => ch.toLocaleLowerCase('tr').normalize('NFD').replace(/\p{M}/gu, '').replace('ı', 'i');

/** Başlıkta aranan kelimeyle aynı başlayan yerleri işaretler. */
export function marked(title, query) {
  const needles = [...query.matchAll(/[\p{L}\p{N}]+/gu)].map(([w]) => [...w].map(fold).join('')).filter((w) => w.length > 2);
  return title.split(/([\p{L}\p{N}]+)/u).map((piece) => {
    const folded = [...piece].map(fold).join('');
    const hit = needles
      .filter((n) => folded.startsWith(n) || (n.length > 4 && folded.length > 3 && n.startsWith(folded.slice(0, 5))))
      .sort((a, b) => b.length - a.length)[0];
    if (!hit) return piece;
    const chars = [...piece];
    return [el('mark', {}, chars.slice(0, hit.length).join('')), chars.slice(hit.length).join('')];
  });
}

/** Yazı kutusu: kod düğmesi, gönderme, hata ve moderasyon sonucu tek yerde. */
export function composer({ label, placeholder, submit, value = '', onSubmit, onCancel, rows = 3 }) {
  const area = el('textarea', { 'aria-label': label, placeholder, rows, maxlength: 2000 });
  area.value = value;
  const note = el('p', { class: 'form-note', role: 'alert', hidden: true });
  const send = el('button', { type: 'submit', class: 'btn primary' }, submit);
  const wrapCode = () => {
    const { selectionStart: a, selectionEnd: b, value: text } = area;
    const picked = text.slice(a, b) || 'kodun';
    area.setRangeText(`${a && text[a - 1] !== '\n' ? '\n' : ''}\`\`\`python\n${picked}\n\`\`\`\n`, a, b, 'end');
    area.focus();
  };
  const form = el(
    'form',
    {
      class: 'composer',
      onsubmit: async (event) => {
        event.preventDefault();
        if (!area.value.trim()) return area.focus();
        send.disabled = true;
        send.textContent = 'Kontrol ediliyor…';
        note.hidden = true;
        try {
          const result = await onSubmit(area.value.trim());
          if (result?.state === 'blocked' || result?.state === 'pending') showVerdict(note, result);
          else area.value = '';
        } catch (error) {
          note.hidden = false;
          note.className = 'form-note bad';
          note.textContent = error.message;
        }
        send.disabled = false;
        send.textContent = submit;
      },
    },
    area,
    el(
      'div',
      { class: 'composer-bar' },
      el('button', { type: 'button', class: 'btn quiet', onclick: wrapCode }, icon('code'), 'Kod ekle'),
      el('span', { class: 'push' }),
      onCancel && el('button', { type: 'button', class: 'btn quiet', onclick: onCancel }, 'Vazgeç'),
      send,
    ),
    note,
  );
  area.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) form.requestSubmit();
  });
  form.focusArea = () => area.focus();
  return form;
}

export function showVerdict(note, result) {
  note.hidden = false;
  note.className = `form-note ${result.state === 'blocked' ? 'bad' : 'wait'}`;
  note.replaceChildren(icon(result.state === 'blocked' ? 'x' : 'shield'), el('span', {}, result.detail));
  if (result.appeal)
    note.append(
      el(
        'button',
        {
          type: 'button',
          class: 'btn quiet',
          onclick: async (event) => {
            event.currentTarget.remove();
            await result.appeal();
            note.className = 'form-note wait';
            note.replaceChildren(
              icon('shield'),
              el('span', {}, 'İtirazın moderatöre gitti. Karar verilince bildirim alacaksın.'),
            );
          },
        },
        'Moderatör baksın',
      ),
    );
}
