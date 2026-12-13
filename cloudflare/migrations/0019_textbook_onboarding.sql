CREATE TABLE textbook_book (
    id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, subject_id INTEGER NOT NULL REFERENCES subject(id),
    grade INTEGER NOT NULL, semester INTEGER NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
    metadata TEXT NOT NULL, status TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE textbook_unit (
    id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL REFERENCES textbook_book(id), code TEXT NOT NULL,
    title TEXT NOT NULL, position INTEGER NOT NULL, verified INTEGER NOT NULL DEFAULT 0,
    deleted INTEGER NOT NULL DEFAULT 0, UNIQUE(book_id,code)
);
CREATE TABLE textbook_entry (
    id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL REFERENCES textbook_book(id),
    unit_id INTEGER NOT NULL REFERENCES textbook_unit(id), code TEXT NOT NULL,
    position INTEGER NOT NULL, content TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0, UNIQUE(book_id,code)
);
CREATE INDEX textbook_entry_unit ON textbook_entry(unit_id,deleted,position);
CREATE TABLE student_book (
    id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES student(id), subject_id INTEGER NOT NULL REFERENCES subject(id),
    book_id INTEGER NOT NULL REFERENCES textbook_book(id), unit_id INTEGER REFERENCES textbook_unit(id),
    revision INTEGER NOT NULL, deleted INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX student_current_book ON student_book(student_id,subject_id) WHERE deleted=0;
CREATE TABLE student_word_source (
    id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES student(id), word_id INTEGER NOT NULL REFERENCES word(id),
    entry_id INTEGER NOT NULL REFERENCES textbook_entry(id), revision INTEGER NOT NULL, deleted INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX student_active_word_source ON student_word_source(student_id,entry_id) WHERE deleted=0;
CREATE TABLE textbook_import (
    student_id INTEGER NOT NULL REFERENCES student(id), request_key TEXT NOT NULL,
    digest TEXT NOT NULL, result TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(student_id,request_key)
);
CREATE TABLE student_onboarding (
    student_id INTEGER PRIMARY KEY REFERENCES student(id), state TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0
);
INSERT INTO student_onboarding(student_id,state)
SELECT s.id,'existing' FROM student s WHERE s.deleted=0 AND (
    EXISTS(SELECT 1 FROM word w WHERE w.student_id=s.id AND w.deleted=0)
    OR EXISTS(SELECT 1 FROM question q WHERE q.student_id=s.id AND q.deleted=0)
    OR EXISTS(SELECT 1 FROM practice_set p WHERE p.student_id=s.id AND p.deleted=0)
    OR EXISTS(SELECT 1 FROM word_review r WHERE r.student_id=s.id AND r.deleted=0 AND r.correct_count+r.error_count>0)
);
CREATE TABLE word_scan (
    id TEXT PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES student(id), status TEXT NOT NULL,
    image_digest TEXT NOT NULL, rows TEXT, attempts INTEGER NOT NULL DEFAULT 0, started_at INTEGER NOT NULL DEFAULT 0,
    expires_at INTEGER NOT NULL, deleted INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX word_scan_active_image ON word_scan(student_id,image_digest) WHERE deleted=0;
CREATE TABLE word_library_revision (
    student_id INTEGER PRIMARY KEY REFERENCES student(id), revision INTEGER NOT NULL, deleted INTEGER NOT NULL DEFAULT 0
);
CREATE TRIGGER word_library_insert AFTER INSERT ON word BEGIN
    INSERT INTO word_library_revision(student_id,revision) VALUES(NEW.student_id,1)
    ON CONFLICT(student_id) DO UPDATE SET revision=revision+1;
END;
CREATE TRIGGER word_library_update AFTER UPDATE OF english,chinese,entry_type,deleted ON word
WHEN NEW.english IS NOT OLD.english OR NEW.chinese IS NOT OLD.chinese
     OR NEW.entry_type IS NOT OLD.entry_type OR NEW.deleted IS NOT OLD.deleted BEGIN
    INSERT INTO word_library_revision(student_id,revision) VALUES(NEW.student_id,1)
    ON CONFLICT(student_id) DO UPDATE SET revision=revision+1;
END;
CREATE TRIGGER word_source_insert AFTER INSERT ON student_word_source BEGIN
    INSERT INTO word_library_revision(student_id,revision) VALUES(NEW.student_id,1)
    ON CONFLICT(student_id) DO UPDATE SET revision=revision+1;
END;
