from pymongo import ASCENDING

# MongoDB JSON schema validators for collections

def students_validator():
    return {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "student_number",
                "last_name",
                "first_name",
                "program",
                "year_level"
            ],
            "properties": {
                "student_number": {"bsonType": "string", "description": "Required"},
                "last_name": {"bsonType": "string", "description": "Required"},
                "first_name": {"bsonType": "string", "description": "Required"},
                "middle_name": {"bsonType": ["string", "null"], "description": "Optional"},
                "program": {"bsonType": "string", "description": "Required"},
                # Allow year_level as int or string to support legacy data
                "year_level": {"bsonType": ["int", "string"], "description": "Required"},
                "contact_number": {"bsonType": ["string", "null"]},
                "email": {
                    "bsonType": ["string", "null"],
                    "description": "Optional",
                    "pattern": "^([a-zA-Z0-9_.\-+]+)@([a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}$"
                }
            }
        }
    }


def grades_validator():
    return {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["student_id", "course_code", "term", "year", "grade"],
            "properties": {
                # Accept ObjectId or legacy string id
                "student_id": {
                    "bsonType": ["objectId", "string"],
                    "description": "Reference to students"
                },
                # Accept ObjectId or legacy string id
                "course_id": {"bsonType": ["objectId", "string"]},
                "course_code": {"bsonType": "string"},
                "term": {"bsonType": "string"},
                "year": {"bsonType": "int"},
                # Allow numeric grade or status string
                "grade": {"bsonType": ["double", "int", "string"]},
                "remarks": {"bsonType": ["string", "null"]}
            }
        }
    }


def courses_validator():
    return {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["course_code", "title", "units"],
            "properties": {
                "course_code": {"bsonType": "string", "description": "Required"},
                "title": {"bsonType": "string", "description": "Required"},
                "units": {"bsonType": ["int", "double"], "description": "Required"},
                "department": {"bsonType": ["string", "null"]}
            }
        }
    }


def tcg_validator():
    return {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["key", "grad_term"],
            "properties": {
                "key": {"bsonType": "string"},
                "grad_term": {"bsonType": "string"},
                "GWA": {"bsonType": ["double", "null"]},
                "computed_at": {"bsonType": ["date", "string", "null"]},
                "student_id": {"bsonType": ["objectId", "string"]},
                "student_number": {"bsonType": ["string", "null"]},
                "STUDENT_NO": {"bsonType": ["string", "null"]}
            }
        }
    }

def _ensure_collection(db, name, validator, indexes=None, validation_level="moderate", validation_action="warn"):
    """Create collection with validator if missing; otherwise apply collMod. Then ensure indexes."""
    indexes = indexes or []
    try:
        db.create_collection(
            name,
            validator=validator,
            validationLevel=validation_level,
            validationAction=validation_action,
        )
    except Exception:
        try:
            # Apply validator to existing collection
            db.command({
                "collMod": name,
                "validator": validator,
                "validationLevel": validation_level,
                "validationAction": validation_action,
            })
        except Exception:
            # If collMod fails, continue without crashing
            pass

    coll = db[name]
    for idx in indexes:
        coll.create_index(idx.get("keys", []), unique=idx.get("unique", False), name=idx.get("name"))


def init_db(db):
    """Initialize MongoDB collections with validators and indexes."""
    _ensure_collection(
        db,
        "students",
        students_validator(),
        indexes=[
            {"keys": [("student_number", ASCENDING)], "unique": True, "name": "uniq_student_number"},
            {"keys": [("program", ASCENDING)], "name": "idx_program"},
            {"keys": [("year_level", ASCENDING)], "name": "idx_year_level"},
        ],
    )

    _ensure_collection(
        db,
        "grades",
        grades_validator(),
        indexes=[
            {"keys": [("student_id", ASCENDING)], "name": "idx_student_id"},
            {"keys": [("course_code", ASCENDING)], "name": "idx_course_code"},
            {"keys": [("term", ASCENDING), ("year", ASCENDING)], "name": "idx_term_year"},
        ],
    )

    _ensure_collection(
        db,
        "courses",
        courses_validator(),
        indexes=[
            {"keys": [("course_code", ASCENDING)], "unique": True, "name": "uniq_course_code"},
            {"keys": [("department", ASCENDING)], "name": "idx_department"},
        ],
    )

    _ensure_collection(
        db,
        "tcg",
        tcg_validator(),
        indexes=[
            {"keys": [("key", ASCENDING), ("grad_term", ASCENDING)], "unique": True, "name": "uniq_tcg_key_term"},
            {"keys": [("grad_term", ASCENDING)], "name": "idx_tcg_grad_term"},
        ],
    )
