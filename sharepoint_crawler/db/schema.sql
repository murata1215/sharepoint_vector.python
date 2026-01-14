-- SharePoint Document Management Schema
-- For pgvector-enabled PostgreSQL

-- Enable pgvector extension (requires superuser)
-- Run as superuser: CREATE EXTENSION IF NOT EXISTS vector;
-- If pgvector is not available, embedding column will be added later
DO $$
BEGIN
    CREATE EXTENSION IF NOT EXISTS vector;
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'pgvector extension not available. Embedding column will be TEXT instead.';
END $$;

-- =============================================================================
-- Table: sp_sites (Site Management)
-- =============================================================================
CREATE TABLE IF NOT EXISTS sp_sites (
    id SERIAL PRIMARY KEY,
    site_url VARCHAR(500) NOT NULL UNIQUE,
    site_name VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE sp_sites IS 'SharePoint site management';
COMMENT ON COLUMN sp_sites.site_url IS 'SharePoint site URL';
COMMENT ON COLUMN sp_sites.site_name IS 'Site display name';

-- =============================================================================
-- Table: sp_libraries (Library Management)
-- =============================================================================
CREATE TABLE IF NOT EXISTS sp_libraries (
    id SERIAL PRIMARY KEY,
    site_id INTEGER REFERENCES sp_sites(id) ON DELETE CASCADE,
    library_id UUID NOT NULL,
    library_name VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(site_id, library_id)
);

COMMENT ON TABLE sp_libraries IS 'SharePoint document library management';
COMMENT ON COLUMN sp_libraries.library_id IS 'SharePoint library GUID';
COMMENT ON COLUMN sp_libraries.library_name IS 'Library display name';

-- =============================================================================
-- Table: sp_documents (Document Entity)
-- =============================================================================
CREATE TABLE IF NOT EXISTS sp_documents (
    id SERIAL PRIMARY KEY,
    library_id INTEGER REFERENCES sp_libraries(id) ON DELETE CASCADE,

    -- SharePoint identifiers
    sp_id INTEGER NOT NULL,
    unique_id UUID NOT NULL UNIQUE,
    guid UUID,

    -- File information
    file_name VARCHAR(500) NOT NULL,
    file_path VARCHAR(1000) NOT NULL,
    folder_path VARCHAR(1000),
    file_type VARCHAR(50),
    file_size BIGINT,
    is_folder BOOLEAN DEFAULT FALSE,

    -- Datetime information
    sp_created TIMESTAMP,
    sp_modified TIMESTAMP,

    -- Author/Editor information
    author_id INTEGER,
    author_name VARCHAR(255),
    author_email VARCHAR(255),
    editor_id INTEGER,
    editor_name VARCHAR(255),
    editor_email VARCHAR(255),

    -- Content information
    content_type_id VARCHAR(255),
    content_type VARCHAR(100),
    title VARCHAR(500),
    version_string VARCHAR(20),

    -- Vector-related fields
    vector_status VARCHAR(20) DEFAULT 'pending',
    vector_updated_at TIMESTAMP,
    -- embedding column: will be added as vector(1536) if pgvector is available
    -- For now, using BYTEA to store serialized vector data
    embedding BYTEA,

    -- Update detection
    content_hash VARCHAR(64),
    needs_reindex BOOLEAN DEFAULT TRUE,

    -- Metadata
    extracted_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(library_id, unique_id)
);

COMMENT ON TABLE sp_documents IS 'SharePoint document metadata and vectors';
COMMENT ON COLUMN sp_documents.vector_status IS 'Vector status: pending, processing, completed, error';
COMMENT ON COLUMN sp_documents.embedding IS 'Document embedding vector (OpenAI ada-002: 1536 dimensions)';
COMMENT ON COLUMN sp_documents.needs_reindex IS 'Flag for re-indexing requirement';

-- Indexes for sp_documents
CREATE INDEX IF NOT EXISTS idx_sp_documents_library ON sp_documents(library_id);
CREATE INDEX IF NOT EXISTS idx_sp_documents_unique_id ON sp_documents(unique_id);
CREATE INDEX IF NOT EXISTS idx_sp_documents_vector_status ON sp_documents(vector_status);
CREATE INDEX IF NOT EXISTS idx_sp_documents_needs_reindex ON sp_documents(needs_reindex);
CREATE INDEX IF NOT EXISTS idx_sp_documents_file_path ON sp_documents(file_path);
CREATE INDEX IF NOT EXISTS idx_sp_documents_sp_modified ON sp_documents(sp_modified);
CREATE INDEX IF NOT EXISTS idx_sp_documents_is_folder ON sp_documents(is_folder);

-- =============================================================================
-- Table: sp_crawl_logs (Crawl History)
-- =============================================================================
CREATE TABLE IF NOT EXISTS sp_crawl_logs (
    id SERIAL PRIMARY KEY,
    library_id INTEGER REFERENCES sp_libraries(id) ON DELETE CASCADE,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    total_items INTEGER DEFAULT 0,
    new_items INTEGER DEFAULT 0,
    updated_items INTEGER DEFAULT 0,
    unchanged_items INTEGER DEFAULT 0,
    deleted_items INTEGER DEFAULT 0,
    status VARCHAR(20) DEFAULT 'running',
    error_message TEXT,
    json_file_path VARCHAR(500)
);

COMMENT ON TABLE sp_crawl_logs IS 'Crawl execution history';
COMMENT ON COLUMN sp_crawl_logs.status IS 'Crawl status: running, completed, error';

-- =============================================================================
-- Function: Update timestamp trigger
-- =============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply trigger to tables
DROP TRIGGER IF EXISTS update_sp_sites_updated_at ON sp_sites;
CREATE TRIGGER update_sp_sites_updated_at
    BEFORE UPDATE ON sp_sites
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_sp_libraries_updated_at ON sp_libraries;
CREATE TRIGGER update_sp_libraries_updated_at
    BEFORE UPDATE ON sp_libraries
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_sp_documents_updated_at ON sp_documents;
CREATE TRIGGER update_sp_documents_updated_at
    BEFORE UPDATE ON sp_documents
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
