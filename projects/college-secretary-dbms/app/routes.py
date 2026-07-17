from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from app.models.student import Student
from bson.objectid import ObjectId

main_bp = Blueprint('main', __name__)
students_bp = Blueprint('students', __name__, url_prefix='/students')
advisers_bp = Blueprint('advisers', __name__, url_prefix='/advisers')

def _get_first(doc, keys):
    for k in keys:
        v = doc.get(k)
        if v not in [None, '']:
            return v
    return ''

def _upper_str(val):
    return str(val or '').strip().upper()

def _get_degree_display(student_doc):
    code = _upper_str(_get_first(student_doc or {}, ['DEGREEE','DEGREE','program','degree','course']))
    m = {'ABT': 'BS Agricultural Biotechnology', 'A': 'BS Agriculture', 'F': 'BS Food Technology/BS Food Science and Technology'}
    base = _get_first(student_doc or {}, ['DEGREEE','DEGREE','program','degree','course'])
    return m.get(code, base)

def _get_major_desc(student_doc):
    return _get_first(student_doc or {}, ['MAJOR_DESC','major_desc','MAJOR DESCRIPTION','Major Description']) or _get_first(student_doc or {}, ['MAJOR','Major','major'])

def _find_major_description(d, major_code):
    code = _upper_str(major_code)
    try:
        names = d.list_collection_names()
    except Exception:
        return ''
    candidates = []
    for nm in names:
        low = nm.lower()
        if ('major' in low) or ('specializ' in low) or ('program' in low and ('major' in low or 'spec' in low)):
            candidates.append(nm)
    if not candidates:
        candidates = names
    fields_code = ['MAJOR','major','CODE','code','ABBREV','abbrev']
    fields_desc = ['MAJOR_DESC','major_desc','MAJOR DESCRIPTION','Major Description','DESCRIPTION','description','DESCRIPT','C_DESCRIPT']
    for c in candidates:
        try:
            or_list = [{f: code} for f in fields_code]
            doc = d[c].find_one({'$or': or_list})
            if doc:
                desc = _get_first(doc, fields_desc)
                if desc:
                    return desc
        except Exception:
            continue
    return ''
def _parse_term_info(doc):
    raw_term = _get_first(doc, ['TERM', 'term', 'RAW_TERM', 'raw_term'])
    ay = ''
    sem_label = ''
    if raw_term and isinstance(raw_term, str):
        t = raw_term.strip().upper()
        import re
        
        # Improved regex to handle "FIRST SEMESTER 2024-2025", "2ND SEM 2023-2024", "MIDYEAR 2024" etc.
        # Look for a semester prefix
        sem_match = re.search(r'(1ST|2ND|FIRST|SECOND|SUM|SUMMER|MYR|MID|MIDYEAR)', t)
        if sem_match:
            prefix = sem_match.group(1)
            if prefix in ('1ST', 'FIRST'):
                sem_label = 'FIRST SEMESTER'
            elif prefix in ('2ND', 'SECOND'):
                sem_label = 'SECOND SEMESTER'
            else:
                sem_label = 'MIDYEAR'
        
        # Look for years (e.g., 2024-2025 or 2024)
        year_match = re.search(r'(\d{4})(-(\d{4}))?', t)
        if year_match:
            start_y = year_match.group(1)
            end_y = year_match.group(3)
            if end_y:
                ay = f"{start_y}-{end_y}"
            else:
                ay = start_y

    if not ay:
        ay = str(_get_first(doc, ['ACAD_YEAR', 'acad_year', 'academic_year', 'AY', 'ay', 'YEAR', 'year']) or '').strip()
    if not sem_label:
        sem_label = _upper_str(_get_first(doc, ['SEMESTER', 'semester', 'sem', 'Sem']) or '')
    
    # Final fallbacks for sem_label if still empty
    if not sem_label and raw_term and isinstance(raw_term, str):
        t2 = raw_term.strip().upper()
        if 'FIRST' in t2 or '1ST' in t2:
            sem_label = 'FIRST SEMESTER'
        elif 'SECOND' in t2 or '2ND' in t2:
            sem_label = 'SECOND SEMESTER'
        elif 'MYR' in t2 or 'MID' in t2 or 'SUM' in t2:
            sem_label = 'MIDYEAR'

    sem_short = ''
    sem_order = 0
    if 'FIRST' in sem_label or '1ST' in sem_label:
        sem_short = '1'
        sem_order = 1
    elif 'SECOND' in sem_label or '2ND' in sem_label:
        sem_short = '2'
        sem_order = 2
    elif 'MID' in sem_label or 'MYR' in sem_label or 'SUM' in sem_label:
        sem_short = 'M'
        sem_order = 3
    
    term_display = f"{sem_short}/{ay}" if sem_short and ay else (ay if ay else '')
    
    start_year = 0
    try:
        if ay and isinstance(ay, str):
            # Extract the first 4 digits as start year
            m = re.search(r'(\d{4})', ay)
            if m:
                start_year = int(m.group(1))
            # Adjustment for Midyear: if it's a single year (e.g., 2024 MIDYEAR), 
            # it belongs to the preceding academic year (2023-2024)
            if sem_order == 3 and '-' not in ay:
                start_year -= 1
    except Exception:
        start_year = 0
        
    return (term_display, start_year, sem_order)

def _normalize_grade_row(g):
    course_code = _upper_str(_get_first(g, ['course_code', 'COURSE', 'course', 'code', 'C_NO']))
    if not course_code:
        return None
    course_title = str(_get_first(g, ['course_title', 'C_DESCRIPT', 'C_Descript', 'TITLE', 'title', 'DESCRIPTIO']) or '')
    grade_val = _get_first(g, ['FINAL_GRD', 'final_grd', 'grade', 'mark', 'GRADE'])
    term_display, start_year, sem_order = _parse_term_info(g)
    units_val = _get_first(g, ['UNITS', 'units', 'UnitsEnrolled', 'UNITS_ENROLLED', 'units_enrolled', 'CREDIT', 'credits', 'CREDITS'])
    subj_type = _upper_str(_get_first(g, ['SUBJ_TYPE', 'subj_type', 'TYPE', 'type']))
    completion_removal = _get_first(g, ['completion_removal', 'completion_removal_grade', 'REMOVE_GRD', 'remove_grd', 'COMPLETION', 'completion'])
    section_val = _get_first(g, ['SECTION', 'section', 'CLASS_SECTION', 'ClassSection', 'Section'])
    return {
        'course_code': course_code,
        'course_title': course_title,
        'units': units_val,
        'grade': grade_val,
        'completion_removal': completion_removal,
        'term': term_display,
        'start_year': start_year,
        'sem_order': sem_order,
        'subj_type': subj_type,
        'section': section_val
    }

def _is_passed_grade(grade_val):
    raw = '' if grade_val is None else str(grade_val).strip()
    up = raw.upper()
    try:
        f = float(raw.replace(',', '.'))
        return f <= 3.0
    except Exception:
        return up in ['P', 'PASS', 'PASSED', 'S', 'SATISFACTORY']

def _fetch_signatories(d):
    try:
        names = d.list_collection_names()
    except Exception:
        return {}
    candidates = []
    for nm in names:
        low = nm.lower()
        if ('signatories' in low) or ('signature' in low) or ('settings' in low and 'sign' in low):
            candidates.append(nm)
    if not candidates:
        return {'chkname': 'KIT EMMANUEL B. PANISALES', 'chktitle': 'Student Records Evaluator II', 'collegesec': 'SHERRY B. MARASIGAN', 'sectitle': 'College Secretary'}
    for c in candidates:
        try:
            doc = d[c].find_one({}) or {}
            chk = _get_first(doc, ['CHKNAME','chkname','CHECKED_BY','checked_by','SR_EVALUATOR','checked_name'])
            sec = _get_first(doc, ['COLLEGESEC','collegesec','COLLEGE_SECRETARY','college_secretary','certified_name'])
            res = {}
            res['chkname'] = chk or 'KIT EMMANUEL B. PANISALES'
            res['collegesec'] = sec or 'SHERRY B. MARASIGAN'
            
            # Additional fields for titles
            res['chktitle'] = _get_first(doc, ['CHKTITLE','chktitle','CHECKED_TITLE','checked_title']) or 'Student Records Evaluator II'
            res['sectitle'] = _get_first(doc, ['SECTITLE','sectitle','CERTIFIED_TITLE','certified_title']) or 'College Secretary'
            
            return res
        except Exception:
            continue
    return {'chkname': 'KIT EMMANUEL B. PANISALES', 'chktitle': 'Student Records Evaluator II', 'collegesec': 'SHERRY B. MARASIGAN', 'sectitle': 'College Secretary'}

def _fetch_sap_signatories(d):
    try:
        names = d.list_collection_names()
    except Exception:
        return {'chkname': 'LEA D. LUNARIA', 'chktitle': 'Administrative Assistant II', 'collegesec': 'SHERRY B. MARASIGAN', 'sectitle': 'College Secretary'}
    
    coll_name = None
    for nm in names:
        if 'sap_signatories' in nm.lower():
            coll_name = nm
            break
            
    if not coll_name:
        return {'chkname': 'LEA D. LUNARIA', 'chktitle': 'Administrative Assistant II', 'collegesec': 'SHERRY B. MARASIGAN', 'sectitle': 'College Secretary'}
        
    try:
        doc = d[coll_name].find_one({}) or {}
        return {
            'chkname': _get_first(doc, ['checked_name', 'CHKNAME', 'chkname']) or 'LEA D. LUNARIA',
            'chktitle': _get_first(doc, ['checked_title', 'CHKTITLE', 'chktitle']) or 'Administrative Assistant II',
            'collegesec': _get_first(doc, ['certified_name', 'COLLEGESEC', 'collegesec']) or 'SHERRY B. MARASIGAN',
            'sectitle': _get_first(doc, ['certified_title', 'SECTITLE', 'sectitle']) or 'College Secretary'
        }
    except Exception:
        return {'chkname': 'LEA D. LUNARIA', 'chktitle': 'Administrative Assistant II', 'collegesec': 'SHERRY B. MARASIGAN', 'sectitle': 'College Secretary'}

