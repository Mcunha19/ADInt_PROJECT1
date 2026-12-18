-- Test data for the proxy database. Run after creating the tables.
-- All local test accounts use the password: ProxyTest!2026
-- Do not use these accounts outside a development database.

INSERT OR IGNORE INTO role (name) VALUES
    ('administrator'),
    ('professor'),
    ('student'),
    ('invigilator'),
    ('superuser');

INSERT OR IGNORE INTO user (username, name) VALUES
    ('test_administrator', 'Test Administrator'),
    ('test_professor', 'Test Professor'),
    ('test_student', 'Test Student'),
    ('test_invigilator', 'Test Invigilator'),
    ('test_superuser', 'Test Superuser');

INSERT OR IGNORE INTO user (id, username, name) VALUES
    (6, 'test_student_01', 'Test Student 01'),
    (7, 'test_student_02', 'Test Student 02'),
    (8, 'test_student_03', 'Test Student 03'),
    (9, 'test_student_04', 'Test Student 04'),
    (10, 'test_student_05', 'Test Student 05'),
    (11, 'test_student_06', 'Test Student 06'),
    (12, 'test_student_07', 'Test Student 07'),
    (13, 'test_student_08', 'Test Student 08'),
    (14, 'test_student_09', 'Test Student 09'),
    (15, 'test_student_10', 'Test Student 10');

INSERT OR IGNORE INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM user AS u, role AS r
WHERE u.username = 'test_administrator'
  AND r.name = 'administrator';

INSERT OR IGNORE INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM user AS u, role AS r
WHERE u.username = 'test_professor'
  AND r.name = 'professor';

INSERT OR IGNORE INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM user AS u, role AS r
WHERE u.username = 'test_student'
  AND r.name = 'student';

INSERT OR IGNORE INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM user AS u, role AS r
WHERE u.username GLOB 'test_student_[0-9][0-9]'
  AND r.name = 'student';

INSERT OR IGNORE INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM user AS u, role AS r
WHERE u.username = 'test_invigilator'
  AND r.name = 'invigilator';

INSERT OR IGNORE INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM user AS u, role AS r
WHERE u.username = 'test_superuser'
  AND r.name = 'superuser';

INSERT OR IGNORE INTO local_credential (user_id, password_hash)
SELECT id, 'pbkdf2:sha256:600000$5ad1cbf5136d3715$49f2b7f9f17a536f62d6f061305d3f72c467b7a7f3b69a8a5a4d96bcbc98b358'
FROM user
WHERE username = 'test_administrator';

INSERT OR IGNORE INTO local_credential (user_id, password_hash)
SELECT id, 'pbkdf2:sha256:600000$7f42cf6b51d268d8$0154de01f84dd15c51c6ab86522c6ed4b1da950a1fa2d96e3ed8fccc1b5daa08'
FROM user
WHERE username = 'test_professor';

INSERT OR IGNORE INTO local_credential (user_id, password_hash)
SELECT id, 'pbkdf2:sha256:600000$3018522db3fd01b0$a1a573f82885f9ab51e7dc476a2fccebcf5462086fe7e8466e17381c34b927d0'
FROM user
WHERE username = 'test_student';

INSERT OR IGNORE INTO local_credential (user_id, password_hash)
SELECT student.id, test_student_credential.password_hash
FROM user AS student
CROSS JOIN user AS test_student
JOIN local_credential AS test_student_credential
  ON test_student_credential.user_id = test_student.id
WHERE student.username GLOB 'test_student_[0-9][0-9]'
  AND test_student.username = 'test_student';

INSERT OR IGNORE INTO local_credential (user_id, password_hash)
SELECT id, 'pbkdf2:sha256:600000$8b0a30dd347466b5$2c59e7d22fecd4ecb1de22e35a3e67a8da35632a37cd35615672938ad255a016'
FROM user
WHERE username = 'test_invigilator';

INSERT OR IGNORE INTO local_credential (user_id, password_hash)
SELECT id, 'pbkdf2:sha256:600000$8b0a30dd347466b5$2c59e7d22fecd4ecb1de22e35a3e67a8da35632a37cd35615672938ad255a016'
FROM user
WHERE username = 'test_superuser';

INSERT OR IGNORE INTO oauth_identity (user_id, issuer, subject)
SELECT id, 'https://example.test', 'test-admin-subject'
FROM user
WHERE username = 'test_administrator';

