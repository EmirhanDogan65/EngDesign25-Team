// Konu sayfası: soru, kabul edilen çözüm, yanıt ağacı ve tartışma haritası.
import { api } from '../api.js';
import { discussionMap, fitLines, layThread, mapLegend, pathTo } from '../tree.js';
import { ago, avatar, category, composer, dialog, el, icon, person, rich, showVerdict, tagLink, toast } from '../ui.js';
import { go } from '../route.js';

export default async function topic(ctx, rawId) {
  const id = Number(rawId);
  let post = await api.post(id);
  const page = el('div', { class: 'columns topic' });
  let watching = post.watching || [];

  const reload = async () => {
    post = await api.post(id);
    draw();
  };
  const member = (what) => ctx.user || (ctx.askLogin(what, reload), null);
  const shut = new Set(); // kapatılan dallar, sayfa yenilenince de kapalı kalır

  ctx.onLive((event) => {
    if (event.type === 'presence' && event.post_id === id) {
      watching = event.names;
      drawWatching();
    }
    if (event.type === 'reply.created' && event.post_id === id && event.username !== ctx.user?.username)
      offer(`${event.name} yanıtladı, göster`, event.comment_id);
    if (event.type === 'post.changed' && event.post_id === id) {
      if (writing()) offer('Bu soru değişti, göster');
      else reload();
    }
  });

  const watchBox = el('div', { class: 'watching' });
  const drawWatching = () =>
    watchBox.replaceChildren(
      ...(watching.length > 1
        ? [
            el(
              'span',
              { class: 'faces' },
              watching.slice(0, 4).map((name) => avatar(name)),
            ),
            `${watching.length} kişi şu an bu soruda`,
          ]
        : []),
    );

  const writing = () => page.contains(document.activeElement) && document.activeElement.tagName === 'TEXTAREA';

  /** Yeni gelen yanıt ekranı kaydırmaz. Üye hazır olunca düğmeye basar. */
  function offer(text, commentId) {
    page.querySelector('.new-pill')?.remove();
    const pill = el(
      'button',
      {
        class: 'new-pill',
        type: 'button',
        onclick: async () => {
          pill.remove();
          await reload();
          if (commentId) jump(commentId);
        },
      },
      icon('down'),
      text,
    );
    page.append(pill);
  }

  function jump(commentId) {
    const target = commentId ? page.querySelector(`[data-comment="${commentId}"]`) : page.querySelector('.question');
    if (!target) return;
    for (let box = target; box; box = box.parentElement.closest('.comment')) {
      box.classList.remove('shut');
      shut.delete(Number(box.dataset.comment));
    }
    target.scrollIntoView({
      block: 'center',
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
    });
    target.classList.remove('flash');
    requestAnimationFrame(() => target.classList.add('flash'));
  }

  /* Yazılmakta olan yanıtlar sayfa yenilenince kaybolmaz: ana kutu hep aynı öğe, açık yanıt formu yerine geri konur. */
  const write = composer({
    label: 'Yanıtın',
    placeholder: 'Yanıtını yaz',
    submit: 'Yanıtı paylaş',
    onSubmit: (content) => send(null)(content),
  });

  function draw() {
    const openForm = page.querySelector('.slot > .composer');
    const openAt = openForm?.closest('.comment').dataset.comment;
    const mapOpen = page.querySelector('.map-fold')?.open;
    const path = pathTo(post.comments, post.solution_id);
    const solution = post.comments.find((c) => c.id === post.solution_id);
    const thread = el('div', { class: 'thread' });
    layThread(post.comments, thread, (c, place) => comment(c, place, path));
    const map = () =>
      discussionMap({
        comments: post.comments,
        author: post.author_name,
        solutionId: post.solution_id,
        onPick: jump,
      });

    const similar =
      post.similar?.length > 0 &&
      el(
        'section',
        {},
        el('h3', {}, 'Benzer sorular'),
        el(
          'ul',
          { class: 'plain-links' },
          post.similar.map((s) =>
            el(
              'li',
              {},
              el(
                'a',
                { href: `#/konu/${s.id}` },
                s.title,
                s.solution_id && el('span', { class: 'state ok' }, icon('check'), 'Çözüldü'),
              ),
            ),
          ),
        ),
      );

    page.replaceChildren(
      el(
        'section',
        { class: 'center' },
        el('a', { class: 'back', href: '#/' }, icon('back'), 'Tüm sorular'),
        question(),
        solution && accepted(solution),
        post.comments.length > 2 &&
          el('details', { class: 'map-fold', open: mapOpen }, el('summary', {}, icon('map'), 'Tartışma haritası'), map()),
        el('h2', { class: 'count' }, post.comments.length ? `${post.comments.length} yanıt` : 'Henüz yanıt yok'),
        thread,
        write,
      ),
      el(
        'aside',
        { class: 'rail' },
        post.comments.length > 0 &&
          el('section', { class: 'map-card' }, el('h3', {}, 'Tartışma haritası'), map(), solution && mapLegend()),
        similar,
      ),
    );
    if (openForm) page.querySelector(`[data-comment="${openAt}"] > .comment-main > .fold > .slot`)?.append(openForm);
    drawWatching();
    followScroll();
    sizes.disconnect();
    sizes.observe(thread);
  }

  const accepted = (c) =>
    el(
      'section',
      { class: 'solution' },
      el('h2', {}, icon('check'), 'Kabul edilen çözüm'),
      rich(c.content),
      el(
        'div',
        { class: 'solution-foot' },
        avatar(c.author_name),
        el('span', {}, person(c.author_name, c.author_username), `, ${ago(c.created_at)}`),
        el('button', { class: 'btn quiet push', type: 'button', onclick: () => jump(c.id) }, 'Tartışmada göster'),
      ),
    );

  function question() {
    const score = post.likes_count - post.dislikes_count;
    const voteButton = (value, name, label) =>
      el(
        'button',
        {
          type: 'button',
          class: post.my_vote === value ? 'on' : '',
          'aria-label': label,
          'aria-pressed': String(post.my_vote === value),
          disabled: post.is_owner,
          onclick: async () => {
            if (!member('Oy vermek için')) return;
            await api.vote(id, post.my_vote === value ? 0 : value); // aynı düğme ikinci kez oyu kaldırır
            await reload();
          },
        },
        icon(name),
      );
    const saveButton = el(
      'button',
      {
        type: 'button',
        class: post.saved ? 'act on' : 'act',
        'aria-pressed': String(Boolean(post.saved)),
        onclick: async () => {
          if (!member('Soruyu kaydetmek için')) return;
          await api.save(id, !post.saved);
          await reload();
        },
      },
      icon('save'),
      post.saved ? 'Kaydedildi' : 'Kaydet',
    );
    return el(
      'article',
      { class: 'question' },
      el(
        'div',
        { class: 'vote' },
        voteButton(1, 'up', 'Beğen'),
        el('b', { title: `${post.likes_count} beğeni, ${post.dislikes_count} beğenmeme` }, score),
        voteButton(-1, 'down', 'Beğenme'),
      ),
      el(
        'div',
        { class: 'question-main' },
        el('h1', {}, post.title),
        el(
          'div',
          { class: 'meta' },
          avatar(post.author_name),
          el('span', {}, person(post.author_name, post.author_username), ` sordu, ${ago(post.created_at)}`),
          post.edited_at && el('span', {}, 'düzenlendi'),
          category(post.category_id, post.category_name),
          post.tags.map(tagLink),
        ),
        rich(post.content),
        el(
          'div',
          { class: 'acts' },
          el(
            'button',
            {
              type: 'button',
              class: 'act',
              onclick: () => page.querySelector('.thread + .composer')?.focusArea(),
            },
            icon('reply'),
            'Yanıtla',
          ),
          saveButton,
          post.is_owner && el('button', { type: 'button', class: 'act', onclick: editPost }, icon('edit'), 'Düzenle'),
          post.is_owner &&
            el(
              'button',
              {
                type: 'button',
                class: 'act',
                onclick: () =>
                  confirmDelete('Bu soru ve altındaki tüm yanıtlar silinecek.', async () => {
                    await api.deletePost(id);
                    go('#/');
                    toast('Soru silindi');
                  }),
              },
              icon('trash'),
              'Sil',
            ),
          !post.is_owner && reportButton('post', id),
        ),
      ),
      watchBox,
    );
  }

  const send = (parentId, close) => async (content) => {
    if (!member('Yanıt yazmak için')) return { state: 'pending', detail: 'Yazdığın duruyor. Giriş yapınca yeniden paylaş.' };
    const result = await api.reply(id, content, parentId);
    if (result.state === 'published') {
      close?.();
      await reload();
      jump(result.id);
    }
    return result;
  };

  function comment(c, place, path) {
    const kids = el('div', { class: 'kids' });
    const slot = el('div', { class: 'slot' });
    const open = (form) => {
      const same = slot.firstChild?.dataset?.kind === form.dataset.kind;
      slot.replaceChildren(...(same ? [] : [form]));
      if (!same) form.focusArea();
    };
    const body = c.deleted ? el('p', { class: 'gone' }, 'Bu yanıt silindi.') : rich(c.content);
    if (!c.deleted && place.flat && place.parent) body.firstChild?.prepend(el('span', { class: 'to' }, `@${place.parent.author_name}`), ' ');

    const replyTo = () => {
      if (!member('Yanıt yazmak için')) return;
      const form = composer({
        label: 'Yanıtın',
        placeholder: `${c.author_name} adlı üyeye yanıt yaz`,
        submit: 'Yanıtla',
        onSubmit: send(c.id, () => form.remove()),
        onCancel: () => form.remove(),
      });
      form.dataset.kind = 'reply';
      open(form);
    };
    const edit = () => {
      const form = composer({
        label: 'Yanıtı düzenle',
        placeholder: '',
        submit: 'Kaydet',
        value: c.content,
        onSubmit: async (content) => {
          const result = await api.editReply(c.id, content);
          if (result.state === 'published') {
            form.remove();
            await reload();
          }
          return result;
        },
        onCancel: () => form.remove(),
      });
      form.dataset.kind = 'edit';
      open(form);
    };
    const like = async () => {
      if (!member('Beğenmek için')) return;
      await api.likeReply(c.id, !c.my_like);
      await reload();
    };
    const accept = async () => {
      await api.solve(id, c.id === post.solution_id ? null : c.id);
      await reload();
      toast(c.id === post.solution_id ? 'Çözüm işareti kaldırıldı' : 'Çözüm olarak işaretlendi');
    };

    const node = el(
      'div',
      {
        class: ['comment', path.has(c.id) && 'on-path', c.id === post.solution_id && 'is-solution', shut.has(c.id) && 'shut']
          .filter(Boolean)
          .join(' '),
        'data-comment': c.id,
      },
      el(
        'div',
        { class: 'gutter' },
        c.deleted ? el('span', { class: 'avatar ghost' }) : avatar(c.author_name),
        place.hasKids &&
          !place.flat &&
          c.depth < 4 &&
          el('button', {
            class: 'line',
            type: 'button',
            'aria-label': `${place.size} yanıtı gizle`,
            onclick: () => {
              shut.add(c.id);
              node.classList.add('shut');
            },
          }),
      ),
      el(
        'div',
        { class: 'comment-main' },
        el(
          'div',
          { class: 'who' },
          c.deleted ? el('b', {}, 'Silinmiş yanıt') : person(c.author_name, c.author_username),
          !c.deleted && c.author_username === post.author_username && el('span', { class: 'badge' }, 'soruyu soran'),
          c.id === post.solution_id && el('span', { class: 'badge solid' }, 'çözüm'),
          el('span', {}, ago(c.created_at)),
          c.edited_at && el('span', {}, 'düzenlendi'),
        ),
        el(
          'button',
          {
            class: 'unfold',
            type: 'button',
            onclick: () => {
              shut.delete(c.id);
              node.classList.remove('shut');
            },
          },
          `${place.size} yanıtı göster`,
        ),
        el(
          'div',
          { class: 'fold' },
          body,
          !c.deleted &&
            el(
              'div',
              { class: 'acts' },
              el(
                'button',
                {
                  type: 'button',
                  class: c.my_like ? 'act on' : 'act',
                  'aria-pressed': String(Boolean(c.my_like)),
                  'aria-label': 'Yanıtı beğen',
                  disabled: c.is_mine,
                  onclick: like,
                },
                icon('up'),
                c.likes_count,
              ),
              el('button', { type: 'button', class: 'act', onclick: replyTo }, icon('reply'), 'Yanıtla'),
              post.is_owner &&
                el(
                  'button',
                  { type: 'button', class: 'act', onclick: accept },
                  icon('check'),
                  c.id === post.solution_id ? 'İşareti kaldır' : 'Çözüm bu',
                ),
              c.is_mine && el('button', { type: 'button', class: 'act', onclick: edit }, icon('edit'), 'Düzenle'),
              c.is_mine &&
                el(
                  'button',
                  {
                    type: 'button',
                    class: 'act',
                    onclick: () =>
                      confirmDelete('Yanıtın silinecek. Altındaki yanıtlar kalır.', async () => {
                        await api.deleteReply(c.id);
                        await reload();
                      }),
                  },
                  icon('trash'),
                  'Sil',
                ),
              !c.is_mine && reportButton('comment', c.id),
            ),
          slot,
          kids,
        ),
      ),
    );
    return { node, kids };
  }

  const reportButton = (kind, targetId) =>
    el(
      'button',
      {
        type: 'button',
        class: 'act faint',
        onclick: () => {
          if (!member('Bildirmek için')) return;
          const reasons = ['Hakaret içeriyor', 'Konuyla ilgisi yok', 'Reklam veya spam'];
          const box = dialog(
            'Neden bildiriyorsun?',
            el(
              'div',
              { class: 'choices' },
              reasons.map((reason) =>
                el(
                  'button',
                  {
                    type: 'button',
                    class: 'choice',
                    onclick: async () => {
                      await api.report(kind, targetId, reason);
                      box.close();
                      toast('Moderatöre iletildi');
                    },
                  },
                  reason,
                ),
              ),
            ),
          );
        },
      },
      icon('flag'),
      el('span', {}, 'Bildir'),
    );

  const confirmDelete = (text, run) => {
    const box = dialog(
      'Silmek istiyor musun?',
      el('p', {}, text),
      el(
        'div',
        { class: 'dialog-foot' },
        el('button', { type: 'button', class: 'btn quiet', onclick: () => box.close() }, 'Vazgeç'),
        el(
          'button',
          {
            type: 'button',
            class: 'btn danger',
            onclick: async () => {
              box.close();
              await run();
            },
          },
          'Sil',
        ),
      ),
    );
  };

  function editPost() {
    const title = el('input', {
      type: 'text',
      value: post.title,
      maxlength: 160,
      'aria-label': 'Başlık',
      class: 'field',
    });
    const area = el('textarea', { rows: 8, 'aria-label': 'Açıklama', class: 'field' });
    area.value = post.content;
    const note = el('p', { class: 'form-note', hidden: true });
    const box = dialog(
      'Soruyu düzenle',
      title,
      area,
      note,
      el(
        'div',
        { class: 'dialog-foot' },
        el(
          'button',
          {
            type: 'button',
            class: 'btn primary',
            onclick: async () => {
              const result = await api.editPost(id, {
                title: title.value.trim(),
                content: area.value.trim(),
                category_id: post.category_id,
                tags: post.tags,
              });
              if (result.state === 'published') {
                box.close();
                await reload();
                toast('Değişiklik kaydedildi');
              } else showVerdict(note, result);
            },
          },
          'Kaydet',
        ),
      ),
    );
  }

  /** Ekranda görünen yanıtlar haritada da belirginleşir. */
  let watcher;
  function followScroll() {
    watcher?.disconnect();
    watcher = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          const commentId = entry.target.closest('.comment').dataset.comment;
          page
            .querySelectorAll(`[data-map="${commentId}"]`)
            .forEach((name) => name.classList.toggle('seen', entry.isIntersecting));
        }
      },
      { rootMargin: '-80px 0px -20% 0px' },
    );
    page.querySelectorAll('.who').forEach((node) => watcher.observe(node));
  }
  const sizes = new ResizeObserver(([entry]) => fitLines(entry.target)); // yanıt açılınca, kapanınca veya ekran değişince
  ctx.onLeave(() => {
    watcher?.disconnect();
    sizes.disconnect();
  });

  draw();
  ctx.setTitle(post.title);
  return page;
}
