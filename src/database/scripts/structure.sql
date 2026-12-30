CREATE DATABASE test;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    progress INT DEFAULT 0,
    max_chars SMALLINT DEFAULT 1
);

CREATE TABLE IF NOT EXISTS adventures (
    id UUID PRIMARY KEY,
    name VARCHAR(100),
    progression SMALLINT,
    xp SMALLINT,
    rewards TEXT
);

CREATE TABLE IF NOT EXISTS characters (
    id UUID PRIMARY KEY,
    owner TEXT NOT NULL,
    name VARCHAR(100),
    class VARCHAR(50),
    specie VARCHAR(100),
    image TEXT,
    xp INT DEFAULT 0,
    money TEXT,
    created_at DATE DEFAULT CURRENT_DATE,

    FOREIGN KEY (owner) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS user_adventures (
    user_id TEXT NOT NULL,
    adventure_id UUID,
    created_at DATE DEFAULT CURRENT_DATE,
    extra_progression INT,
    description TEXT,

    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (adventure_id) REFERENCES adventures(id)
);

CREATE TABLE IF NOT EXISTS character_adventures (
    char_id UUID NOT NULL,
    adventure_id UUID,
    created_at DATE DEFAULT CURRENT_DATE,
    extra_xp INT,
    description TEXT,

    FOREIGN KEY (char_id) REFERENCES characters(id),
    FOREIGN KEY (adventure_id) REFERENCES adventures(id)
);

CREATE TABLE IF NOT EXISTS bank_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    character_id UUID NOT NULL,
    type VARCHAR(20) NOT NULL,
    amount BIGINT,
    message_url TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
);

ALTER TABLE adventures 
ALTER COLUMN id SET DEFAULT gen_random_uuid();

ALTER TABLE characters 
ALTER COLUMN id SET DEFAULT gen_random_uuid();

ALTER TABLE characters
ALTER COLUMN image SET DEFAULT 'https://blob.squarecloud.dev/pub/384443501775028242/MidgardRPG/Silhouette.png';

ALTER TABLE adventures
ADD COLUMN IF NOT EXISTS date DATE;

ALTER TABLE adventures
ADD COLUMN IF NOT EXISTS description TEXT;

ALTER TABLE adventures
ADD COLUMN IF NOT EXISTS type VARCHAR(50);

ALTER TABLE adventures
ADD COLUMN IF NOT EXISTS master_id TEXT REFERENCES users(id);

CREATE INDEX IF NOT EXISTS idx_characters_owner ON characters (owner);
CREATE INDEX IF NOT EXISTS idx_user_adventures_adventure_id ON user_adventures (adventure_id);
CREATE INDEX IF NOT EXISTS idx_character_adventures_adventure_id ON character_adventures (adventure_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_user_adventures_user_adventure_unique
ON user_adventures (user_id, adventure_id)
WHERE adventure_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_character_adventures_char_adventure_unique
ON character_adventures (char_id, adventure_id)
WHERE adventure_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_adventures_master_id ON adventures (master_id);
CREATE INDEX IF NOT EXISTS idx_bank_transactions_character_id ON bank_transactions (character_id);