@main_bp.route('/api/signatories', methods=['POST'])
def update_signatories_api():
    db = current_app.config['DB']
    data = request.json
    if not data:
        return {"success": False, "error": "No data provided"}, 400
    
    sig_type = data.get('type', 'tcg')
    
    # Try to find existing signatories collection or create one
    names = db.list_collection_names()
    
    if sig_type == 'sap':
        coll_name = 'sap_signatories'
        for nm in names:
            if 'sap_signatories' in nm.lower():
                coll_name = nm
                break
    else:
        coll_name = 'signatories'
        for nm in names:
            if 'signatories' in nm.lower() and 'sap' not in nm.lower():
                coll_name = nm
                break
            
    update_doc = {
        'checked_name': data.get('checked_name'),
        'checked_title': data.get('checked_title'),
        'certified_name': data.get('certified_name'),
        'certified_title': data.get('certified_title'),
        # Fallback fields for legacy compatibility
        'CHKNAME': data.get('checked_name'),
        'CHKTITLE': data.get('checked_title'),
        'COLLEGESEC': data.get('certified_name'),
        'SECTITLE': data.get('certified_title')
    }
    
    # Update or insert
    db[coll_name].update_one({}, {'$set': update_doc}, upsert=True)
    return {"success": True}

def collect_all_grades(db, legacy_db, student_id_or_no):
    id_vals = [student_id_or_no]
    if ObjectId.is_valid(student_id_or_no):
        oid = ObjectId(student_id_or_no)
        id_vals.extend([oid, str(oid)])
    fields = ['student_id','studentId','student_number','studentNumber','STUDENT_NO','STUDENT NO','STUD_NO','STUDENTNO','STUDNO','IDNO']
    or_list = []
    for f in fields:
        for v in id_vals:
            if v not in [None, '']:
                or_list.append({f: v})
    query = {'$or': or_list} if or_list else {'student_number': student_id_or_no}
    def _collect_from_db(d):
        cols = []
        names = d.list_collection_names()
        if 'grades' in names:
            cols.append('grades')
        if 'Grades' in names:
            cols.append('Grades')
        res = []
        for c in cols:
            res += list(d[c].find(query))
        return res
    rows = _collect_from_db(db)
    if legacy_db is not None:
        try:
            rows += _collect_from_db(legacy_db)
        except Exception:
            pass
    normalized = []
    for g in rows:
        n = _normalize_grade_row(g)
        if n:
            normalized.append(n)
    normalized.sort(key=lambda x: (int(x.get('start_year') or 0), int(x.get('sem_order') or 0), str(x.get('course_code') or '')))
    return normalized

@main_bp.route('/')
def index():
    return render_template('index.html')

@main_bp.route('/graduation-ranking')
def graduation_ranking():
    db = current_app.config['DB']
    legacy_db = current_app.config.get('LEGACY_DB')
    program_code = request.args.get('program_code', '').strip()
    semester = request.args.get('semester', '').strip()
    ay = request.args.get('ay', '').strip()
    page = int(request.args.get('page', 1) or 1)
    limit = 25
    prog_map = {'A': 'BS AGRICULTURE', 'B': 'BS AGRICULTURAL BIOTECHNOLOGY', 'F': 'BS FOOD SCIENCE AND TECHNOLOGY'}
    prog_filter = prog_map.get(program_code) if program_code else None
    def _students_source(d):
        return list(d['Students'].find({}, {"STUDENT_NO":1,"LAST_NAME":1,"FIRST_NAME":1,"MID_NAME":1,"DEGREEE":1,"PROGRAM":1}))
    students_rows = _students_source(db)
    if legacy_db is not None:
        try:
            students_rows += _students_source(legacy_db)
        except Exception:
            pass
    uniq = {}
    for s in students_rows:
        key = s.get('STUDENT_NO') or s.get('student_number')
        if key and key not in uniq:
            uniq[key] = s
    def _tcg_source(d):
        names = d.list_collection_names()
        col = 'tcg' if 'tcg' in names else None
        if not col:
            return []
        q = {}
        if ay:
            q['grad_term'] = {"$regex": ay, "$options":"i"}
        return list(d[col].find(q))
    tcg_rows = _tcg_source(db)
    if legacy_db is not None:
        try:
            tcg_rows += _tcg_source(legacy_db)
        except Exception:
            pass
    def _get(o,klist):
        for k in klist:
            v = o.get(k)
            if v not in [None,'']:
                return v
        return ''
    def _upper(s):
        return str(s or '').strip().upper()
    def _match_student_number(tcg):
        return _get(tcg, ['student_number','STUDENT_NO','STUDENT NO'])
    def _match_grad_term(t):
        s = _upper(_get(t, ['grad_term','GRAD_TERM']))
        if not semester:
            return True
        if semester == 'First Semester':
            return ('FIRST' in s) or ('1ST' in s)
        if semester == 'Second Semester':
            return ('SECOND' in s) or ('2ND' in s)
        if semester in ('Midyear', 'Summer/Midyear'):
            return ('MID' in s) or ('MYR' in s) or ('SUM' in s)
        return True
    merged = []
    for t in tcg_rows:
        sn = _match_student_number(t)
        if not sn:
            continue
        if ay and ay not in _upper(_get(t, ['grad_term','GRAD_TERM'])):
            continue
        if not _match_grad_term(t):
            continue
        stu = uniq.get(sn)
        if prog_filter and stu:
            deg = _upper(_get(stu, ['DEGREEE','PROGRAM','program','DEGREE']))
            if prog_filter not in deg:
                continue
        merged.append({
            'STUDENT_NO': sn,
            'LAST_NAME': _get(stu or {}, ['LAST_NAME','last_name']),
            'FIRST_NAME': _get(stu or {}, ['FIRST_NAME','first_name']),
            'MID_NAME': _get(stu or {}, ['MID_NAME','middle_name']),
            'DEGREEE': _get(stu or {}, ['DEGREEE','PROGRAM','program']),
            'GWA': t.get('GWA'),
            'GRAD_TERM': _get(t, ['grad_term','GRAD_TERM'])
        })
    merged.sort(key=lambda r: (r.get('GWA') is None, r.get('GWA', 0)))
    total = len(merged)
    start = (page-1)*limit
    end = start + limit
    results = merged[start:end]
    return render_template('graduation_ranking.html',
                           results=results, total=total, limit=limit, page=page,
                           selected_program=program_code, selected_semester=semester, selected_ay=ay)
 
@main_bp.route('/variable-units')
def variable_units():
    db = current_app.config['DB']
    legacy_db = current_app.config.get('LEGACY_DB')
    student_query = request.args.get('student_no','').strip()
    student = None
    major_desc = ''
    adviser = ''
    if student_query:
        def _find_student(d):
            return d['Students'].find_one({"STUDENT_NO": student_query}) or d['Students'].find_one({"student_number": student_query})
        student = _find_student(db)
        if not student and legacy_db is not None:
            try:
                student = _find_student(legacy_db)
            except Exception:
                pass
        if student:
            major_desc = _get_major_desc(student or {})
            major_code = _get_first(student or {}, ['MAJOR','Major','major'])
            if (not major_desc) or (_upper_str(major_desc) == _upper_str(major_code)):
                md = _find_major_description(db, major_code)
                if (not md) and legacy_db is not None:
                    try:
                        md = _find_major_description(legacy_db, major_code)
                    except Exception:
                        md = ''
                if md:
                    major_desc = md
            adviser = student.get('ADVISER') or ''
    rows_all = collect_all_grades(db, legacy_db, student_query) if student_query else []
    ue_rows = []
    def _find_course_doc(d, code):
        try:
            names = d.list_collection_names()
        except Exception:
            return None
        candidates = []
        for nm in names:
            up = nm.strip().lower()
            if up in ['course list', 'courselist', 'courses', 'subjects', 'subjectlist', 'subject list']:
                candidates.append(nm)
        if not candidates and 'Subjects' in names:
            candidates.append('Subjects')
        or_list = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
        for c in candidates:
            try:
                doc = d[c].find_one({'$or': or_list})
                if doc:
                    return doc
            except Exception:
                continue
        return None
    def _is_thesis_or_major(code, title):
        cu = _upper_str(code)
        tu = _upper_str(title)
        return ('THESIS' in cu) or ('THESIS' in tu) or ('MAJOR PRACTICE' in cu) or ('MAJOR PRACTICE' in tu) or ('PRACTICE' in cu) or ('PRACTICE' in tu)
    def _term_heading(tdisp):
        try:
            parts = (tdisp or '').split('/')
            if len(parts) == 2:
                short, ay = parts[0], parts[1]
                m = {'1': 'First Semester', '2': 'Second Semester', 'M': 'Midyear'}
                return f"{m.get(short, tdisp)} {ay}" if m.get(short) else tdisp
        except Exception:
            pass
        return tdisp
    def _find_ue_units(d, student_no, normalized_term, code):
        try:
            names = d.list_collection_names()
        except Exception:
            return None
        candidates = []
        for nm in names:
            low = nm.lower()
            if ('ue' in low and '200' in low) or ('units' in low and 'enroll' in low):
                candidates.append(nm)
        if not candidates:
            return None
        or_list = [{'STUDENT_NO': student_no}, {'student_number': student_no}]
        course_or = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
        for c in candidates:
            try:
                docs = list(d[c].find({'$and': [{'$or': or_list}, {'$or': course_or}]}))
                for rd in docs:
                    tdisp, _, _ = _parse_term_info(rd)
                    if tdisp == normalized_term:
                        uv = _get_first(rd, ['UNITS','units'])
                        if uv not in [None, '']:
                            return uv
            except Exception:
                continue
        return None
    for r in rows_all:
        code_up = _upper_str(r.get('course_code'))
        course_doc = _find_course_doc(db, code_up) or (_find_course_doc(legacy_db, code_up) if legacy_db is not None else None)
        title_val = _get_first(course_doc or {}, ['C_DESCRIPT','C_Descript','TITLE','title','course_title']) or r.get('course_title')
        if not _is_thesis_or_major(code_up, title_val):
            continue
        units_val = r.get('units')
        if units_val in [None, '']:
            ue_units = (_find_ue_units(db, student_query, r.get('term'), code_up) or (_find_ue_units(legacy_db, student_query, r.get('term'), code_up) if legacy_db is not None else None))
            if ue_units not in [None, '']:
                units_val = ue_units
        if units_val in [None, '']:
            units_val = _get_first(course_doc or {}, ['UNITS','units'])
        ue_rows.append({
            'TERM': _term_heading(r.get('term')),
            'COURSE': code_up,
            'UNITS': units_val,
            'FINAL_GRD': r.get('grade')
        })
    return render_template('variable_units.html', student_query=student_query, student=student, major_desc=major_desc, adviser=adviser, ue_rows=ue_rows)
 
