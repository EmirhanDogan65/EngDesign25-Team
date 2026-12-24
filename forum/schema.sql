PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL CHECK(username NOT GLOB '*[^a-z0-9_-]*' AND length(username) BETWEEN 3 AND 24),
    name TEXT NOT NULL,
    password_hash BLOB,
    salt BLOB,
    role TEXT NOT NULL DEFAULT 'member' CHECK(role IN ('member','moderator')),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY,
    author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    edited_at TEXT
);
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS post_tags (
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY(post_id,tag_id)
);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY,
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    parent_id INTEGER,
    depth INTEGER NOT NULL CHECK(depth>=0),
    created_at TEXT NOT NULL,
    edited_at TEXT,
    deleted_at TEXT,
    UNIQUE(post_id,id),
    FOREIGN KEY(post_id,parent_id) REFERENCES comments(post_id,id)
);
CREATE TABLE IF NOT EXISTS votes (
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    value INTEGER NOT NULL CHECK(value IN (-1,1)),
    PRIMARY KEY(post_id,user_id)
);
CREATE TABLE IF NOT EXISTS solutions (
    post_id INTEGER PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE,
    comment_id INTEGER NOT NULL,
    FOREIGN KEY(post_id,comment_id) REFERENCES comments(post_id,id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS comment_likes (
    comment_id INTEGER NOT NULL REFERENCES comments(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY(comment_id,user_id)
);
CREATE TABLE IF NOT EXISTS saves (
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY(post_id,user_id)
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    post_id INTEGER REFERENCES posts(id) ON DELETE CASCADE,
    comment_id INTEGER REFERENCES comments(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    read_at TEXT
);
CREATE TABLE IF NOT EXISTS moderation_items (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL CHECK(source IN ('model','report','appeal')),
    author_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    post_id INTEGER REFERENCES posts(id) ON DELETE CASCADE,
    comment_id INTEGER REFERENCES comments(id) ON DELETE CASCADE,
    payload TEXT,
    reason TEXT,
    state TEXT NOT NULL CHECK(state IN ('blocked','open','closed')),
    created_at TEXT NOT NULL,
    decided_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    decided_at TEXT
);
CREATE TABLE IF NOT EXISTS moderation_log (
    id INTEGER PRIMARY KEY,
    decision TEXT NOT NULL CHECK(decision IN ('publish','review','block','remove')),
    method TEXT NOT NULL CHECK(method IN ('gemini','local','moderator')),
    ms INTEGER NOT NULL CHECK(ms>=0),
    excerpt TEXT NOT NULL CHECK(length(excerpt)<=40),
    created_at TEXT NOT NULL,
    cause TEXT CHECK(cause IS NULL OR length(cause)<=40)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_report_per_content ON moderation_items(post_id,coalesce(comment_id,0)) WHERE source='report' AND state='open';
CREATE TABLE IF NOT EXISTS embeddings (
    post_id INTEGER PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE,
    model TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    vector BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS helped (
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    query TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(post_id,user_id)
);
CREATE VIRTUAL TABLE IF NOT EXISTS posts_tri USING fts5(title,tags,content,tokenize='trigram');
CREATE VIRTUAL TABLE IF NOT EXISTS posts_fts USING fts5(title,tags,content);
CREATE TRIGGER IF NOT EXISTS fts_ai AFTER INSERT ON posts BEGIN
    INSERT INTO posts_fts(rowid,title,tags,content) VALUES(new.id,new.title,'',new.content);
END;
CREATE TRIGGER IF NOT EXISTS fts_ad AFTER DELETE ON posts BEGIN
    DELETE FROM posts_fts WHERE rowid=old.id;
END;
CREATE TRIGGER IF NOT EXISTS fts_au AFTER UPDATE OF title,content ON posts BEGIN
    UPDATE posts_fts SET title=new.title,content=new.content WHERE rowid=new.id;
END;
CREATE TRIGGER IF NOT EXISTS posts_tri_ai AFTER INSERT ON posts BEGIN
    INSERT INTO posts_tri(rowid,title,tags,content) VALUES(new.id,fold(new.title),'',fold(new.content));
END;
CREATE TRIGGER IF NOT EXISTS posts_tri_ad AFTER DELETE ON posts BEGIN
    DELETE FROM posts_tri WHERE rowid=old.id;
END;
CREATE TRIGGER IF NOT EXISTS posts_tri_au AFTER UPDATE OF title,content ON posts BEGIN
    UPDATE posts_tri SET title=fold(new.title),content=fold(new.content) WHERE rowid=new.id;
END;
CREATE TRIGGER IF NOT EXISTS pt_ai AFTER INSERT ON post_tags BEGIN
    UPDATE posts_tri SET tags=fold(coalesce((SELECT group_concat(t.name,' ') FROM post_tags x JOIN tags t ON t.id=x.tag_id WHERE x.post_id=new.post_id),'')) WHERE rowid=new.post_id;
END;
CREATE TRIGGER IF NOT EXISTS pt_ad AFTER DELETE ON post_tags BEGIN
    UPDATE posts_tri SET tags=fold(coalesce((SELECT group_concat(t.name,' ') FROM post_tags x JOIN tags t ON t.id=x.tag_id WHERE x.post_id=old.post_id),'')) WHERE rowid=old.post_id;
END;
CREATE TRIGGER IF NOT EXISTS fts_pt_ai AFTER INSERT ON post_tags BEGIN
    UPDATE posts_fts SET tags=coalesce((SELECT group_concat(t.name,' ') FROM post_tags x JOIN tags t ON t.id=x.tag_id WHERE x.post_id=new.post_id),'') WHERE rowid=new.post_id;
END;
CREATE TRIGGER IF NOT EXISTS fts_pt_ad AFTER DELETE ON post_tags BEGIN
    UPDATE posts_fts SET tags=coalesce((SELECT group_concat(t.name,' ') FROM post_tags x JOIN tags t ON t.id=x.tag_id WHERE x.post_id=old.post_id),'') WHERE rowid=old.post_id;
END;
CREATE TRIGGER IF NOT EXISTS tag_au AFTER UPDATE OF name ON tags BEGIN
    UPDATE posts_fts SET tags=coalesce((SELECT group_concat(t.name,' ') FROM post_tags x JOIN tags t ON t.id=x.tag_id WHERE x.post_id=posts_fts.rowid),'') WHERE rowid IN (SELECT post_id FROM post_tags WHERE tag_id=new.id);
    UPDATE posts_tri SET tags=fold(coalesce((SELECT group_concat(t.name,' ') FROM post_tags x JOIN tags t ON t.id=x.tag_id WHERE x.post_id=posts_tri.rowid),'')) WHERE rowid IN (SELECT post_id FROM post_tags WHERE tag_id=new.id);
END;
CREATE TRIGGER IF NOT EXISTS mapping_au AFTER UPDATE OF tag_id,post_id ON post_tags BEGIN
    UPDATE posts_fts SET tags=coalesce((SELECT group_concat(t.name,' ') FROM post_tags x JOIN tags t ON t.id=x.tag_id WHERE x.post_id=posts_fts.rowid),'') WHERE rowid IN (old.post_id,new.post_id);
    UPDATE posts_tri SET tags=fold(coalesce((SELECT group_concat(t.name,' ') FROM post_tags x JOIN tags t ON t.id=x.tag_id WHERE x.post_id=posts_tri.rowid),'')) WHERE rowid IN (old.post_id,new.post_id);
END;
CREATE TRIGGER IF NOT EXISTS comment_depth BEFORE INSERT ON comments WHEN new.depth != CASE WHEN new.parent_id IS NULL THEN 0 ELSE coalesce((SELECT depth+1 FROM comments WHERE id=new.parent_id AND post_id=new.post_id),-1) END BEGIN
    SELECT RAISE(ABORT,'invalid comment parent/depth');
END;
CREATE TRIGGER IF NOT EXISTS comment_parent_bu BEFORE UPDATE OF post_id,parent_id,depth ON comments BEGIN
    SELECT RAISE(ABORT,'comment relationships are immutable');
END;
