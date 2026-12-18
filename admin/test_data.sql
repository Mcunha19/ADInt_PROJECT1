-- Development seed data for the Admin Service.
-- Run user/test_data.sql first in a fresh development database:
-- test_student is user 3 and the additional test students are users 6-15.

INSERT OR IGNORE INTO course (name) VALUES
    ('Mathematics'),
    ('Physics');

INSERT OR IGNORE INTO exam (id, course_name, date) VALUES
    (1, 'Mathematics', '2026-12-14 09:00:00'),
    (2, 'Physics', '2026-12-15 13:30:00');

INSERT INTO enrolled_student (user_id, exam_id)
SELECT 3, 1
WHERE EXISTS (SELECT 1 FROM exam WHERE id = 1)
  AND NOT EXISTS (
      SELECT 1 FROM enrolled_student WHERE user_id = 3 AND exam_id = 1
  );

INSERT INTO enrolled_student (user_id, exam_id)
SELECT 3, 2
WHERE EXISTS (SELECT 1 FROM exam WHERE id = 2)
  AND NOT EXISTS (
      SELECT 1 FROM enrolled_student WHERE user_id = 3 AND exam_id = 2
  );

WITH test_students(user_id) AS (
    VALUES (6), (7), (8), (9), (10), (11), (12), (13), (14), (15)
),
test_exams(exam_id) AS (
    VALUES (1), (2)
)
INSERT INTO enrolled_student (user_id, exam_id)
SELECT test_students.user_id, test_exams.exam_id
FROM test_students
CROSS JOIN test_exams
WHERE EXISTS (
    SELECT 1 FROM exam WHERE id = test_exams.exam_id
)
AND NOT EXISTS (
    SELECT 1
    FROM enrolled_student
    WHERE user_id = test_students.user_id
      AND exam_id = test_exams.exam_id
);