@students_bp.route('/')
def list_students():
    students = Student.get_all()
    return render_template('students/list.html', students=students)

@students_bp.route('/search')
def search_students():
    query = request.args.get('query', '')
    if query:
        students = Student.search(query)
    else:
        students = Student.get_all()
    return render_template('students/list.html', students=students, query=query)

@students_bp.route('/view/<student_id>')
def view_student(student_id):
    student = Student.get_by_id(student_id)
    if not student:
        flash('Student not found', 'danger')
        return redirect(url_for('students.list_students'))
    
    grades = Student.get_grades(student_id)
    return render_template('students/view.html', student=student, grades=grades)

@students_bp.route('/add', methods=['GET', 'POST'])
def add_student():
    if request.method == 'POST':
        student_data = {
            'student_number': request.form.get('student_number'),
            'last_name': request.form.get('last_name'),
            'first_name': request.form.get('first_name'),
            'middle_name': request.form.get('middle_name', ''),
            'program': request.form.get('program'),
            'year_level': int(request.form.get('year_level')),
            'contact_number': request.form.get('contact_number', ''),
            'email': request.form.get('email', '')
        }
        
        student_id = Student.create(student_data)
        flash('Student added successfully', 'success')
        return redirect(url_for('students.view_student', student_id=student_id))
    
    return render_template('students/add.html')

@students_bp.route('/edit/<student_id>', methods=['GET', 'POST'])
def edit_student(student_id):
    student = Student.get_by_id(student_id)
    if not student:
        flash('Student not found', 'danger')
        return redirect(url_for('students.list_students'))
    
    if request.method == 'POST':
        student_data = {
            'student_number': request.form.get('student_number'),
            'last_name': request.form.get('last_name'),
            'first_name': request.form.get('first_name'),
            'middle_name': request.form.get('middle_name', ''),
            'program': request.form.get('program'),
            'year_level': int(request.form.get('year_level')),
            'contact_number': request.form.get('contact_number', ''),
            'email': request.form.get('email', '')
        }
        
        if Student.update(student_id, student_data):
            flash('Student updated successfully', 'success')
        else:
            flash('Failed to update student', 'danger')
        return redirect(url_for('students.view_student', student_id=student_id))
    
    return render_template('students/edit.html', student=student)

@students_bp.route('/delete/<student_id>', methods=['POST'])
def delete_student(student_id):
    if Student.delete(student_id):
        flash('Student deleted successfully', 'success')
    else:
        flash('Failed to delete student', 'danger')
    return redirect(url_for('students.list_students'))

@students_bp.route('/by-major', methods=['GET', 'POST'])
def get_students_by_major():
    from app.models.student_generator import StudentGenerator
    
    if request.method == 'POST':
        major = request.form.get('major')
        
        try:
            # Get all students for the selected major
            students = StudentGenerator.get_students_by_major(major)
            student_count = StudentGenerator.count_students_by_major(major)
            
            if students:
                flash(f'Found {student_count} students majoring in {major}', 'success')
                # Display the students in a table on the same page
                return render_template('students/generate.html', 
                                     available_majors=StudentGenerator.AVAILABLE_MAJORS,
                                     selected_major=major,
                                     students=students,
                                     student_count=student_count)
            else:
                flash(f'No students found for major: {major}', 'warning')
                
        except ValueError as e:
            flash(str(e), 'danger')
        except Exception as e:
            flash(f'Error retrieving students: {str(e)}', 'danger')
    
    # Get available majors for the form
    available_majors = StudentGenerator.AVAILABLE_MAJORS
    return render_template('students/generate.html', 
                         available_majors=available_majors)

# Advisers module
@advisers_bp.route('/')
def advisers_index():
    db = current_app.config['DB']
    legacy_db = current_app.config.get('LEGACY_DB')
    students_coll = current_app.config['STUDENTS_COLL']
    pipeline = [
        {"$group": {"_id": "$ADVISER", "count": {"$sum": 1}}},
        {"$sort": {"_id": 1}}
    ]
    groups = list(db[students_coll].aggregate(pipeline))
    if legacy_db is not None:
        try:
            legacy_groups = list(legacy_db[students_coll].aggregate(pipeline))
            merge = {}
            for g in groups + legacy_groups:
                k = g.get('_id') or 'Unassigned'
                merge[k] = merge.get(k, 0) + int(g.get('count', 0))
            advisers = [{"name": k, "count": v} for k, v in sorted(merge.items())]
        except Exception:
            advisers = [{"name": g.get('_id') or 'Unassigned', "count": g.get('count', 0)} for g in groups]
    else:
        advisers = [{"name": g.get('_id') or 'Unassigned', "count": g.get('count', 0)} for g in groups]
    return render_template('advisers/index.html', advisers=advisers)

@advisers_bp.route('/<adviser_name>')
def adviser_advisees(adviser_name):
    db = current_app.config['DB']
    legacy_db = current_app.config.get('LEGACY_DB')
    students_coll = current_app.config['STUDENTS_COLL']
    query = {"ADVISER": adviser_name} if adviser_name != 'Unassigned' else {"$or": [{"ADVISER": {"$exists": False}}, {"ADVISER": ""}]}
    fields = {
        "STUDENT_NO": 1, "LAST_NAME": 1, "FIRST_NAME": 1, "MID_NAME": 1, "PROGRAM": 1, "YEAR_LEVEL": 1
    }
    raw = list(db[students_coll].find(query, fields))
    if legacy_db is not None:
        try:
            raw += list(legacy_db[students_coll].find(query, fields))
        except Exception:
            pass
    unique_map = {}
    for s in raw:
        key = s.get('STUDENT_NO') or s.get('student_number')
        if key not in unique_map:
            unique_map[key] = s
    advisees = sorted(unique_map.values(), key=lambda x: (x.get('LAST_NAME',''), x.get('FIRST_NAME','')))
    return render_template('advisers/advisees.html', adviser=adviser_name, advisees=advisees)

@advisers_bp.route('/report/<adviser_name>')
def adviser_report(adviser_name):
    db = current_app.config['DB']
    legacy_db = current_app.config.get('LEGACY_DB')
    students_coll = current_app.config['STUDENTS_COLL']
    
    # Check if we should show ALL advisees or only those with graduation data
    show_all = request.args.get('all') == '1'
    
    if show_all:
        query = {"ADVISER": adviser_name} if adviser_name != 'Unassigned' else {"$or": [{"ADVISER": {"$exists": False}}, {"ADVISER": ""}]}
    else:
        # Query for students who have a MAJOR (not empty or null) and the specified adviser
        # Additionally, only include records that have GRAD_FAC, GRAD_UC, and GRADTERM populated
        query = {
            "ADVISER": adviser_name,
            "$and": [
                {"MAJOR": {"$exists": True}},
                {"MAJOR": {"$ne": ""}},
                {"MAJOR": {"$ne": None}},
                {"GRAD_FAC": {"$exists": True}},
                {"GRAD_FAC": {"$nin": ["", None]}},
                {"GRAD_UC": {"$exists": True}},
                {"GRAD_UC": {"$nin": ["", None]}},
                {"GRADTERM": {"$exists": True}},
                {"GRADTERM": {"$nin": ["", None]}}
            ]
        }
    
    fields = {
        "STUDENT_NO": 1, "LAST_NAME": 1, "FIRST_NAME": 1, "MID_NAME": 1, "DEGREE": 1, "MAJOR": 1,
        "GRAD_FAC": 1, "GRAD_UC": 1, "GRADTERM": 1, "PROGRAM": 1
    }
    
    raw = list(db[students_coll].find(query, fields))
    if legacy_db is not None:
        try:
            raw += list(legacy_db[students_coll].find(query, fields))
        except Exception:
            pass
            
    unique_map = {}
    for s in raw:
        key = s.get('STUDENT_NO') or s.get('student_number')
        if key not in unique_map:
            unique_map[key] = s
            
    advisees = sorted(unique_map.values(), key=lambda x: (x.get('LAST_NAME',''), x.get('FIRST_NAME','')))
    
    from datetime import datetime
    today = datetime.now().strftime("%d %B %Y")
    
    # Fetch signatories from DB or use defaults (matching TCG logic)
    def _fetch_report_signatories(d):
        try:
            return d['signatories'].find_one({'type': 'report'}) or d['signatories'].find_one({'type': 'tcg'})
        except Exception:
            return None

    signatories = _fetch_report_signatories(db)
    if not signatories and legacy_db is not None:
        signatories = _fetch_report_signatories(legacy_db)
    
    if not signatories:
        signatories = {
            'collegesec': 'SHERRY B. MARASIGAN, PhD',
            'sectitle': 'College Secretary'
        }
    
    return render_template('advisers/report.html', 
                         adviser=adviser_name, 
                         advisees=advisees, 
                         today=today,
                         signatories=signatories,
                         show_all=show_all)

