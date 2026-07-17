from app.models.database import students, grades, legacy_students, legacy_grades, legacy_Grades
from bson.objectid import ObjectId

class Student:
    @staticmethod
    def get_all(limit=100):
        primary = list(students.find().limit(limit))
        legacy = list(legacy_students.find().limit(limit))
        unique = {}
        for s in primary + legacy:
            key = s.get('STUDENT_NO') or s.get('student_number')
            if key and key not in unique:
                unique[key] = s
        return list(unique.values())[:limit]
    
    @staticmethod
    def get_by_id(student_id):
        student = students.find_one({"STUDENT_NO": student_id})
        if student:
            return student
        student = legacy_students.find_one({"STUDENT_NO": student_id})
        if student:
            return student
        student = students.find_one({"student_number": student_id})
        if student:
            return student
        student = legacy_students.find_one({"student_number": student_id})
        if student:
            return student
        if ObjectId.is_valid(student_id):
            oid = ObjectId(student_id)
            student = students.find_one({"_id": oid})
            if student:
                return student
            return legacy_students.find_one({"_id": oid})
        
        return None
    
    @staticmethod
    def search(query):
        primary = list(students.find({
            "$or": [
                {"STUDENT_NO": {"$regex": query, "$options": "i"}},
                {"LAST_NAME": {"$regex": query, "$options": "i"}},
                {"FIRST_NAME": {"$regex": query, "$options": "i"}},
                {"MID_NAME": {"$regex": query, "$options": "i"}}
            ]
        }))
        legacy = list(legacy_students.find({
            "$or": [
                {"STUDENT_NO": {"$regex": query, "$options": "i"}},
                {"LAST_NAME": {"$regex": query, "$options": "i"}},
                {"FIRST_NAME": {"$regex": query, "$options": "i"}},
                {"MID_NAME": {"$regex": query, "$options": "i"}}
            ]
        }))
        unique = {}
        for s in primary + legacy:
            key = s.get('STUDENT_NO') or s.get('student_number')
            if key and key not in unique:
                unique[key] = s
        return list(unique.values())
    
    @staticmethod
    def create(student_data):
        result = students.insert_one(student_data)
        return str(result.inserted_id)
    
    @staticmethod
    def update(student_id, student_data):
        if not ObjectId.is_valid(student_id):
            return False
        result = students.update_one(
            {"_id": ObjectId(student_id)},
            {"$set": student_data}
        )
        return result.modified_count > 0
    
    @staticmethod
    def delete(student_id):
        if not ObjectId.is_valid(student_id):
            return False
        result = students.delete_one({"_id": ObjectId(student_id)})
        return result.deleted_count > 0
    
    @staticmethod
    def get_grades(student_id):
        id_vals = [student_id]
        if ObjectId.is_valid(student_id):
            oid = ObjectId(student_id)
            id_vals.append(oid)
            id_vals.append(str(oid))
        fields = ['student_id','studentId','student_number','studentNumber','STUDENT_NO','STUDENT NO','STUD_NO','STUDENTNO','STUDNO','IDNO']
        or_list = []
        for f in fields:
            for v in id_vals:
                if v not in [None, '']:
                    or_list.append({f: v})
        query = {'$or': or_list} if or_list else {'student_number': student_id}
        raw = []
        raw += list(grades.find(query))
        raw += list(legacy_grades.find(query))
        raw += list(legacy_Grades.find(query))
        def _get_first(doc, keys):
            for k in keys:
                v = doc.get(k)
                if v not in [None, '']:
                    return v
            return ''
        def _upper_str(val):
            return str(val or '').strip().upper()
        def _parse_term(doc):
            raw_term = _get_first(doc, ['TERM', 'term', 'RAW_TERM', 'raw_term'])
            ay = ''
            sem_label = ''
            if raw_term and isinstance(raw_term, str):
                t = raw_term.strip().upper().replace(' ', '')
                m = __import__('re').match(r'^(1ST|2ND|FIRST|SECOND|SUM|SUMMER|MYR|MID|MIDYEAR)(\\d{4,8})$', t)
                if m:
                    years = m.group(2)
                    if len(years) >= 8:
                        ay = f"{years[:4]}-{years[-4:]}"
                    elif len(years) == 7:
                        start = years[:4]
                        try:
                            end = str(int(start) + 1)
                        except Exception:
                            end = ''
                        ay = f"{start}-{end}" if end else start
                    else:
                        ay = years
                    prefix = m.group(1)
                    if prefix in ('1ST', 'FIRST'):
                        sem_label = 'FIRST SEMESTER'
                    elif prefix in ('2ND', 'SECOND'):
                        sem_label = 'SECOND SEMESTER'
                    else:
                        sem_label = 'MIDYEAR'
            if not ay:
                ay = str(_get_first(doc, ['ACAD_YEAR', 'acad_year', 'AY', 'ay', 'YEAR', 'year']) or '').strip()
            if not sem_label:
                sem_label = _upper_str(_get_first(doc, ['SEMESTER', 'semester', 'sem']) or '')
            sem_short = ''
            if 'FIRST' in sem_label or '1ST' in sem_label:
                sem_short = '1'
            elif 'SECOND' in sem_label or '2ND' in sem_label:
                sem_short = '2'
            elif 'MID' in sem_label or 'MYR' in sem_label or 'SUM' in sem_label:
                sem_short = 'M'
            return f"{sem_short}/{ay}" if sem_short and ay else ''
        normalized = []
        for g in raw:
            normalized.append({
                'course_code': _upper_str(_get_first(g, ['course_code','COURSE','course','code','C_NO'])),
                'course_title': str(_get_first(g, ['course_title','C_DESCRIPT','TITLE','title']) or ''),
                'units': _get_first(g, ['UNITS','units','CREDITS','credits']),
                'grade': _get_first(g, ['FINAL_GRD','final_grd','grade','GRADE']),
                'term': _parse_term(g)
            })
        return [x for x in normalized if x.get('course_code')]
