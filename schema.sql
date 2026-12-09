CREATE TABLE IF NOT EXISTS users (
    id          BIGINT PRIMARY KEY,
    username    TEXT,
    full_name   TEXT NOT NULL DEFAULT '',
    points      INTEGER NOT NULL DEFAULT 0 CHECK (points >= 0),
    is_banned   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS wallets (
    user_id     BIGINT PRIMARY KEY REFERENCES users(id),
    balance_iqd BIGINT NOT NULL DEFAULT 0 CHECK (balance_iqd >= 0)
);

CREATE TABLE IF NOT EXISTS platforms (
    id        SERIAL PRIMARY KEY,
    slug      TEXT UNIQUE NOT NULL,
    title     TEXT NOT NULL,
    emoji     TEXT NOT NULL DEFAULT '',
    sort      INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS providers (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL,
    api_url     TEXT NOT NULL,
    api_key_env TEXT NOT NULL,          -- اسم المتغير الذي يحمل المفتاح، لا المفتاح نفسه
    is_active   BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS services (
    id                  SERIAL PRIMARY KEY,
    platform_id         INTEGER NOT NULL REFERENCES platforms(id),
    title               TEXT NOT NULL,
    description         TEXT NOT NULL DEFAULT '',
    price_iqd           BIGINT NOT NULL CHECK (price_iqd >= 0),
    cost_iqd            BIGINT NOT NULL DEFAULT 0 CHECK (cost_iqd >= 0),
    min_qty             INTEGER NOT NULL DEFAULT 1 CHECK (min_qty >= 1),
    max_qty             INTEGER NOT NULL DEFAULT 1 CHECK (max_qty >= min_qty),
    exec_mode           TEXT NOT NULL DEFAULT 'manual' CHECK (exec_mode IN ('manual','api')),
    provider_id         INTEGER REFERENCES providers(id),
    provider_service_id TEXT,
    is_active           BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS orders (
    id              SERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id),
    service_id      INTEGER NOT NULL REFERENCES services(id),
    quantity        INTEGER NOT NULL CHECK (quantity >= 1),
    total_iqd       BIGINT NOT NULL CHECK (total_iqd >= 0),
    details         TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','review','processing','completed','cancelled','failed')),
    idempotency_key TEXT UNIQUE,         -- يمنع تكرار الطلب نفسه
    provider_order_id TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS transactions (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id),
    amount_iqd BIGINT NOT NULL,          -- موجب = شحن/استرجاع، سالب = خصم
    kind       TEXT NOT NULL CHECK (kind IN ('topup','order','refund','adjust')),
    order_id   INTEGER REFERENCES orders(id),
    note       TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- لا يمكن خصم الطلب نفسه مرتين ولا استرجاعه مرتين
CREATE UNIQUE INDEX IF NOT EXISTS uq_tx_order_kind
    ON transactions(order_id, kind) WHERE order_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS recovery_requests (
    id          SERIAL PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id),
    platform_id INTEGER NOT NULL REFERENCES platforms(id),
    issue       TEXT NOT NULL,
    account_ref TEXT NOT NULL DEFAULT '',
    details     TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending','review','processing','completed','cancelled')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS admins (
    user_id  BIGINT PRIMARY KEY,
    added_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS notifications (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id),
    text       TEXT NOT NULL,
    sent       BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS admin_logs (
    id         BIGSERIAL PRIMARY KEY,
    admin_id   BIGINT NOT NULL,
    action     TEXT NOT NULL,
    details    TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- المنصات والأقسام فقط. الخدمات والأسعار يضيفها المدير من لوحة الإدارة.
INSERT INTO platforms (slug, title, emoji, sort) VALUES
    ('instagram', 'Instagram', '📸', 1),
    ('tiktok',    'TikTok',    '🎵', 2),
    ('facebook',  'Facebook',  '📘', 3),
    ('youtube',   'YouTube',   '▶️', 4),
    ('telegram',  'Telegram',  '✈️', 5),
    ('twitter',   'Twitter',   '𝕏',  6),
    ('snapchat',  'Snapchat',  '👻', 7),
    ('whatsapp',  'WhatsApp',  '💬', 8),
    ('threads',   'Threads',   '🧵', 9),
    ('games',     'الألعاب والشحن',          '🎮', 10),
    ('telecom',   'آسيا سيل وزين وأثير',     '📱', 11),
    ('itunes',    'iTunes',    '🍎', 12)
ON CONFLICT (slug) DO NOTHING;