@main_bp.route('/tcg/generate', methods=['GET'])
def tcg_generate():
    return render_template('tcg_generate.html')

@main_bp.route('/tcg/generate', methods=['POST'])
def generate_tcg_post():
    student_id = request.form.get('student_id')
    term = request.form.get('term')
    remarks = request.form.get('remarks','')
    return redirect(url_for('main.tcg_view', student_id=student_id, term=term, remarks=remarks))

@main_bp.route('/tcg/view/<student_id>')
def tcg_view(student_id):
    db = current_app.config['DB']
    legacy_db = current_app.config.get('LEGACY_DB')
    term_q = request.args.get('term','').strip()
    remarks = request.args.get('remarks','')
    rows = collect_all_grades(db, legacy_db, student_id)
    if term_q:
        target_term, _, _ = _parse_term_info({'RAW_TERM': term_q})
        if target_term:
            norm_in = _upper_str(term_q).replace(' ', '')
            rows = [r for r in rows if (r.get('term') == target_term) or (_upper_str(r.get('term','')).replace(' ','') == norm_in)]
    
    # Define all helper functions first to avoid UnboundLocalError
    def _sem_label(short):
        if short == '1':
            return 'FIRST SEMESTER'
        if short == '2':
            return 'SECOND SEMESTER'
        return 'MIDYEAR'
    def _units_to_float(val):
        s = '' if val is None else str(val).strip()
        if not s:
            return None
        s = s.replace('(', '').replace(')', '')
        import re as _re
        m = _re.search(r'([0-9]+(?:\.[0-9]+)?)', s)
        try:
            return float(m.group(1)) if m else None
        except Exception:
            return None
    def _find_course_doc(d, code):
        names = d.list_collection_names()
        candidates = []
        for nm in names:
            up = nm.strip().lower()
            if up in ['course list', 'courselist', 'courses', 'subjects', 'subjectlist', 'subject list']:
                candidates.append(nm)
        if not candidates and 'Subjects' in names:
            candidates.append('Subjects')
        or_list = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
        for c in candidates:
            try:
                doc = d[c].find_one({'$or': or_list})
                if doc:
                    return doc
            except Exception:
                pass
        return None
    
    # First, find the thesis/MP row that has the final numerical grade (for both semester and overall calculations)
    thesis_mp_final_row_index = None
    thesis_mp_final_sem_key = None
    for idx, r in enumerate(rows):
        code_up = _upper_str(r.get('course_code'))
        course_doc = _find_course_doc(db, code_up) or (_find_course_doc(legacy_db, code_up) if legacy_db is not None else None)
        title_val = _get_first(course_doc or {}, ['C_DESCRIPT','C_Descript','TITLE','title','course_title']) or r.get('course_title')
        is_thesis_mp = ('THESIS' in code_up) or ('THESIS' in title_val) or ('MAJOR PRACTICE' in code_up) or ('MAJOR PRACTICE' in title_val) or ('PRACTICE' in code_up) or ('PRACTICE' in title_val) or any(x in code_up for x in ['200', '200A', '200-A', '198'])
        if is_thesis_mp:
            grade_str = '' if r.get('grade') is None else str(r.get('grade')).strip().upper()
            # Check for completion/removal grade
            co_rvl_val = None
            try:
                # Find removal/completion grade
                def _find_removal_for_term_temp(d, normalized_term, code):
                    names_temp = d.list_collection_names()
                    candidates_temp = []
                    for nm in names_temp:
                        up_temp = nm.strip().lower()
                        if 'remov' in up_temp or 'complet' in up_temp:
                            candidates_temp.append(nm)
                    or_list_temp = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
                    for c_temp in candidates_temp:
                        try:
                            docs_temp = list(d[c_temp].find({'$or': or_list_temp}))
                            for rd_temp in docs_temp:
                                tdisp_temp, _, _ = _parse_term_info(rd_temp)
                                if tdisp_temp == normalized_term:
                                    return _get_first(rd_temp, ['REMOVE_GRD','remove_grd','COMPLETION','completion'])
                        except Exception:
                            pass
                    return ''
                co_rvl_val = (_find_removal_for_term_temp(db, r.get('term'), code_up) or
                            (_find_removal_for_term_temp(legacy_db, r.get('term'), code_up) if legacy_db is not None else ''))
            except Exception:
                pass
            eff_grade_str = grade_str
            if grade_str in ['INC','4.0','4','DRP'] and (co_rvl_val not in [None, '']):
                gtmp = str(co_rvl_val).strip()
                try:
                    float(gtmp.replace(',', '.'))
                    eff_grade_str = gtmp
                except Exception:
                    pass
            # Check if eff_grade_str is numerical
            try:
                float(str(eff_grade_str).replace(',', '.'))
                thesis_mp_final_row_index = idx
                # Also compute the semester key for this row
                term_temp = r.get('term') or ''
                parts_temp = term_temp.split('/')
                if len(parts_temp) == 2:
                    sem_short_temp, ay_temp = parts_temp[0], parts_temp[1]
                    thesis_mp_final_sem_key = (ay_temp, _sem_label(sem_short_temp))
                break
            except Exception:
                pass
    # Build semester groupings expected by template
    semester_grades = {}
    semester_units = {}
    semester_gwa_num = {}
    semester_gwa_den = {}
    semester_academic_standing = {}
    semester_thesis_awarded = {}
    semester_thesis_avg_awarded = {}
    all_semesters_ordered = []
    semkey_to_remark = {}
    semkey_to_activities = {}
    non_academic_subjects = ['HK 11', 'HK 12', 'PE 1', 'PE 2', 'PE I', 'PE II', 'NSTP 1', 'NSTP 2', 'NSTP I', 'NSTP II']
    seminar_courses = ['AGRI 199', 'FST 199', 'PPTH 199', 'HORT 199', 'ASYS 199', 'AGR 199', 'AERS 199', 'ANSC 199', 'ASI 199']
    def _find_removal_grade(d, term_raw, code):
        names = d.list_collection_names()
        candidates = []
        for nm in names:
            up = nm.strip().lower()
            if 'remov' in up or 'complet' in up:
                candidates.append(nm)
        or_list = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
        for c in candidates:
            try:
                docs = list(d[c].find({'$or': or_list}))
                for rd in docs:
                    tval = _upper_str(_get_first(rd, ['TERM','term']))
                    if tval == _upper_str(term_q):
                        return _get_first(rd, ['REMOVE_GRD','remove_grd','COMPLETION','completion'])
            except Exception:
                pass
        return ''
    from app.curriculum_data import HK_ACTIVITIES
    import re
    # Fetch HK activities from DB for better enrichment
    all_hk_map = HK_ACTIVITIES.copy()
    try:
        custom_hk = list(current_app.config['DB']['HK_Activities'].find({}))
        for item in custom_hk:
            code_hk = item.get('code')
            name_hk = item.get('name')
            if code_hk and name_hk:
                all_hk_map[code_hk.upper()] = name_hk
    except Exception:
        pass

    semester_thesis_gwa_processed = False
    semester_thesis_ue_processed = False
    for idx, r in enumerate(rows):
        term = r.get('term') or ''
        # Enrich HK activities with names just like in the checklist
        original_code = _upper_str(r.get('course_code'))
        if 'HK' in original_code:
            # 1. Try to get code from SECTION first (look for the 1st 2 variable)
            section_val = _upper_str(_get_first(r, ['SECTION', 'section', 'CLASS_SECTION']))
            
            # Priority: exact match from start of section (handles 2, 3, or more chars)
            hk_code_found = None
            for h_code in sorted(all_hk_map.keys(), key=len, reverse=True):
                if section_val.startswith(h_code):
                    hk_code_found = h_code
                    break
            
            # Fallback to 1st 2 chars if user specifically wants that
            if not hk_code_found and len(section_val) >= 2:
                hk_code_2 = section_val[:2]
                if hk_code_2 in all_hk_map:
                    hk_code_found = hk_code_2
            
            if hk_code_found:
                activity_name = all_hk_map[hk_code_found]
                r['activity_name'] = activity_name
                # We keep r['course_code'] as is for subject lookup, but can add the activity to it for display
                r['display_code'] = f"{original_code}-{hk_code_found}"
                # If we found an activity, we should also update the display title to include the activity name
                # but we'll do that during row_obj creation to avoid overwriting original data prematurely
            else:
                # Fallback 2: Try to extract from "HK 12 (ABOX)" or similar
                hk_match = re.search(r'\((.*?)\)', original_code)
                if hk_match:
                    hk_code = hk_match.group(1).upper()
                    if hk_code in all_hk_map:
                        r['activity_name'] = all_hk_map[hk_code]
                        r['display_code'] = f"{original_code}-{hk_code}"
                else:
                    # Fallback 3: Try to find a code directly in the string
                    for h_code in all_hk_map.keys():
                        if h_code in original_code:
                            r['activity_name'] = all_hk_map[h_code]
                            r['display_code'] = f"{original_code}-{h_code}"
                            break

        parts = term.split('/')
        if len(parts) == 2:
            sem_short, ay = parts[0], parts[1]
        else:
            sem_short, ay = '', ''
        key = (ay, _sem_label(sem_short))
        if key not in semester_grades:
            semester_grades[key] = []
            semester_units[key] = 0.0
            semester_gwa_num[key] = 0.0
            semester_gwa_den[key] = 0.0
            # Track thesis contribution to averages per semester (not used for averages anymore)
            semester_thesis_avg_awarded[key] = False
            semester_academic_standing[key] = 'GOOD'
            semester_thesis_awarded[key] = False
            if key not in all_semesters_ordered:
                all_semesters_ordered.append(key)
        # Append row with fields template may use
        # Enrich with course title, units, and removal/completion fetched from DBs
        code_up = _upper_str(r.get('course_code'))
        # Course doc for title/units fallback
        course_doc = _find_course_doc(current_app.config['DB'], code_up) or (_find_course_doc(legacy_db, code_up) if legacy_db is not None else None)
        title_val = _get_first(course_doc or {}, ['C_DESCRIPT','C_Descript','TITLE','title','course_title']) or r.get('course_title')
        # Add asterisk to title if SUBJ_TYPE is "X"
        if r.get('subj_type') == 'X':
             title_val = f"*{title_val}"
        units_val = r.get('units')
        if units_val in [None, '']:
            units_val = _get_first(course_doc or {}, ['UNITS','units'])
        # Find removal/completion by matching normalized term against removal entries
        def _find_removal_for_term(d, normalized_term, code):
            names = d.list_collection_names()
            candidates = []
            for nm in names:
                up = nm.strip().lower()
                if 'remov' in up or 'complet' in up:
                    candidates.append(nm)
            or_list = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
            for c in candidates:
                try:
                    docs = list(d[c].find({'$or': or_list}))
                    for rd in docs:
                        tdisp, _, _ = _parse_term_info(rd)
                        if tdisp == normalized_term:
                            return _get_first(rd, ['REMOVE_GRD','remove_grd','COMPLETION','completion'])
                except Exception:
                    pass
            return ''
        def _is_thesis_course_row(code, title):
            cu = _upper_str(code)
            tu = _upper_str(title)
            return ('THESIS' in cu) or ('THESIS' in tu) or ('MAJOR PRACTICE' in cu) or ('MAJOR PRACTICE' in tu) or ('PRACTICE' in cu) or ('PRACTICE' in tu)
        def _find_ue_units(d, student_no, normalized_term, code):
            names = d.list_collection_names()
            candidates = []
            for nm in names:
                up = nm.strip().lower()
                if ('ue' in up and '200' in up) or ('units' in up and 'enroll' in up):
                    candidates.append(nm)
            if not candidates:
                return None
            or_list = [{'STUDENT_NO': student_no}, {'student_number': student_no}]
            course_or = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
            for c in candidates:
                try:
                    docs = list(d[c].find({'$and': [{'$or': or_list}, {'$or': course_or}]}))
                    for rd in docs:
                        tdisp, _, _ = _parse_term_info(rd)
                        if tdisp == normalized_term:
                            uv = _get_first(rd, ['UNITS','units'])
                            if uv not in [None, '']:
                                return uv
                except Exception:
                    pass
            return None
        if _is_thesis_course_row(code_up, title_val):
            ue_units = (_find_ue_units(current_app.config['DB'], student_id, r.get('term'), code_up) or
                        (_find_ue_units(legacy_db, student_id, r.get('term'), code_up) if legacy_db is not None else None))
            if ue_units not in [None, '']:
                units_val = ue_units
        co_rvl = (_find_removal_for_term(current_app.config['DB'], r.get('term'), code_up) or
                  (_find_removal_for_term(legacy_db, r.get('term'), code_up) if legacy_db is not None else ''))
        # Remarks based on grade value (blank for passed)
        gval = r.get('grade')
        remark_text = ''
        if not _is_passed_grade(gval):
            gs = '' if gval is None else str(gval).strip().upper()
            if gs in ['INC','DRP']:
                remark_text = gs
        
        # Prepare the course title - if it's HK 12, ensure we use the specific activity title
        final_title = title_val
        if 'HK 12' in code_up and r.get('activity_name'):
            # The user wants something like "HK 12-TTN (Table Tennis)" or just "Table Tennis"
            # Since the course_code already has HK 12-TTN via display_code, we update title to "Table Tennis"
            final_title = r.get('activity_name')

        row_obj = {
            'course_code': r.get('display_code') if r.get('display_code') else r.get('course_code'),
            'course_title': final_title,
            'units': units_val,
            'grade': r.get('grade'),
            'co_rvl': co_rvl,
            'completion_removal': co_rvl,
            'remarks': remark_text
        }
        semester_grades[key].append(row_obj)
        # Semester-wise GWA and Units Earned computation
        c_code_up = (r.get('course_code') or '').upper()
        is_non_acad = any(n.upper() in c_code_up for n in non_academic_subjects)
        subj_t = _upper_str(r.get('subj_type'))
        is_subj_x = subj_t == 'X'
        u = _units_to_float(units_val)
        grade_str = '' if r.get('grade') is None else str(r.get('grade')).strip().upper()
        eff_grade_str = grade_str
        try:
            if grade_str in ['INC', '4.0', '4', 'DRP'] and (co_rvl not in [None, '']):
                gtmp = str(co_rvl).strip()
                float(gtmp.replace(',', '.'))
                eff_grade_str = gtmp
        except Exception:
            pass

        if u is not None:
            # Check if entirely excluded
            is_entirely_excluded = is_subj_x or is_non_acad
            if not is_entirely_excluded:
                # Check if it's 2nd Sem 2019-2020
                is_2nd_sem_2019_2020 = key == ('2019-2020', 'SECOND SEMESTER')
                
                # Check if it's thesis/major practice
                is_thesis_mp = _is_thesis_course_row(code_up, title_val) or any(x in code_up for x in ['200', '200A', '200-A', '198']) or any(x in _upper_str(title_val) for x in ['MAJOR PRACTICE', 'PRACTICUM'])
                
                # Check if grade is numerical
                is_grade_numerical = False
                gnum = None
                try:
                    gnum = float(str(eff_grade_str).replace(',', '.'))
                    is_grade_numerical = True
                except Exception:
                    pass
                
                # Check if it's a seminar course
                is_seminar = any(sc.upper() in c_code_up for sc in seminar_courses)
                
                # GWA computation
                if not is_2nd_sem_2019_2020:
                    if is_thesis_mp:
                        if thesis_mp_final_row_index is not None and idx == thesis_mp_final_row_index and not semester_thesis_gwa_processed:
                            # This is the thesis/MP final grade row: use exactly 6 units
                            if is_grade_numerical:
                                semester_gwa_num[key] += (6.0 * gnum)
                                semester_gwa_den[key] += 6.0
                            semester_thesis_gwa_processed = True
                        # Else: progress enrollment, 0 units
                    else:
                        # Normal course
                        if is_grade_numerical:
                            semester_gwa_num[key] += (u * gnum)
                            semester_gwa_den[key] += u
                        else:
                            # Non-numerical grade, check if seminar
                            if is_seminar:
                                # Special seminar rules - for now, skip
                                pass
                
                # Units earned computation
                if is_thesis_mp:
                    if thesis_mp_final_row_index is not None and idx == thesis_mp_final_row_index and not semester_thesis_ue_processed:
                        # This is the thesis/MP final grade row: add exactly 6 units
                        semester_units[key] += 6.0
                        semester_thesis_ue_processed = True
                    # Else: progress enrollment, 0 units
                else:
                    # Normal course
                    is_completed = False
                    if is_grade_numerical:
                        is_completed = True
                    else:
                        # Check if grade is P/S/Pass/Passed
                        if eff_grade_str in ['P', 'S', 'PASS', 'PASSED']:
                            is_completed = True
                    
                    if is_completed:
                        # Add to semester units
                        semester_units[key] += u
    # Compute semester GWA
    semester_gwa = {}
    for k in semester_gwa_den:
        # Exclude Second Semester 2019-2020 from GWA computation for that specific term
        if k == ('2019-2020', 'SECOND SEMESTER'):
            semester_gwa[k] = None
        else:
            den = semester_gwa_den[k]
            semester_gwa[k] = (semester_gwa_num[k] / den) if den > 0 else None
    
    # Collect Semestral Remarks per semester
    def _collect_sem_remark_from_db(d):
        names = d.list_collection_names()
        candidates = []
        for nm in names:
            low = nm.lower()
            if ('remark' in low) or ('activity' in low) or ('sem' in low and ('status' in low or 'remark' in low or 'activity' in low)):
                candidates.append(nm)
        if not candidates:
            return
        def _find_activity_desc(d2, code_val, student_no_val):
            if not code_val:
                return ''
            names2 = d2.list_collection_names()
            cands2 = []
            for nm2 in names2:
                lw = nm2.lower()
                if ('activity' in lw) or ('sem' in lw and 'activity' in lw):
                    cands2.append(nm2)
            if not cands2:
                return ''
            or_id = [{'STUDENT_NO': student_no_val}, {'student_number': student_no_val}]
            for c2 in cands2:
                try:
                    q = {'$and': [{'$or': or_id}, {'CODE': code_val}]}
                    doc2 = d2[c2].find_one(q)
                    if doc2:
                        return _get_first(doc2, ['DESCRIPT','descript','DESCRIPTION','description'])
                except Exception:
                    pass
            return ''
        or_list = [{'STUDENT_NO': student_id}, {'student_number': student_id}]
        for c in candidates:
            try:
                docs = list(d[c].find({'$or': or_list}))
                for rd in docs:
                    term_disp, _, _ = _parse_term_info(rd)
                    parts = term_disp.split('/') if term_disp else []
                    if len(parts) == 2:
                        sem_short, ay = parts[0], parts[1]
                        key_str = f"{ay}|{_sem_label(sem_short)}"
                        remark_text = _get_first(rd, ['REMARKS','remarks','description'])
                        action_text = _get_first(rd, ['DESCRIPT','DESCRIPTIO','ACTION','action'])
                        code_val = _get_first(rd, ['CODE','code'])
                        term_val = _get_first(rd, ['TERM','term','RAW_TERM','raw_term'])
                        if (remark_text or action_text) and (key_str not in semkey_to_remark):
                            desc = action_text or remark_text
                            if not desc:
                                desc = ''
                            if code_val:
                                try:
                                    desc2 = _find_activity_desc(current_app.config['DB'], code_val, student_id)
                                except Exception:
                                    desc2 = ''
                                if (not desc2) and legacy_db is not None:
                                    try:
                                        desc2 = _find_activity_desc(legacy_db, code_val, student_id)
                                    except Exception:
                                        desc2 = ''
                                if desc2:
                                    desc = desc2
                            label = f"{_sem_label(sem_short)} {ay}"
                            semkey_to_remark[key_str] = f"{label} ({desc})"
            except Exception:
                pass
    _collect_sem_remark_from_db(current_app.config['DB'])
    if legacy_db is not None:
        try:
            _collect_sem_remark_from_db(legacy_db)
        except Exception:
            pass
    # Collect Semestral Activities (ACTION/STATUS/REMARKS) per semester
    def _collect_sem_activities_from_db(d):
        names = d.list_collection_names()
        candidates = []
        for nm in names:
            low = nm.lower()
            if ('semestral' in low and 'remark' in low) or ('activity' in low) or ('sem' in low and ('activity' in low or 'remark' in low)):
                candidates.append(nm)
        if not candidates:
            return
        or_list = [{'STUDENT_NO': student_id}, {'student_number': student_id}]
        for c in candidates:
            try:
                docs = list(d[c].find({'$or': or_list}))
                for rd in docs:
                    term_disp, _, _ = _parse_term_info(rd)
                    parts = term_disp.split('/') if term_disp else []
                    if len(parts) == 2:
                        sem_short, ay = parts[0], parts[1]
                        key_str = f"{ay}|{_sem_label(sem_short)}"
                        rd['TERM_LABEL'] = (f"{_sem_label(sem_short)} {ay}") if ay else _get_first(rd, ['TERM','term','GRAD_TERM','grad_term','ACAD_YEAR'])
                        base_desc = _get_first(rd, ['DESCRIPT','descript','DESCRIPTION','description','ACTION','action'])
                        if rd['TERM_LABEL'] and base_desc:
                            rd['DESCRIPT'] = f"{rd['TERM_LABEL']} ({base_desc})"
                        if rd.get('REMARKS') or rd.get('remarks'):
                            base_rm = _get_first(rd, ['REMARKS','remarks'])
                            rd['REMARKS'] = f"{base_rm} — {rd['TERM_LABEL']}" if rd['TERM_LABEL'] else base_rm
                        else:
                            rd['REMARKS'] = rd['TERM_LABEL']
                        semkey_to_activities.setdefault(key_str, []).append(rd)
            except Exception:
                pass
    _collect_sem_activities_from_db(current_app.config['DB'])
    if legacy_db is not None:
        try:
            _collect_sem_activities_from_db(legacy_db)
        except Exception:
            pass
    # Ensure semesters with only activities/remarks also render
    try:
        existing_keys = set(all_semesters_ordered)
        def _tuple_from_str_key(s):
            try:
                parts = str(s).split('|')
                if len(parts) == 2:
                    return (parts[0], parts[1])
            except Exception:
                return None
            return None
        for k in list(semkey_to_activities.keys()):
            tp = _tuple_from_str_key(k)
            if tp and (tp not in existing_keys):
                all_semesters_ordered.append(tp)
                existing_keys.add(tp)
        for k in list(semkey_to_remark.keys()):
            tp = _tuple_from_str_key(k)
            if tp and (tp not in existing_keys):
                all_semesters_ordered.append(tp)
                existing_keys.add(tp)
    except Exception:
        pass
    
    # Sort semesters by AY and sem order to ensure chronological consistency
    def _get_sem_sort_key(s_tuple):
        try:
            ay = s_tuple[0]
            sem_label = s_tuple[1]
            start_year = 0
            if ay:
                ay_parts = ay.split('-')
                start_year = int(ay_parts[0])
            sem_order = 0
            # Logic: FIRST (1) -> SECOND (2) -> MIDYEAR (3)
            if 'FIRST' in sem_label: sem_order = 1
            elif 'SECOND' in sem_label: sem_order = 2
            elif 'MIDYEAR' in sem_label or 'SUMMER' in sem_label: sem_order = 3
            
            # Adjustment for Midyear: if it's a single year (e.g., 2024 MIDYEAR), 
            # it belongs to the preceding academic year (2023-2024)
            if sem_order == 3 and '-' not in ay:
                start_year -= 1
                
            return (start_year, sem_order)
        except Exception:
            return (0, 0)
    
    all_semesters_ordered.sort(key=_get_sem_sort_key)
    # No need to flatten, we want to keep the (ay, sem_label) tuples as keys

    for k, ro in semkey_to_remark.items():
        if (k not in semkey_to_activities) or (len(semkey_to_activities.get(k, [])) == 0):
            semkey_to_activities.setdefault(k, []).append({
                'DESCRIPT': ro if isinstance(ro, str) else '',
                'STATUS': '',
                'REMARKS': '',
                'TERM_LABEL': ''
            })
    tcg_table_rows = []
    for r in rows:
        code = _upper_str(r.get('course_code'))
        course_doc = _find_course_doc(current_app.config['DB'], code) or (_find_course_doc(legacy_db, code) if legacy_db is not None else None)
        title_val = _get_first(course_doc or {}, ['C_DESCRIPT','C_Descript','TITLE','title','course_title'])
        units_val = r.get('units')
        if units_val in [None, '']:
            units_val = _get_first(course_doc or {}, ['UNITS','units'])
        def _is_thesis_course_row(code, title):
            cu = _upper_str(code)
            tu = _upper_str(title)
            return ('THESIS' in cu) or ('THESIS' in tu) or ('MAJOR PRACTICE' in cu) or ('MAJOR PRACTICE' in tu) or ('PRACTICE' in cu) or ('PRACTICE' in tu)
        def _find_ue_units(d, student_no, normalized_term, code):
            names = d.list_collection_names()
            candidates = []
            for nm in names:
                up = nm.strip().lower()
                if ('ue' in up and '200' in up) or ('units' in up and 'enroll' in up):
                    candidates.append(nm)
            if not candidates:
                return None
            or_list = [{'STUDENT_NO': student_no}, {'student_number': student_no}]
            course_or = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
            for c in candidates:
                try:
                    docs = list(d[c].find({'$and': [{'$or': or_list}, {'$or': course_or}]}))
                    for rd in docs:
                        tdisp, _, _ = _parse_term_info(rd)
                        if tdisp == r.get('term'):
                            uv = _get_first(rd, ['UNITS','units'])
                            if uv not in [None, '']:
                                return uv
                except Exception:
                    pass
            return None
        if _is_thesis_course_row(code, title_val):
            ue_units = (_find_ue_units(current_app.config['DB'], student_id, r.get('term'), code) or
                        (_find_ue_units(legacy_db, student_id, r.get('term'), code) if legacy_db is not None else None))
            if ue_units not in [None, '']:
                units_val = ue_units
        remove_val = _find_removal_grade(current_app.config['DB'], term_q, code) or (_find_removal_grade(legacy_db, term_q, code) if legacy_db is not None else '')
        
        # Determine final display title for tcg_table_rows
        final_table_title = title_val
        if 'HK 12' in code and r.get('activity_name'):
            final_table_title = r.get('activity_name')

        tcg_table_rows.append({
            'COURSE': r.get('display_code') if r.get('display_code') else code,
            'C_DESCRIPT': final_table_title,
            'UNITS': units_val,
            'FINAL_GRD': r.get('grade'),
            'REMOVE_GRD': remove_val
        })
    def _find_student(d):
        fields = ['STUDENT_NO','student_number','STUD_NO','STUDENT NO','STUDENTNO','IDNO']
        or_list = [{f: student_id} for f in fields]
        try:
            doc = d['Students'].find_one({'$or': or_list}) or d['Students'].find_one({"student_id": student_id})
        except Exception:
            doc = d['Students'].find_one({"STUDENT_NO": student_id}) or d['Students'].find_one({"student_number": student_id})
        return doc
    student = _find_student(current_app.config['DB'])
    if not student and legacy_db is not None:
        try:
            student = _find_student(legacy_db)
        except Exception:
            pass
    # Compute overall GWA and Units Earned
    overall_units_earned = 0.0
    overall_units_enrolled = 0.0
    overall_gwa_num = 0.0
    overall_gwa_den = 0.0
    overall_gpa_num = 0.0
    overall_gpa_den = 0.0
    seen_passed_courses = set()  # To avoid counting retaken courses multiple times
    overall_thesis_mp_gwa_processed = False  # Track if we've already processed thesis/MP for GWA
    overall_thesis_mp_ue_processed = False  # Track if we've already processed thesis/MP for Units Earned

    # Now compute overall GWA and Units Earned
    for idx, r in enumerate(rows):
        code_up = _upper_str(r.get('course_code'))
        course_doc = _find_course_doc(current_app.config['DB'], code_up) or (_find_course_doc(legacy_db, code_up) if legacy_db is not None else None)
        title_val = _get_first(course_doc or {}, ['C_DESCRIPT','C_Descript','TITLE','title','course_title']) or r.get('course_title')
        
        # Get units
        units_val = r.get('units')
        try:
            # Find UE units for thesis/MP
            def _find_ue_units(d, student_no, normalized_term, code):
                names = d.list_collection_names()
                candidates = []
                for nm in names:
                    up = nm.strip().lower()
                    if ('ue' in up and '200' in up) or ('units' in up and 'enroll' in up):
                        candidates.append(nm)
                if not candidates:
                    return None
                or_list = [{'STUDENT_NO': student_no}, {'student_number': student_no}]
                course_or = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
                for c in candidates:
                    try:
                        docs = list(d[c].find({'$and': [{'$or': or_list}, {'$or': course_or}]}))
                        for rd in docs:
                            tdisp, _, _ = _parse_term_info(rd)
                            if tdisp == normalized_term:
                                uv = _get_first(rd, ['UNITS','units'])
                                if uv not in [None, '']:
                                    return uv
                    except Exception:
                        pass
                return None
            is_thesis_mp_for_ue = ('THESIS' in code_up) or ('THESIS' in title_val) or ('MAJOR PRACTICE' in code_up) or ('MAJOR PRACTICE' in title_val) or ('PRACTICE' in code_up) or ('PRACTICE' in title_val) or any(x in code_up for x in ['200', '200A', '200-A', '198'])
            if is_thesis_mp_for_ue:
                ue_units = (_find_ue_units(current_app.config['DB'], student_id, r.get('term'), code_up) or
                            (_find_ue_units(legacy_db, student_id, r.get('term'), code_up) if legacy_db is not None else None))
                if ue_units not in [None, '']:
                    units_val = ue_units
        except Exception:
            pass
        if units_val in [None, '']:
            try:
                units_val = _get_first(course_doc or {}, ['UNITS','units'])
            except Exception:
                pass
        u = _units_to_float(units_val)
        if u is None:
            continue

        overall_units_enrolled += u

        # Apply filters
        subj_t = _upper_str(r.get('subj_type'))
        is_subj_x = subj_t == 'X'
        is_non_acad = any(n.upper() in code_up for n in non_academic_subjects)
        is_entirely_excluded = is_subj_x or is_non_acad
        if is_entirely_excluded:
            continue

        # Get term info
        term_val = str(r.get('term') or '')
        is_2nd_sem_2019_2020 = term_val == '2/2019-2020'

        # Check if thesis/MP
        is_thesis_mp = ('THESIS' in code_up) or ('THESIS' in title_val) or ('MAJOR PRACTICE' in code_up) or ('MAJOR PRACTICE' in title_val) or ('PRACTICE' in code_up) or ('PRACTICE' in title_val) or any(x in code_up for x in ['200', '200A', '200-A', '198'])

        # Get effective grade
        grade_str = '' if r.get('grade') is None else str(r.get('grade')).strip().upper()
        co_rvl_val = None
        try:
            # Find removal/completion grade
            def _find_removal_for_term(d, normalized_term, code):
                names = d.list_collection_names()
                candidates = []
                for nm in names:
                    up = nm.strip().lower()
                    if 'remov' in up or 'complet' in up:
                        candidates.append(nm)
                or_list = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
                for c in candidates:
                    try:
                        docs = list(d[c].find({'$or': or_list}))
                        for rd in docs:
                            tdisp, _, _ = _parse_term_info(rd)
                            if tdisp == normalized_term:
                                return _get_first(rd, ['REMOVE_GRD','remove_grd','COMPLETION','completion'])
                    except Exception:
                        pass
                return ''
            co_rvl_val = (_find_removal_for_term(current_app.config['DB'], r.get('term'), code_up) or
                        (_find_removal_for_term(legacy_db, r.get('term'), code_up) if legacy_db is not None else ''))
        except Exception:
            pass
        eff_grade_str = grade_str
        if grade_str in ['INC','4.0','4','DRP'] and (co_rvl_val not in [None, '']):
            gtmp = str(co_rvl_val).strip()
            try:
                float(gtmp.replace(',', '.'))
                eff_grade_str = gtmp
            except Exception:
                pass

        # Check if grade is numerical
        is_grade_numerical = False
        gnum = None
        try:
            gnum = float(str(eff_grade_str).replace(',', '.'))
            is_grade_numerical = True
        except Exception:
            pass

        # Check if seminar course
        is_seminar = any(sc.upper() in code_up for sc in seminar_courses)

        # Compute GWA and GPA
        if not is_2nd_sem_2019_2020:
            if is_thesis_mp:
                if thesis_mp_final_row_index is not None and idx == thesis_mp_final_row_index and not overall_thesis_mp_gwa_processed:
                    # This is the thesis/MP final grade row: use exactly 6 units for GWA/GPA
                    if is_grade_numerical:
                        # GWA computation
                        overall_gwa_num += (6.0 * gnum)
                        overall_gwa_den += 6.0
                        # GPA computation (exclude grade 5)
                        if gnum != 5.0 and gnum != 5:
                            overall_gpa_num += (6.0 * gnum)
                            overall_gpa_den += 6.0
                        overall_thesis_mp_gwa_processed = True
                # Else: progress enrollment, 0 units
            else:
                # Normal course
                if is_grade_numerical:
                    # GWA computation
                    overall_gwa_num += (u * gnum)
                    overall_gwa_den += u
                    # GPA computation (exclude grade 5)
                    if gnum != 5.0 and gnum != 5:
                        overall_gpa_num += (u * gnum)
                        overall_gpa_den += u
                else:
                    # Non-numerical grade
                    if is_seminar:
                        # Special seminar rules - for now, skip
                        pass

        # Compute Units Earned
        if is_thesis_mp:
            if thesis_mp_final_row_index is not None and idx == thesis_mp_final_row_index and not overall_thesis_mp_ue_processed:
                # This is the thesis/MP final grade row: add exactly 6 units for Units Earned
                overall_units_earned += 6.0
                overall_thesis_mp_ue_processed = True
            # Else: progress enrollment, 0 units
        else:
            # Normal course
            is_completed = False
            if is_grade_numerical:
                is_completed = True
            else:
                if eff_grade_str in ['P', 'S', 'PASS', 'PASSED']:
                    is_completed = True
            
            if is_completed:
                # Don't count retakes multiple times
                norm_code = code_up.replace(' ', '').replace('-', '')
                if norm_code not in seen_passed_courses:
                    overall_units_earned += u
                    seen_passed_courses.add(norm_code)
    # Coerce to int if whole numbers
    def _int_if_whole(x):
        try:
            return int(x) if float(x).is_integer() else x
        except Exception:
            return x
    overall_units_earned = _int_if_whole(overall_units_earned)
    overall_units_enrolled = _int_if_whole(overall_units_enrolled)
    # Overall GPA/GWA: use the sum of included units (excludes X, non-academic, 2/2019-2020)
    overall_gpa = (overall_gpa_num / overall_gpa_den) if overall_gpa_den > 0 else None
    overall_gwa = (overall_gwa_num / overall_gwa_den) if overall_gwa_den > 0 else None
    student_name = f"{_get_first(student or {}, ['LAST_NAME','last_name'])}, {_get_first(student or {}, ['FIRST_NAME','first_name'])} {_get_first(student or {}, ['MID_NAME','middle_name'])}"
    # Degree, major, signatories defaults
    degree_display = _get_degree_display(student or {}) or 'BS Agriculture'
    major_desc = _get_major_desc(student or {})
    major_code = _get_first(student or {}, ['MAJOR','Major','major'])
    if (not major_desc) or (_upper_str(major_desc) == _upper_str(major_code)):
        md = _find_major_description(current_app.config['DB'], major_code)
        if (not md) and legacy_db is not None:
            try:
                md = _find_major_description(legacy_db, major_code)
            except Exception:
                md = ''
        if md:
            major_desc = md
    signatories = _fetch_signatories(current_app.config['DB'])
    if (not signatories) and legacy_db is not None:
        try:
            signatories = _fetch_signatories(legacy_db)
        except Exception:
            signatories = {}
    if not signatories:
        signatories = {'chkname': 'KIT EMMANUEL B. PANISALES', 'chktitle': 'Student Records Evaluator II', 'collegesec': 'SHERRY B. MARASIGAN', 'sectitle': 'College Secretary'}
    # Normalized student display fields
    student_name_display = f"{_get_first(student or {}, ['LAST_NAME'])}, {_get_first(student or {}, ['FIRST_NAME'])} {_get_first(student or {}, ['MID_NAME'])}"
    stud_no_display = _get_first(student or {}, ['STUD_NO','STUDENT_NO','student_number'])
    birthdate_display = _get_first(student or {}, ['BIRTHDATE'])
    adviser_display = _get_first(student or {}, ['ADVISER'])
    specialization_display = _get_first(student or {}, ['SPECIALIZATION','FIELD_SPEC','field_spec'])
    major_display = _get_first(student or {}, ['MAJOR'])
    address_display = _get_first(student or {}, ['HOME_ADD','HOME_ADD_','HOME_ADDRESS','home_address','address'])
    transfer_from_display = _get_first(student or {}, ['TSFROM','tsfrom','transfer_from'])
    return render_template(
        'tcg_view.html',
        is_tcg_view=True,
        student=student,
        student_name=student_name,
        student_no=student_id,
        student_name_display=student_name_display,
        stud_no_display=stud_no_display,
        birthdate_display=birthdate_display,
        adviser_display=adviser_display,
        specialization_display=specialization_display,
        major_display=major_display,
        address_display=address_display,
        transfer_from_display=transfer_from_display,
        grades=rows,
        rows=rows,
        term=term_q,
        custom_remarks=remarks,
        overall_units_earned=overall_units_earned,
        overall_units_enrolled=overall_units_enrolled,
        overall_gpa=overall_gpa,
        overall_gwa=overall_gwa,
        degree_display=degree_display,
        major_desc=major_desc,
        signatories=signatories,
        semester_grades=semester_grades,
        semester_units=semester_units,
        semester_gwa=semester_gwa,
        semester_academic_standing=semester_academic_standing,
        semkey_to_remark=semkey_to_remark,
        semkey_to_activities=semkey_to_activities,
        semkey_to_semstatus={},
        all_semesters_ordered=all_semesters_ordered,
        tcg_table_rows=tcg_table_rows
    )

