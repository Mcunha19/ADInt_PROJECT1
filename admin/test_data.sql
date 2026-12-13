-- Development seed data for the Admin Service.
-- Assumes the Admin Service has created its tables and user 3 is test_student.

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
