ENDPOINT_POLICIES = [
    # Admin Service
    {
        "path": "/admin",
        "methods": {"GET"},
        "roles": {"administrator", "superuser"},
        "label": "Admin home",
        "button": True,
    },
    {
        "path": "/admin/listExams",
        "methods": {"GET"},
        "roles": {"administrator", "superuser"},
        "label": "List exams",
        "button": True,
    },
    {
        "path": "/admin/addExam",
        "methods": {"GET", "POST"},
        "roles": {"administrator", "superuser"},
        "label": "Add exam",
        "button": True,
    },
    {
        "path": "/admin/listEnrolledStudents",
        "methods": {"GET"},
        "roles": {"administrator", "invigilator", "superuser"},
        "label": "List enrolled students",
        "button": True,
    },
    {
        "path": "/admin/addBulkEnrolledStudents",
        "methods": {"GET", "POST"},
        "roles": {"administrator", "superuser"},
        "label": "Import enrolled students",
        "button": True,
    },
    {
        "path": "/admin/orderPrintingSheets",
        "methods": {"GET", "POST"},
        "roles": {"administrator", "superuser"},
        "label": "Order printing sheets",
        "button": True,
    },

    # User Service web pages
    {
        "path": "/user",
        "methods": {"GET"},
        "roles": {"superuser"},
        "label": "User service home",
        "button": True,
    },
    {
        "path": "/user/listUsers",
        "methods": {"GET"},
        "roles": {"superuser"},
        "label": "List users",
        "button": True,
    },
    {
        "path": "/user/addUser",
        "methods": {"GET", "POST"},
        "roles": {"superuser"},
        "label": "Add user",
        "button": True,
    },
    {
        "path": "/user/addBulkUsers",
        "methods": {"GET", "POST"},
        "roles": {"superuser"},
        "label": "Import users",
        "button": True,
    },

    # User Service APIs are called internally and are not exposed through the proxy.
    {
        "path": "/user/api/authenticate/local",
        "methods": {"POST"},
        "roles": set(),
        "button": False,
    },
    {
        "path": "/user/api/authenticate/oauth/<string:issuer>",
        "methods": {"POST"},
        "roles": set(),
        "button": False,
    },
    {
        "path": "/user/api/users/<int:user_id>",
        "methods": {"GET"},
        "roles": set(),
        "button": False,
    },

    # Printing Service
    {
        "path": "/printing",
        "methods": {"GET"},
        "roles": {"administrator", "superuser"},
        "label": "Generated sheets",
        "button": True,
    },
    {
        "path": "/printing/RPC",
        "methods": {"POST"},
        "roles": set(),
        "button": False,
    },

    # Correction Service
    {
        "path": "/correction",
        "methods": {"GET"},
        "roles": {"administrator", "professor"},
        "label": "Correction dashboard",
        "button": True,
    },
    {
        "path": "/correction/assignProfessor",
        "methods": {"GET"},
        "roles": {"administrator"},
        "label": "Assign professors",
        "button": True,
    },
    {
        "path": "/correction/assignProfessor",
        "methods": {"POST"},
        "roles": {"administrator"},
        "label": "Assign professors",
        "button": False,
    },
    {
        "path": "/correction/upload",
        "methods": {"GET"},
        "roles": {"administrator"},
        "label": "Upload exam scans",
        "button": True,
    },
    {
        "path": "/correction/upload",
        "methods": {"POST"},
        "roles": {"administrator"},
        "label": "Upload exam scans",
        "button": False,
    },
    {
        "path": "/correction/assigned",
        "methods": {"GET"},
        "roles": {"administrator", "professor"},
        "label": "Questions to correct",
        "button": True,
    },
    {
        "path": "/correction/questions/<int:correction_id>",
        "methods": {"GET", "POST"},
        "roles": {"administrator", "professor"},
        "button": False,
    },
    {
        "path": "/correction/questions/<int:correction_id>/page",
        "methods": {"GET"},
        "roles": {"administrator", "professor"},
        "button": False,
    },
    {
        "path": "/correction/corrected",
        "methods": {"GET"},
        "roles": {"administrator", "professor"},
        "label": "Corrected questions",
        "button": True,
    },
    {
        "path": "/correction/scans",
        "methods": {"GET"},
        "roles": {"administrator"},
        "label": "Exam scans",
        "button": True,
    },
    {
        "path": "/correction/pdfs/<int:pdf_id>/original",
        "methods": {"GET"},
        "roles": {"administrator"},
        "button": False,
    },

    # Exam Presence Service
    {
        "path": "/examPresence",
        "methods": {"GET"},
        "roles": {"invigilator"},
        "label": "Register exam presence",
        "button": True,
    },
    {
        "path": "/examPresence/registerAttendance",
        "methods": {"POST"},
        "roles": {"invigilator"},
        "label": "Register exam presence",
        "button": False,
    },
]
