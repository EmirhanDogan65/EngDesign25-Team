// Sunucuyla konuşan tek dosya. Sayfalar fetch çağırmaz, yalnızca buradaki işlevleri kullanır.

async function call(method, path, body) {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (response.ok) return data;
  if (data.state) return data; // moderasyon kararı: { state: 'blocked', detail, item_id }
  throw Object.assign(new Error(data.detail || 'Sunucuya ulaşılamadı. Tekrar dene.'), {
    status: response.status,
  });
}

const query = (params) => {
  const filled = Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== '');
  return filled.length ? `?${new URLSearchParams(filled)}` : '';
};

/** Engellenen yazıya "moderatör baksın" yolunu ekler. */
const withAppeal = (result) =>
  result.state === 'blocked' && result.item_id
    ? { ...result, appeal: () => call('POST', `/moderation/${result.item_id}/appeal`, {}) }
    : result;

export const api = {
  session: () => call('GET', '/session'),
  login: (username, password) => call('POST', '/login', { username, password }),
  register: (username, password) => call('POST', '/register', { username, password }),
  logout: () => call('POST', '/logout', {}),

  sidebar: () => call('GET', '/sidebar'),
  posts: (filters = {}) => call('GET', `/posts${query(filters)}`),
  post: (id) => call('GET', `/posts/${id}`),
  suggestions: (q) => call('GET', `/suggestions${query({ q })}`),
  createPost: async (post) => withAppeal(await call('POST', '/posts', post)),
  editPost: async (id, post) => withAppeal(await call('PATCH', `/posts/${id}`, post)),
  deletePost: (id) => call('DELETE', `/posts/${id}`),
  vote: (id, value) => call('PUT', `/posts/${id}/vote`, { value }),
  save: (id, on) => call('PUT', `/posts/${id}/save`, { on }),
  solve: (id, commentId) => call('PUT', `/posts/${id}/solution`, { comment_id: commentId }),
  helped: (id, q) => call('POST', `/posts/${id}/helped`, { q }),

  reply: async (postId, content, parentId = null) =>
    withAppeal(await call('POST', `/posts/${postId}/comments`, { content, parent_id: parentId })),
  editReply: async (id, content) => withAppeal(await call('PATCH', `/comments/${id}`, { content })),
  deleteReply: (id) => call('DELETE', `/comments/${id}`),
  likeReply: (id, on) => call('PUT', `/comments/${id}/like`, { on }),
  report: (kind, id, reason) => call('POST', '/reports', { kind, id, reason }),

  user: (username) => call('GET', `/users/${encodeURIComponent(username)}`),
  notifications: () => call('GET', '/notifications'),
  readNotifications: () => call('PUT', '/notifications/read', {}),

  moderation: () => call('GET', '/moderation'),
  decide: (itemId, decision) => call('PUT', `/moderation/${itemId}`, { decision }),

  lab: (q) => call('GET', `/lab${query({ q })}`),
  labResults: () => call('GET', '/lab/results'),

  /** Canlı yayın. Sunucu olay gönderir, tarayıcı yalnızca dinler. Kapatma işlevi döner. */
  live(postId, onEvent) {
    const source = new EventSource(`/api/live${query({ post_id: postId })}`);
    source.onmessage = (message) => onEvent(JSON.parse(message.data));
    return () => source.close();
  },
};
