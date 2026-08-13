-- Enable UUID generation
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Investigators (users)
CREATE TABLE IF NOT EXISTS investigators (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(255),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Cases
CREATE TABLE IF NOT EXISTS cases (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_number VARCHAR(100) UNIQUE NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    status VARCHAR(50) DEFAULT 'open',
    investigator_id UUID REFERENCES investigators(id),
    suspect_name VARCHAR(255),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Evidence files
CREATE TABLE IF NOT EXISTS evidence_files (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    original_filename VARCHAR(500) NOT NULL,
    file_type VARCHAR(50) NOT NULL,
    minio_path VARCHAR(500) NOT NULL,
    sha256_hash VARCHAR(64) NOT NULL,
    file_size_bytes BIGINT,
    ingested_at TIMESTAMP DEFAULT NOW()
);

-- Video frames
CREATE TABLE IF NOT EXISTS frames (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    evidence_file_id UUID REFERENCES evidence_files(id) ON DELETE CASCADE,
    frame_number INTEGER NOT NULL,
    timestamp_ms BIGINT NOT NULL,
    minio_path VARCHAR(500) NOT NULL,
    qdrant_vector_id VARCHAR(100)
);

-- Audio transcripts
CREATE TABLE IF NOT EXISTS transcripts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    evidence_file_id UUID REFERENCES evidence_files(id) ON DELETE CASCADE,
    full_text TEXT,
    language VARCHAR(20),
    created_at TIMESTAMP DEFAULT NOW()
);

-- Transcript segments
CREATE TABLE IF NOT EXISTS transcript_segments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    transcript_id UUID REFERENCES transcripts(id) ON DELETE CASCADE,
    start_ms BIGINT NOT NULL,
    end_ms BIGINT NOT NULL,
    speaker_label VARCHAR(50),
    text TEXT NOT NULL,
    qdrant_vector_id VARCHAR(100)
);

-- Agent results
CREATE TABLE IF NOT EXISTS agent_results (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    agent_name VARCHAR(100) NOT NULL,
    query TEXT NOT NULL,
    result JSONB,
    confidence FLOAT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Audit log (append only - never update or delete)
CREATE TABLE IF NOT EXISTS audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    investigator_id UUID REFERENCES investigators(id),
    case_id UUID,
    action VARCHAR(255) NOT NULL,
    details JSONB,
    ip_address VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);

-- Seed a default investigator (password: admin123)
INSERT INTO investigators (username, email, hashed_password, full_name)
VALUES (
    'admin',
    'admin@idf.local',
    '$2b$12$VzDQcmvXMZkCVg7dHDeJ4OR0IBN593/BCnciNOC8VKR73MKtohgpG',
    'IDF Administrator'
) ON CONFLICT DO NOTHING;
-- Add processing status to evidence files
ALTER TABLE evidence_files 
ADD COLUMN IF NOT EXISTS processing_status VARCHAR(50) DEFAULT 'pending';

ALTER TABLE evidence_files
ADD COLUMN IF NOT EXISTS extracted_text TEXT;

ALTER TABLE evidence_files
ADD COLUMN IF NOT EXISTS evidence_role VARCHAR(20) DEFAULT 'auto';

-- Query log for TTA
CREATE TABLE IF NOT EXISTS query_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    investigator_id UUID REFERENCES investigators(id),
    raw_query TEXT NOT NULL,
    decomposed_tasks JSONB,
    status VARCHAR(50) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT NOW()
);