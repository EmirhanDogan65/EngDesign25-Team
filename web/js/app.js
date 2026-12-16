// Başlangıç noktası: oturum, sayfa yönlendirme, üst çubuk, canlı yayın ve tema.
import { api } from './api.js';
import { askBox } from './askbox.js';
import { ago, avatar, dialog, el, icon, svg, toast } from './ui.js';
import ask from './pages/ask.js';
import desk from './pages/desk.js';
import home from './pages/home.js';
import lab from './pages/lab.js';
import profile from './pages/profile.js';
import topic from './pages/topic.js';
import { go, here, onMove } from './route.js';

const ROUTES = [
  [/^#\/konu\/(\d+)$/, topic],
  [/^#\/sor(?:\?.*)?$/, ask],
  [/^#\/uye\/([\p{L}\p{N}_-]+)$/u, profile],
  [/^#\/masa$/, desk],
  [/^#\/laboratuvar$/, lab],
  [/^(?:#\/?(?:\?.*)?)?$/, home],
];

const main = document.getElementById('main');
const top = document.getElementById('top');
const tabbar = document.getElementById('tabbar');
const state = { user: null, notices: [], waiting: 0 };
let leave = [];
let listeners = [];
let stopLive = () => {};
let turn = 0;
let watched; // açık olan soru

/* Sayfalar */
async function route() {
  const mine = (turn += 1);
  const hash = here();
  const [pattern, page] = ROUTES.find(([r]) => r.test(hash)) || ROUTES.at(-1);
  leave.forEach((fn) => fn());
  leave = [];
  listeners = [];
  const ctx = {
    get user() {
      return state.user;
    },
    askLogin,
    onLive: (fn) => listeners.push(fn),
    onLeave: (fn) => leave.push(fn),
    setTitle: (title) => {
      if (mine === turn) document.title = `${title} | EngDesign Forum`;
    },
  };
  document.title = 'EngDesign Forum';
  try {
    const content = await page(ctx, ...(hash.match(pattern) || []).slice(1));
    if (mine !== turn) return;
    main.replaceChildren(...[content].flat());
  } catch (error) {
    if (mine !== turn) return;
    main.replaceChildren(
      el(
        'div',
        { class: 'empty' },
        el('p', {}, error.status === 404 ? 'Aradığın sayfa yok veya silinmiş.' : error.message),
        el('a', { class: 'btn primary', href: '#/' }, 'Sorulara dön'),
      ),
    );
  }
  scrollTo(0, 0);
  drawTop();
  watched = page === topic ? Number(hash.match(pattern)[1]) : undefined;
  connect(watched);
}

/* Canlı yayın */
function connect(postId) {
  stopLive();
  stopLive = api.live(postId, (event) => {
    if (event.type === 'notification') {
      state.notices.unshift(event.item);
      drawTop();
      toast(
        event.item.text,
        event.item.post_id && {
          label: 'Aç',
          run: () => {
            go(`#/konu/${event.item.post_id}`);
          },
        },
      );
    }
    if (event.type === 'desk.count') {
      state.waiting = event.count;
      drawTop();
    }
    listeners.forEach((fn) => fn(event));
  });
}

/** Bildirimler veya masa yüklenemezse forum yine açılır. */
async function loadMine() {
  state.notices = state.user ? await api.notifications().catch(() => []) : [];
  state.waiting = state.user?.role === 'moderator' ? (await api.moderation().catch(() => ({ items: [] }))).items.length : 0;
}

/* Üst çubuk */
const logo = () =>
  svg(
    'svg',
    { viewBox: '0 0 32 32', class: 'logo', 'aria-hidden': 'true' },
    svg('path', { d: 'M3 8a4 4 0 0 1 4-4h18a4 4 0 0 1 4 4v20h-5.5v-5a7.5 7.5 0 0 0-15 0v5H3z' }),
  );

function drawTop() {
  const unread = state.notices.filter((n) => !n.read).length;
  const at = (hash) => (hash === '#/' ? /^(#\/?(\?.*)?)?$/.test(here()) : here().startsWith(hash));
  const nav = (hash, name, count) =>
    el(
      'a',
      { href: hash, class: at(hash) ? 'on' : '', 'aria-current': at(hash) ? 'page' : null },
      name,
      count > 0 && el('span', { class: 'count-dot' }, count),
    );
  const onHome = at('#/');
  top.className = onHome ? 'top at-home' : 'top';
  top.replaceChildren(
    el(
      'div',
      { class: 'top-in' },
      el('a', { class: 'brand', href: '#/' }, logo(), 'EngDesign Forum'),
      el(
        'nav',
        { class: 'top-nav', 'aria-label': 'Ana menü' },
        nav('#/', 'Sorular'),
        nav('#/laboratuvar', 'Laboratuvar'),
        state.user?.role === 'moderator' && nav('#/masa', 'Masa', state.waiting),
      ),
      el('div', { class: 'top-ask' }, askBox()),
      state.user && el('a', { class: 'btn primary top-new', href: '#/sor', 'aria-label': 'Soru sor' }, icon('plus'), 'Soru sor'),
      el(
        'button',
        {
          class: 'icon-btn theme',
          type: 'button',
          'aria-label': 'Açık veya koyu tema',
          onclick: switchTheme,
        },
        icon(dark() ? 'sun' : 'moon'),
      ),
      state.user
        ? [
            el(
              'button',
              {
                class: 'icon-btn',
                type: 'button',
                popovertarget: 'notices',
                'aria-label': unread ? `${unread} yeni bildirim` : 'Bildirimler',
              },
              icon('bell'),
              unread > 0 && el('span', { class: 'count-dot' }, unread),
            ),
            el(
              'button',
              { class: 'icon-btn me', type: 'button', popovertarget: 'account', 'aria-label': 'Hesabın' },
              avatar(state.user.name),
            ),
            notices(),
            account(),
          ]
        : [el('button', { class: 'btn quiet', type: 'button', onclick: () => askLogin() }, 'Giriş yap')],
    ),
  );
  tabbar.replaceChildren(
    el('a', { href: '#/', class: onHome ? 'on' : '' }, icon('home'), 'Sorular'),
    el('button', { type: 'button', onclick: palette }, icon('search'), 'Ara'),
    el('a', { href: '#/sor', class: 'tab-ask', 'aria-label': 'Soru sor' }, icon('plus')),
    el('a', { href: '#/laboratuvar', class: at('#/laboratuvar') ? 'on' : '' }, icon('flask'), 'Laboratuvar'),
    state.user
      ? el('a', { href: `#/uye/${state.user.username}`, class: at('#/uye/') ? 'on' : '' }, icon('user'), 'Profil')
      : el('button', { type: 'button', onclick: () => askLogin() }, icon('user'), 'Giriş'),
  );
}

const notices = () =>
  el(
    'div',
    { id: 'notices', popover: 'auto', class: 'pop' },
    el(
      'div',
      { class: 'pop-head' },
      el('b', {}, 'Bildirimler'),
      el(
        'button',
        {
          type: 'button',
          class: 'btn quiet',
          onclick: async () => {
            await api.readNotifications();
            state.notices.forEach((n) => {
              n.read = true;
            });
            drawTop();
          },
        },
        'Hepsini okundu say',
      ),
    ),
    state.notices.length
      ? state.notices.slice(0, 8).map((n) =>
          el(
            'a',
            {
              class: n.read ? 'notice' : 'notice new',
              href: n.post_id ? `#/konu/${n.post_id}` : '#/masa',
              onclick: (event) => event.currentTarget.parentElement.hidePopover(),
            },
            n.name ? avatar(n.name) : el('span', { class: 'avatar' }, icon('shield')),
            el('span', {}, n.text, el('time', {}, ago(n.at))),
          ),
        )
      : el('p', { class: 'hint' }, 'Yanıt geldiğinde burada göreceksin.'),
  );

const account = () =>
  el(
    'div',
    { id: 'account', popover: 'auto', class: 'pop narrow' },
    el(
      'a',
      {
        class: 'pop-link',
        href: `#/uye/${state.user.username}`,
        onclick: (event) => event.currentTarget.parentElement.hidePopover(),
      },
      icon('user'),
      'Profilim',
    ),
    state.user.role === 'moderator' &&
      el(
        'a',
        {
          class: 'pop-link',
          href: '#/masa',
          onclick: (event) => event.currentTarget.parentElement.hidePopover(),
        },
        icon('shield'),
        'Moderatör masası',
      ),
    el(
      'button',
      {
        type: 'button',
        class: 'pop-link',
        onclick: async () => {
          await api.logout();
          state.user = null;
          state.notices = [];
          route();
          toast('Çıkış yaptın');
        },
      },
      icon('out'),
      'Çıkış yap',
    ),
  );

/* Giriş ve kayıt */
/** after verilirse sayfa baştan çizilmez, böylece yarım kalan yazı korunur. */
function askLogin(why, after) {
  let joining = false;
  const name = el('input', {
    class: 'field',
    id: 'login-name',
    autocomplete: 'username',
    required: true,
    minlength: 3,
    maxlength: 24,
    pattern: '[a-z0-9_\\-]+',
    title: 'Küçük harf, rakam, tire ve alt çizgi',
  });
  const password = el('input', {
    class: 'field',
    id: 'login-password',
    type: 'password',
    required: true,
    minlength: 8,
    autocomplete: 'current-password',
  });
  const note = el('p', { class: 'form-note bad', role: 'alert', hidden: true });
  const button = el('button', { type: 'submit', class: 'btn primary block' }, 'Giriş yap');
  const swap = el(
    'button',
    {
      type: 'button',
      class: 'btn quiet block',
      onclick: () => {
        joining = !joining;
        button.textContent = joining ? 'Hesap aç' : 'Giriş yap';
        swap.textContent = joining ? 'Zaten hesabım var' : 'Hesabım yok, yeni aç';
        password.autocomplete = joining ? 'new-password' : 'current-password';
      },
    },
    'Hesabım yok, yeni aç',
  );
  const box = dialog(
    why ? `${why} giriş yap` : 'Giriş yap',
    el(
      'form',
      {
        onsubmit: async (event) => {
          event.preventDefault();
          try {
            state.user = (await (joining ? api.register : api.login)(name.value.trim(), password.value)).user;
            await loadMine();
            box.close();
            toast(`Hoş geldin ${state.user.name}`);
            if (after) {
              drawTop();
              connect(watched);
              after();
            } else route();
          } catch (error) {
            note.hidden = false;
            note.textContent = error.message;
          }
        },
      },
      el('label', { for: 'login-name' }, 'Kullanıcı adı'),
      name,
      el('label', { for: 'login-password' }, 'Parola'),
      password,
      note,
      button,
      swap,
    ),
  );
  name.focus();
}

/* Tek kutu her sayfadan Ctrl K ile açılır */
function palette() {
  if (document.querySelector('.palette')) return;
  const box = el('dialog', { class: 'palette', 'aria-label': 'Ara veya soru sor' });
  const search = askBox({ big: true, onLeave: () => box.close() });
  box.append(search);
  box.addEventListener('close', () => box.remove());
  box.addEventListener('click', (event) => {
    if (event.target === box) box.close();
  });
  document.body.append(box);
  box.showModal();
  search.focusInput();
}
addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    palette();
  }
});

/* Tema */
const dark = () => document.documentElement.dataset.theme === 'dark';
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
}
function switchTheme() {
  applyTheme(dark() ? 'light' : 'dark');
  try {
    localStorage.setItem('theme', document.documentElement.dataset.theme);
  } catch {
    /* gizli pencerede kayıt olmayabilir */
  }
  top.querySelector('.theme').replaceChildren(icon(dark() ? 'sun' : 'moon'));
}
let saved = null;
try {
  saved = localStorage.getItem('theme');
} catch {
  /* yok say */
}
applyTheme(saved || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));

/* Ana sayfada üst arama, köprü bandı ekrandan çıkınca görünür */
addEventListener('scroll', () => top.classList.toggle('scrolled', scrollY > 180), { passive: true });

onMove(route);
(async () => {
  state.user = (await api.session()).user;
  await loadMine();
  await route();
})();
