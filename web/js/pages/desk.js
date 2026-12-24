// Moderatör masası: makinenin emin olamadığı yazılara insan karar verir.
import { api } from '../api.js';
import { ago, avatar, el, icon, toast } from '../ui.js';

const SOURCE = {
  model: ['Gemini emin değil', 'shield'],
  report: ['Üye bildirdi', 'flag'],
  appeal: ['Yazarı itiraz etti', 'user'],
};
const DECISION = {
  published: 'Yayınlandı',
  pending: 'Masaya geldi',
  blocked: 'Durduruldu',
  removed: 'Kaldırıldı',
};
const METHOD = { gemini: 'Gemini', local: 'Yerel liste', moderator: 'Moderatör' };

export default async function desk(ctx) {
  if (ctx.user?.role !== 'moderator')
    return el(
      'div',
      { class: 'empty' },
      el('p', {}, 'Bu sayfayı yalnızca moderatörler açabilir.'),
      el('a', { class: 'btn primary', href: '#/' }, 'Sorulara dön'),
    );
  ctx.setTitle('Moderatör masası');
  const page = el('div', { class: 'wide' });

  async function draw() {
    const data = await api.moderation();
    const total = data.counts.published + data.counts.pending + data.counts.blocked || 1;
    const part = (key, name, note) =>
      el(
        'div',
        { class: `flow-part ${key}`, style: `--share:${data.counts[key] / total}` },
        el('b', {}, data.counts[key]),
        el('span', {}, name),
        el('small', {}, note),
      );
    page.replaceChildren(
      el('h1', { class: 'page-title' }, 'Moderatör masası'),
      el('p', { class: 'page-lead' }, 'Temiz yazı hemen yayınlanır, açık hakaret durur. Arada kalanlara sen karar verirsin.'),
      el(
        'div',
        { class: 'flow' },
        part('published', 'yayınlandı', 'makine emin'),
        part('pending', 'senden karar bekliyor', 'makine emin değil'),
        part('blocked', 'durduruldu', 'açık hakaret'),
      ),
      el(
        'div',
        { class: 'desk' },
        el(
          'section',
          {},
          el('h2', {}, data.items.length ? `Karar bekleyen ${data.items.length} yazı` : 'Karar bekleyen yazı yok'),
          data.items.length
            ? data.items.map(card)
            : el('p', { class: 'empty' }, 'Masa temiz. Yeni bir yazı gelirse burada görünür.'),
        ),
        el(
          'section',
          {},
          el('h2', {}, 'Son kararlar'),
          el(
            'table',
            { class: 'log' },
            el(
              'thead',
              {},
              el(
                'tr',
                {},
                ['Yazı', 'Karar', 'Kim verdi', 'Süre'].map((name) => el('th', { scope: 'col' }, name)),
              ),
            ),
            el(
              'tbody',
              {},
              data.log.map((entry) =>
                el(
                  'tr',
                  {},
                  el('td', {}, entry.text, el('time', {}, ago(entry.at))),
                  el('td', {}, el('span', { class: `verdict ${entry.decision}` }, DECISION[entry.decision])),
                  el('td', {}, METHOD[entry.method], entry.cause ? el('time', {}, entry.cause) : ''),
                  el('td', { class: 'num' }, entry.ms ? `${entry.ms} ms` : ''),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  function card(item) {
    const [label, symbol] = SOURCE[item.source];
    const decide = async (decision, message) => {
      node.classList.add('leaving');
      await api.decide(item.id, decision);
      setTimeout(draw, 260);
      toast(message);
    };
    const node = el(
      'article',
      { class: 'case' },
      el(
        'div',
        { class: 'case-head' },
        avatar(item.author_name),
        el('b', {}, item.author_name),
        el('span', {}, ago(item.created_at)),
        el('span', { class: `source ${item.source}` }, icon(symbol), label),
      ),
      el('blockquote', {}, item.content),
      el('p', { class: 'why' }, item.reason),
      el(
        'div',
        { class: 'case-foot' },
        item.post_id && el('a', { class: 'btn quiet', href: `#/konu/${item.post_id}` }, 'Tartışmayı aç'),
        el('span', { class: 'push' }),
        item.is_mine
          ? el('span', { class: 'own' }, 'Kendi yazına başka bir moderatör karar verir')
          : [
              el(
                'button',
                {
                  type: 'button',
                  class: 'btn quiet',
                  onclick: () => decide('remove', 'Kaldırıldı, yazarına haber verildi'),
                },
                'Kaldır',
              ),
              el(
                'button',
                {
                  type: 'button',
                  class: 'btn primary',
                  onclick: () => decide('publish', 'Yayınlandı, yazarına haber verildi'),
                },
                'Yayınla',
              ),
            ],
      ),
    );
    return node;
  }

  await draw();
  return page;
}
