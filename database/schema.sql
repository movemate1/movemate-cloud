
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE statements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    file_name VARCHAR(255) NOT NULL,
    file_path TEXT NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    uploaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    statement_id UUID REFERENCES statements(id) ON DELETE SET NULL,

    merchant_raw VARCHAR(255),
    merchant_normalized VARCHAR(255),

    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),

    currency CHAR(3) DEFAULT 'INR',

    transaction_date DATE NOT NULL,

    category VARCHAR(100),

    transaction_type VARCHAR(20)
        CHECK (transaction_type IN ('debit', 'credit')),

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE subscriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    merchant_name VARCHAR(255) NOT NULL,

    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),

    currency CHAR(3) DEFAULT 'INR',

    billing_cycle VARCHAR(20),

    next_billing_date DATE,

    detection_confidence NUMERIC(5,2)
        CHECK (detection_confidence BETWEEN 0 AND 100),

    status VARCHAR(20) DEFAULT 'detected',

    review_status VARCHAR(20) DEFAULT 'pending',

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
