PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS classes (
    class_id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_name TEXT NOT NULL,
    programme TEXT NOT NULL,
    academic_year TEXT NOT NULL DEFAULT '',
    section TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (class_name, section, academic_year)
);

CREATE TABLE IF NOT EXISTS students (
    student_id INTEGER PRIMARY KEY AUTOINCREMENT,
    registration_number TEXT NOT NULL UNIQUE,
    student_name TEXT NOT NULL,
    programme TEXT NOT NULL DEFAULT '',
    class_id INTEGER REFERENCES classes(class_id) ON DELETE RESTRICT,
    email TEXT DEFAULT '',
    photo_directory TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS student_photos (
    photo_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    photo_path TEXT NOT NULL,
    validation_status TEXT NOT NULL DEFAULT 'valid',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (student_id, photo_path)
);

CREATE TABLE IF NOT EXISTS subjects (
    subject_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_code TEXT NOT NULL,
    course_name TEXT NOT NULL,
    class_id INTEGER NOT NULL REFERENCES classes(class_id) ON DELETE RESTRICT,
    faculty_name TEXT DEFAULT '',
    slot TEXT DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (course_code, class_id)
);

CREATE TABLE IF NOT EXISTS subject_enrollments (
    enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
    enrolled_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    is_active INTEGER NOT NULL DEFAULT 1,
    UNIQUE (student_id, subject_id)
);

CREATE TABLE IF NOT EXISTS attendance_sessions (
    session_id TEXT PRIMARY KEY,
    subject_id INTEGER REFERENCES subjects(subject_id) ON DELETE RESTRICT,
    class_id INTEGER REFERENCES classes(class_id) ON DELETE RESTRICT,
    session_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    deadline TEXT NOT NULL,
    end_time TEXT DEFAULT '',
    duration_seconds INTEGER NOT NULL,
    session_status TEXT NOT NULL CHECK (
        session_status IN ('Active', 'Completed', 'Stopped', 'Interrupted', 'Finalized', 'Legacy')
    ),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS session_roster (
    session_id TEXT NOT NULL REFERENCES attendance_sessions(session_id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(student_id) ON DELETE RESTRICT,
    registration_number_snapshot TEXT NOT NULL,
    student_name_snapshot TEXT NOT NULL,
    PRIMARY KEY (session_id, student_id)
);

CREATE TABLE IF NOT EXISTS attendance_records (
    attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES attendance_sessions(session_id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(student_id) ON DELETE RESTRICT,
    punch_time TEXT NOT NULL,
    attendance_status TEXT NOT NULL DEFAULT 'Present',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (session_id, student_id)
);

CREATE TABLE IF NOT EXISTS import_history (
    import_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,
    source_identifier TEXT NOT NULL UNIQUE,
    records_imported INTEGER NOT NULL DEFAULT 0,
    imported_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
