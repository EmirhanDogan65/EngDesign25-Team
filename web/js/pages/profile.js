// Üye sayfası: çözümler, rozetler ve üyenin yazdıkları.
import { api } from '../api.js';
import { ago, avatar, el, icon, orange } from '../ui.js';

export default async function profile(ctx, username) {
  const user = await api.user(username);
  const lists = { questions: ['Sorular', user.questions], answers: ['Yanıtlar', user.answers] };
  if (user.saved) lists.saved = ['Kaydettiklerim', user.saved];
  const body = el('div', { class: 'feed' });
  const tabs = el(
    'div',
    { class: 'tabs' },
    Object.entries(lists).map(([key, [name, items]]) =>
      el('button', { type: 'button', 'data-key': key, onclick: () => show(key) }, `${name} ${items.length}`),
    ),
  );

  function show(key) {
    [...tabs.children].forEach((tab) => tab.classList.toggle('on', tab.dataset.key === key));
    const items = lists[key][1];
    body.replaceChildren(
      ...(items.length
        ? items.map((item) =>
            el(
              'a',
              { class: 'line-item', href: `#/konu/${item.post_id}` },
              el(
                'span',
                { class: item.solved ? 'state ok' : 'state' },
                item.solved ? [icon('check'), 'Çözüm'] : `${item.count} ${key === 'answers' ? 'beğeni' : 'yanıt'}`,
              ),
              el('span', { class: 'line-text' }, el('b', {}, item.title), item.text && el('span', {}, item.text)),
              el('time', {}, ago(item.at)),
            ),
          )
        : [el('p', { class: 'empty' }, 'Burada henüz bir şey yok.')]),
    );
  }
  show(user.answers.length ? 'answers' : 'questions');
  ctx.setTitle(user.name);

  const toNext = 8 - (user.solutions % 8);
  return el(
    'div',
    { class: 'columns profile' },
    el(
      'section',
      { class: 'center' },
      el(
        'div',
        { class: 'profile-head' },
        avatar(user.name, 'huge'),
        el(
          'div',
          {},
          el('h1', {}, user.name),
          el(
            'p',
            {},
            [
              user.role === 'moderator' ? 'Moderatör' : 'Üye',
              user.top_category && `en çok ${user.top_category} sorularını çözüyor`,
            ]
              .filter(Boolean)
              .join(', '),
          ),
        ),
      ),
      tabs,
      body,
    ),
    el(
      'aside',
      { class: 'rail' },
      el(
        'section',
        { class: 'harvest' },
        orange(user.solutions, 132),
        el('p', {}, el('b', {}, `${user.solutions} çözüm`), ` ${toNext} çözüm daha yaparsa bu portakal dolar.`),
      ),
      el(
        'section',
        {},
        el('h3', {}, 'Rozetler'),
        el(
          'ul',
          { class: 'medals' },
          user.badges.map((badge) =>
            el(
              'li',
              { class: badge.earned ? 'earned' : '' },
              icon(badge.icon),
              el('span', {}, el('b', {}, badge.name), badge.rule),
            ),
          ),
        ),
      ),
    ),
  );
}
