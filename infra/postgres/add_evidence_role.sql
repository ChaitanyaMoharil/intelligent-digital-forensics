ALTER TABLE evidence_files
ADD COLUMN IF NOT EXISTS evidence_role VARCHAR(20) DEFAULT 'auto';

UPDATE evidence_files
SET evidence_role = 'suspect'
WHERE file_type = 'image'
  AND (evidence_role IS NULL OR evidence_role = 'auto')
  AND (
    original_filename ILIKE '%suspect%'
    OR original_filename ILIKE '%mugshot%'
    OR original_filename ILIKE '%probe%'
    OR original_filename ILIKE '%reference%'
    OR original_filename ILIKE '%id_photo%'
  );

UPDATE evidence_files
SET evidence_role = 'scene'
WHERE file_type = 'image'
  AND (evidence_role IS NULL OR evidence_role = 'auto');

SELECT original_filename, file_type, evidence_role
FROM evidence_files
WHERE file_type = 'image';
