// Soru sorma: solda form, sağda yazdıkça değişen benzer sorular.
import { api } from '../api.js';
import { el, icon, marked, rich, showVerdict, swatch, toast } from '../ui.js';
import { go, here } from '../route.js';

export default async function ask(ctx) {
  const params = new URLSearchParams(here().split('?')[1] || '');
  const { categories } = await api.sidebar();
  const draft = { title: params.get('baslik') || '', category_id: 0, tags: [] };

  const title = el('input', {
    id: 'title',
    class: 'field',
    type: 'text',
    maxlength: 160,
    autocomplete: 'off',
    placeholder: 'Sorunu tek cümlede yaz',
    value: draft.title,
  });
  const content = el('textarea', {
    id: 'content',
    class: 'field',
    rows: 9,
    maxlength: 5000,
    placeholder: 'Ne yapmaya çalıştın, ne bekliyordun, ne oldu?',
  });
  const preview = el('div', { class: 'field preview', hidden: true });
  const note = el('p', { class: 'form-note', role: 'alert', hidden: true });

  const category = el(
    'div',
    { class: 'picks', role: 'radiogroup', 'aria-label': 'Kategori' },
    categories.map((c) =>
      el(
        'label',
        { class: 'pick' },
        el('input', {
          type: 'radio',
          name: 'category',
          value: c.id,
          onchange: () => {
            draft.category_id = c.id;
          },
        }),
        swatch(c.id),
        c.name,
      ),
    ),
  );

  const tagInput = el('input', {
    id: 'tags',
    type: 'text',
    maxlength: 24,
    autocomplete: 'off',
    placeholder: 'python, sqlite',
  });
  const tagBox = el('div', { class: 'field tag-field' }, tagInput);
  const addTag = () => {
    for (const raw of tagInput.value.split(/[,\s]+/)) {
      const name = raw.replace(/^#/, '').toLocaleLowerCase('tr');
      if (!/^[\p{L}\p{N}_-]{1,24}$/u.test(name) || draft.tags.includes(name) || draft.tags.length >= 5) continue;
      draft.tags.push(name);
      const chip = el(
        'button',
        {
          type: 'button',
          class: 'tag',
          'aria-label': `${name} etiketini kaldır`,
          onclick: () => {
            draft.tags = draft.tags.filter((t) => t !== name);
            chip.remove();
          },
        },
        name,
        icon('x'),
      );
      tagInput.before(chip);
    }
    tagInput.value = '';
  };
  tagInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ',') {
      event.preventDefault();
      addTag();
    }
  });
  tagInput.addEventListener('blur', addTag);

  const tabs = el(
    'div',
    { class: 'tabs small' },
    el('button', { type: 'button', class: 'on', onclick: () => show(false) }, 'Yaz'),
    el('button', { type: 'button', onclick: () => show(true) }, 'Önizle'),
  );
  function show(previewing) {
    preview.hidden = !previewing;
    content.hidden = previewing;
    preview.replaceChildren(content.value.trim() ? rich(content.value) : el('p', { class: 'gone' }, 'Önizlenecek yazı yok.'));
    [...tabs.children].forEach((tab, i) => tab.classList.toggle('on', Boolean(i) === previewing));
  }

  const insertCode = () => {
    show(false);
    const { selectionStart: a, selectionEnd: b } = content;
    content.setRangeText(`${a ? '\n' : ''}\`\`\`python\n${content.value.slice(a, b) || 'kodun'}\n\`\`\`\n`, a, b, 'end');
    content.focus();
  };

  const submit = el('button', { class: 'btn primary', type: 'submit' }, 'Soruyu paylaş');
  const form = el(
    'form',
    { class: 'ask-form', onsubmit: send },
    el('label', { for: 'title' }, 'Başlık'),
    title,
    el('span', { class: 'label' }, 'Kategori'),
    category,
    el('div', { class: 'label-row' }, el('label', { for: 'content' }, 'Açıklama'), tabs),
    content,
    preview,
    el('label', { for: 'tags' }, 'Etiketler'),
    tagBox,
    note,
    el(
      'div',
      { class: 'form-foot' },
      el('button', { type: 'button', class: 'btn quiet', onclick: insertCode }, icon('code'), 'Kod ekle'),
      el('span', { class: 'push' }),
      submit,
    ),
  );

  async function send(event) {
    event.preventDefault();
    addTag();
    const missing =
      title.value.trim().length < 3
        ? ['Başlık en az 3 harf olmalı.', title]
        : !draft.category_id
          ? ['Bir kategori seç.', category.querySelector('input')]
          : !content.value.trim()
            ? ['Açıklama boş kalmasın.', content]
            : null;
    if (missing) {
      note.hidden = false;
      note.className = 'form-note bad';
      note.textContent = missing[0];
      missing[1].focus();
      return;
    }
    if (!ctx.user) return ctx.askLogin('Soruyu paylaşmak için', () => form.requestSubmit()); // yazdıkları kaybolmaz
    submit.disabled = true;
    submit.textContent = 'Kontrol ediliyor…';
    try {
      const result = await api.createPost({
        title: title.value.trim(),
        content: content.value.trim(),
        category_id: draft.category_id,
        tags: draft.tags,
      });
      if (result.state === 'published') {
        go(`#/konu/${result.id}`);
        toast('Sorun yayında');
        return;
      }
      showVerdict(note, result);
    } catch (error) {
      note.hidden = false;
      note.className = 'form-note bad';
      note.textContent = error.message;
    }
    submit.disabled = false;
    submit.textContent = 'Soruyu paylaş';
  }

  /* Benzer sorular */
  const similar = el('div', { class: 'similar' });
  let ticket = 0;
  let timer;
  async function look() {
    const q = title.value.trim();
    const mine = (ticket += 1);
    if (q.length < 3)
      return similar.replaceChildren(
        el('p', { class: 'hint' }, 'Başlığı yazmaya başla. Aynı sorun daha önce çözüldüyse burada görünecek.'),
      );
    const found = await api.suggestions(q).catch(() => []);
    if (mine !== ticket) return;
    if (!found.length) return similar.replaceChildren(el('p', { class: 'hint' }, 'Buna benzeyen soru yok. Sormaya devam et.'));
    const details = await Promise.all(found.slice(0, 3).map((p) => api.post(p.id)));
    if (mine !== ticket) return;
    similar.replaceChildren(...details.map((p, i) => candidate(p, q, i === 0)));
  }
  function candidate(p, q, openFirst) {
    const answer = p.comments.find((c) => c.id === p.solution_id);
    return el(
      'details',
      { class: 'candidate', open: openFirst && Boolean(answer) },
      el(
        'summary',
        {},
        el('span', { class: 'ask-title' }, marked(p.title, q)),
        answer
          ? el('span', { class: 'state ok' }, icon('check'), 'Çözüldü')
          : el('span', { class: 'state' }, p.comments.length ? `${p.comments.length} yanıt` : 'Yanıt yok'),
      ),
      answer ? rich(answer.content) : el('p', {}, p.content),
      el(
        'div',
        { class: 'candidate-foot' },
        answer &&
          el(
            'button',
            {
              type: 'button',
              class: 'btn primary',
              onclick: async (event) => {
                const button = event.currentTarget;
                if (!ctx.user) return ctx.askLogin('Çözümü kaydetmek için', () => button.click());
                await api.helped(p.id, q);
                similar.replaceChildren(
                  el(
                    'div',
                    { class: 'solved-it' },
                    icon('check'),
                    el('p', {}, el('b', {}, 'Harika, sormana gerek kalmadı.'), 'Bir tekrar soru daha önlendi.'),
                    el('a', { class: 'btn quiet', href: `#/konu/${p.id}` }, 'Soruya git'),
                  ),
                );
              },
            },
            'Bu sorunumu çözdü',
          ),
        el('a', { class: 'btn quiet', href: `#/konu/${p.id}` }, 'Tartışmayı aç'),
      ),
    );
  }
  title.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(look, 300);
  });
  ctx.onLeave(() => clearTimeout(timer));
  look();
  ctx.setTitle('Soru sor');

  /* Dar ekranda benzer sorular başlığın hemen altına gelir, yoksa öğrenci onları geç görür. */
  const hintBox = el('section', { class: 'similar-box' }, el('h3', {}, 'Önce şunlara bir bak'), similar);
  const rail = el('aside', { class: 'rail' });
  const narrow = matchMedia('(max-width: 1080px)');
  const place = () => {
    if (narrow.matches) title.after(hintBox);
    else rail.append(hintBox);
  };
  narrow.addEventListener('change', place);
  ctx.onLeave(() => narrow.removeEventListener('change', place));
  place();

  return el(
    'div',
    { class: 'columns ask-page' },
    el('section', { class: 'center' }, el('h1', { class: 'page-title' }, 'Soru sor'), form),
    rail,
  );
}