@main_bp.route('/tcg/view', methods=['GET'])
def tcg_view_by_query():
    student_no = request.args.get('student_no', '').strip()
    if not student_no:
        student_no = request.args.get('student_id', '').strip()
    term = request.args.get('term', '').strip()
    remarks = request.args.get('remarks', '')
    if not student_no:
        return redirect(url_for('main.tcg_generate'))
    return redirect(url_for('main.tcg_view', student_id=student_no, term=term, remarks=remarks))

@students_bp.route('/sap', methods=['GET'])
def sap_input():
    return render_template('sap/input.html')

@students_bp.route('/sap/report', methods=['GET'])
def generate_sap_report():
    from app.models.sap_generator import SAPGenerator
    student_no = request.args.get('student_no', '').strip()
    if not student_no:
        flash("Please provide a student number.", "warning")
        return redirect(url_for('students.sap_input'))
    
    sap_data = SAPGenerator.get_sap_data(student_no)
    if not sap_data:
        flash(f"Student with number {student_no} not found.", "danger")
        return redirect(url_for('students.sap_input'))
    
    student = sap_data['student']
    student_name = f"{student.get('LAST_NAME', '')}, {student.get('FIRST_NAME', '')} {student.get('MID_NAME', '')}".strip()
    if not student_name:
        student_name = f"{student.get('last_name', '')}, {student.get('first_name', '')} {student.get('middle_name', '')}".strip()
    
    course_name = _get_degree_display(student)
    
    # Fetch signatories
    db = current_app.config['DB']
    legacy_db = current_app.config.get('LEGACY_DB')
    signatories = _fetch_sap_signatories(db)
    if not signatories and legacy_db is not None:
        signatories = _fetch_sap_signatories(legacy_db)
    if not signatories:
        signatories = {
            'chkname': 'LEA D. LUNARIA', 
            'chktitle': 'Administrative Assistant II', 
            'collegesec': 'SHERRY B. MARASIGAN', 
            'sectitle': 'College Secretary'
        }
    
    return render_template(
        'sap/view.html',
        student_no=student_no,
        student_name=student_name,
        course_name=course_name,
        rows=sap_data['rows'],
        summary=sap_data['summary'],
        signatories=signatories,
        max=max
    )

