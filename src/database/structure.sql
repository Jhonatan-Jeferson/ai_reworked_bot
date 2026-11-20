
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
    adventure_id UUID NOT NULL,
    created_at DATE DEFAULT CURRENT_DATE,
    extra_progression SMALLINT,

    PRIMARY KEY (user_id, adventure_id),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (adventure_id) REFERENCES adventures(id)
);

CREATE TABLE IF NOT EXISTS character_adventures (
    char_id UUID NOT NULL,
    adventure_id UUID NOT NULL,
    created_at DATE DEFAULT CURRENT_DATE,
    extra_xp SMALLINT,

    PRIMARY KEY (char_id, adventure_id),
    FOREIGN KEY (char_id) REFERENCES characters(id),
    FOREIGN KEY (adventure_id) REFERENCES adventures(id)
);

ALTER TABLE adventures 
ALTER COLUMN id SET DEFAULT gen_random_uuid();

ALTER TABLE characters 
ALTER COLUMN id SET DEFAULT gen_random_uuid();

ALTER TABLE adventures
ADD COLUMN date DATE;

CREATE INDEX idx_characters_owner ON characters (owner);
CREATE INDEX idx_user_adventures_adventure_id ON user_adventures (adventure_id);
CREATE INDEX idx_character_adventures_adventure_id ON character_adventures (adventure_id);