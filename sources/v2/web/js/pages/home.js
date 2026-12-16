// Ana sayfa: köprü bandı, soru listesi, kategoriler ve canlı akış.
import { api } from '../api.js';
import { band } from '../band.js';
import { ago, avatar, category, el, icon, orange, person, plain, swatch, tagLink } from '../ui.js';
import { go, here } from '../route.js';

const TABS = [
  ['active', 'Son hareket'],
  ['new', 'Yeni'],
  ['likes', 'Popüler'],
  ['open', 'Çözüm bekleyen'],
];

export default async function home(ctx) {
  const params = new URLSearchParams(here().split('?')[1] || '');
  const q = params.get('q') || '';
  const tag = params.get('tag') || '';
  const categoryId = Number(params.get('kategori')) || 0;
  const tab = params.get('sira') || (q ? 'relevance' : 'active');
  const link = (changes) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes))
      if (value) next.set(key, value);
      else next.delete(key);
    return `#/${next.size ? `?${next}` : ''}`;
  };

  const filters = {
    q,
    tag,
    category_id: categoryId || '',
    status: tab === 'open' ? 'open' : '',
    sort: tab === 'open' ? 'active' : tab,
  };
  const [result, side] = await Promise.all([api.posts(filters), api.sidebar()]);

  const list = el('div', { class: 'feed' });
  const more = el(
    'button',
    {
      class: 'btn quiet more',
      type: 'button',
      hidden: true,
      onclick: async () => {
        const next = await api.posts({ ...filters, offset: list.children.length });
        list.append(...next.items.map(row));
        more.hidden = list.children.length >= next.total;
      },
    },
    'Daha fazla göster',
  );
  list.append(...result.items.map(row));
  more.hidden = list.children.length >= result.total;
  if (!result.items.length) list.append(empty(q));

  const current = side.categories.find((c) => c.id === categoryId);
  const title = q ? `“${q}” için ${result.total} soru` : tag ? `${tag} etiketli sorular` : current ? current.name : 'Tüm sorular';
  const tabs = q ? [['relevance', 'En uygun'], ...TABS.slice(1, 3)] : TABS;

  const now = el(
    'ul',
    { class: 'activity' },
    side.activity.map((item) => happening(item)),
  );
  ctx.onLive((event) => {
    if (event.type === 'activity') {
      now.prepend(happening(event.item, true));
      while (now.children.length > 4) now.lastChild.remove();
    }
    if (event.type === 'reply.created') {
      page.querySelector(`.unanswered [data-id="${event.post_id}"]`)?.remove(); // artık yanıtı var
      if (!q && !tag) refreshRow(event.post_id);
    }
  });

  async function refreshRow(id) {
    const { items } = await api.posts(filters);
    const fresh = items.find((p) => p.id === id);
    if (!fresh) return;
    list.querySelector(`[data-id="${id}"]`)?.remove();
    const node = row(fresh);
    node.classList.add('arrived');
    if (tab === 'active') list.prepend(node);
    else list.children[items.indexOf(fresh)]?.before(node);
  }

  const everything = side.categories.reduce((sum, c) => sum + c.count, 0);
  const page = el(
    'div',
    { class: 'columns' },
    el(
      'nav',
      { class: 'side', 'aria-label': 'Kategoriler' },
      el(
        'a',
        { href: link({ kategori: '' }), class: categoryId ? 'side-link' : 'side-link on' },
        swatch(0),
        'Tümü',
        el('b', {}, everything),
      ),
      side.categories.map((c) =>
        el(
          'a',
          { href: link({ kategori: c.id }), class: c.id === categoryId ? 'side-link on' : 'side-link' },
          swatch(c.id),
          c.name,
          el('b', {}, c.count),
        ),
      ),
    ),
    el(
      'section',
      { class: 'center' },
      el(
        'div',
        { class: 'head' },
        el('h2', {}, title),
        el(
          'div',
          { class: 'tabs' },
          tabs.map(([key, name]) =>
            el(
              'a',
              {
                href: link({ sira: key === tabs[0][0] ? '' : key }),
                class: key === tab ? 'on' : '',
                'aria-current': key === tab ? 'true' : null,
              },
              name,
            ),
          ),
        ),
      ),
      list,
      more,
    ),
    el(
      'aside',
      { class: 'rail' },
      el('section', {}, el('h3', { class: 'live-title' }, el('i', { class: 'pulse' }), 'Şu an'), now),
      side.unanswered.length > 0 &&
        el(
          'section',
          {},
          el('h3', {}, 'İlk yanıtı sen ver'),
          el(
            'ul',
            { class: 'plain-links unanswered' },
            side.unanswered.map((p) => el('li', { 'data-id': p.id }, el('a', { href: `#/konu/${p.id}` }, p.title))),
          ),
        ),
      el(
        'section',
        {},
        el('h3', {}, 'Bu ay en çok çözenler'),
        side.helpers.map((h) =>
          el(
            'a',
            { class: 'helper', href: `#/uye/${h.username}` },
            orange(h.solutions),
            el('span', {}, el('b', {}, h.name), `${h.solutions} çözüm`),
          ),
        ),
      ),
    ),
  );

  return [band(q), page];
}

function answers(p) {
  if (p.solution_id) return el('div', { class: 'answers ok' }, el('b', {}, icon('check'), p.comments_count), 'çözüldü');
  return el('div', { class: p.comments_count ? 'answers' : 'answers zero' }, el('b', {}, p.comments_count), 'yanıt');
}

function row(p) {
  const href = `#/konu/${p.id}`;
  return el(
    'article',
    {
      class: 'row',
      'data-id': p.id,
      onclick: (event) => {
        if (!event.target.closest('a')) go(href);
      },
    },
    answers(p),
    el(
      'div',
      { class: 'row-main' },
      el('h3', {}, el('a', { href }, p.title)),
      el('p', { class: 'row-text' }, plain(p.content)),
      el(
        'div',
        { class: 'meta' },
        category(p.category_id, p.category_name),
        p.tags.map(tagLink),
        el('span', {}, person(p.author_name, p.author_username), ` sordu, ${ago(p.created_at)}`),
      ),
    ),
    el(
      'div',
      { class: 'row-last' },
      p.last_reply_name
        ? [avatar(p.last_reply_name), el('span', {}, el('b', {}, p.last_reply_name), ago(p.last_reply_at))]
        : el('span', { class: 'waiting' }, 'Yanıt bekliyor'),
      el('span', { class: 'likes', title: 'Beğeni' }, icon('up'), p.likes_count),
    ),
  );
}

const happening = (item, fresh = false) =>
  el(
    'li',
    { class: fresh ? 'arrived' : '' },
    avatar(item.name),
    el(
      'p',
      {},
      el('b', {}, item.name),
      ` ${item.text} `,
      el('a', { href: `#/konu/${item.post_id}` }, item.title),
      el('time', {}, ago(item.at)),
    ),
  );

const empty = (q) =>
  el(
    'div',
    { class: 'empty' },
    el('p', {}, q ? 'Bu kelimelerle soru bulunamadı.' : 'Bu filtrede henüz soru yok.'),
    el('a', { class: 'btn primary', href: `#/sor${q ? `?baslik=${encodeURIComponent(q)}` : ''}` }, 'İlk soruyu sen sor'),
  );