@main_bp.route('/tcg/table', methods=['GET'])
def tcg_table():
    db = current_app.config['DB']
    legacy_db = current_app.config.get('LEGACY_DB')
    student_no = request.args.get('student_no','').strip()
    if not student_no:
        student_no = request.args.get('student_id','').strip()
    term_q = request.args.get('term','').strip()
    # Build semester heading similar to printed TCG format
    semester_heading = ''
    if term_q:
        term_display, _, _ = _parse_term_info({'RAW_TERM': term_q})
        try:
            parts = term_display.split('/') if term_display else []
            if len(parts) == 2:
                sem_short, ay = parts[0], parts[1]
                if sem_short == '1':
                    semester_heading = f"FIRST SEMESTER {ay}"
                elif sem_short == '2':
                    semester_heading = f"SECOND SEMESTER {ay}"
                elif sem_short == 'M':
                    semester_heading = f"MIDYEAR {ay}"
        except Exception:
            semester_heading = ''
    if not student_no:
        return redirect(url_for('main.tcg_generate'))
    rows = collect_all_grades(db, legacy_db, student_no)
    if term_q:
        target_term, _, _ = _parse_term_info({'RAW_TERM': term_q})
        rows = [r for r in rows if r.get('term') == target_term]
    def _find_course_doc(d, code):
        names = d.list_collection_names()
        candidates = []
        for nm in names:
            up = nm.strip().lower()
            if up in ['course list', 'courselist', 'courses', 'subjects', 'subjectlist', 'subject list']:
                candidates.append(nm)
        if not candidates and 'Subjects' in names:
            candidates.append('Subjects')
        or_list = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
        for c in candidates:
            try:
                doc = d[c].find_one({'$or': or_list})
                if doc:
                    return doc
            except Exception:
                pass
        return None
    def _find_removal_grade(d, term_raw, code):
        names = d.list_collection_names()
        candidates = []
        for nm in names:
            up = nm.strip().lower()
            if 'remov' in up or 'complet' in up:
                candidates.append(nm)
        or_list = [{'COURSE': code}, {'course_code': code}, {'code': code}, {'C_NO': code}]
        for c in candidates:
            try:
                docs = list(d[c].find({'$or': or_list}))
                for rd in docs:
                    tval = _upper_str(_get_first(rd, ['TERM','term']))
                    if tval == _upper_str(term_q):
                        return _get_first(rd, ['REMOVE_GRD','remove_grd','COMPLETION','completion'])
            except Exception:
                pass
        return ''
    from app.curriculum_data import HK_ACTIVITIES
    all_hk_map = HK_ACTIVITIES.copy()
    try:
        custom_hk = list(db['HK_Activities'].find({}))
        for item in custom_hk:
            code_hk = item.get('code')
            name_hk = item.get('name')
            if code_hk and name_hk:
                all_hk_map[code_hk.upper()] = name_hk
    except Exception:
        pass

    tcg_table_rows = []
    for r in rows:
        code = _upper_str(r.get('course_code'))
        # Enrich HK activities with names just like in the checklist
        activity_name = None
        display_code = code
        if 'HK' in code:
            section_val = _upper_str(_get_first(r, ['SECTION', 'section', 'CLASS_SECTION']))
            hk_code_found = None
            for h_code in sorted(all_hk_map.keys(), key=len, reverse=True):
                if section_val.startswith(h_code):
                    hk_code_found = h_code
                    break
            if not hk_code_found and len(section_val) >= 2:
                hk_code_2 = section_val[:2]
                if hk_code_2 in all_hk_map:
                    hk_code_found = hk_code_2
            
            if hk_code_found:
                activity_name = all_hk_map[hk_code_found]
                display_code = f"{code}-{hk_code_found}"
            else:
                import re
                hk_match = re.search(r'\((.*?)\)', code)
                if hk_match:
                    hk_code = hk_match.group(1).upper()
                    if hk_code in all_hk_map:
                        activity_name = all_hk_map[hk_code]
                        display_code = f"{code}-{hk_code}"
                else:
                    for h_code in all_hk_map.keys():
                        if h_code in code:
                            activity_name = all_hk_map[h_code]
                            display_code = f"{code}-{h_code}"
                            break

        course_doc = _find_course_doc(db, code) or (_find_course_doc(legacy_db, code) if legacy_db is not None else None)
        title_val = _get_first(course_doc or {}, ['C_DESCRIPT','C_Descript','TITLE','title','course_title'])
        if activity_name:
            title_val = activity_name
            
        # Add asterisk to title if SUBJ_TYPE is "X"
        if r.get('subj_type') == 'X':
             title_val = f"*{title_val or ''}"
        units_val = _get_first(course_doc or {}, ['UNITS','units'])
        remove_val = r.get('completion_removal') or _find_removal_grade(db, term_q, code) or (_find_removal_grade(legacy_db, term_q, code) if legacy_db is not None else '')
        tcg_table_rows.append({
            'COURSE': display_code,
            'C_DESCRIPT': title_val,
            'UNITS': units_val,
            'FINAL_GRD': r.get('grade'),
            'REMOVE_GRD': remove_val
        })
    # Fetch signatories
    signatories = _fetch_signatories(db)
    if not signatories and legacy_db is not None:
        signatories = _fetch_signatories(legacy_db)
        
    return render_template('tcg_table.html', student_no=student_no, term=term_q, semester_heading=semester_heading, rows=tcg_table_rows, signatories=signatories)
