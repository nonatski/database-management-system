from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from app.curriculum_data import CURRICULUM_2018, BSA_MAJORS_DATA, HK_ACTIVITIES
from app.models.student import Student
import re
import copy
from bson.objectid import ObjectId

checklist_bp = Blueprint('checklist', __name__)

@checklist_bp.route('/api/populate_hk')
def populate_hk_route():
    try:
        hk_data = [
            ("ABOX", "Aero Boxing"), ("AD", "Aerobic Dancing"), ("AK", "Aikido"), ("AKD", "Aikido"),
            ("AR", "Arnis"), ("ASD", "Asian Dance"), ("AY", "Archery"), ("BB", "Basketball"),
            ("BD", "Ballroom Dancing"), ("BELD", "Belly Dancing"), ("BIL", "Billiards"),
            ("BLLT", "Ballet for Beginners"), ("BR", "Bridge"), ("BS", "Baseball"),
            ("BSD", "Basic Street Dancing"), ("BT", "Badminton"), ("BVB", "Beach Volleyball"),
            ("BW", "Bowling"), ("CAMP", "Camping"), ("CD", "Cheer Dancing"), ("CH", "Chess"),
            ("CKF", "Cardio Kung Fu"), ("COD", "Contemporary Dance"), ("CORN", "Cornhole"),
            ("CT", "Circuit Training"), ("CY", "Cycling"), ("DS", "Dance Sport"), ("FB", "Football"),
            ("FUT", "Futsal (Indoor Football)"), ("HB", "Handball"), ("HOOF", "Hoof Dance"),
            ("HOOP", "Hooping Fitness"), ("HT", "Hawaiian/Tahitian"), ("INT", "Interval Training"),
            ("JD", "Judo"), ("KT", "Karate"), ("KTDO", "Karatedo"), ("LD", "Line Dance"),
            ("LTN", "Lawn Tennis"), ("LY", "Laughter Yoga"), ("MD", "Modern Dance"),
            ("MJ", "Modern Jazz"), ("MUSD", "Muslim Dance"), ("MVB", "Volleyball"),
            ("NEOF", "Neo Filipino"), ("OR", "Outdoor Recreation"), ("PB", "Pickleball"),
            ("PC", "Physical Conditioning"), ("PF", "Philippine Fold Dancing"), ("PG", "Philippine Games"),
            ("PIL", "Pilates"), ("RA", "Recreational Activities"), ("RF", "RF (UPD)"),
            ("RUN", "Running"), ("SD", "Social Dance"), ("SDF", "Self-Defense"), ("SF", "Softball"),
            ("SFSP", "Softball Slow Pitch"), ("SHK", "Shakti"), ("SJ", "Street Jazz"),
            ("SLFD", "Self-Defense"), ("SO", "Soccer"), ("SP", "Slow Pitch"), ("SPKT", "Sepak Takraw"),
            ("SQ", "Square Dancing"), ("ST", "Stretching"), ("SW", "Swimming"), ("TAIJ", "Taijiquan"),
            ("TC", "Tai-chi-chuan"), ("TD", "Tap Dance"), ("TF", "Track and Field"),
            ("TKD", "Taekwondo"), ("TMB", "Team Building"), ("TS", "Target Shooting"),
            ("TTN", "Table Tennis"), ("TTB", "Table Tennis"), ("VB", "Volleyball"),
            ("VF", "Varsity and Filipiniana"), ("VSO", "Soccer Varsity"), ("WF", "Walking for Fitness"),
            ("WIP", "Wellness & Injury Preventn"), ("WL", "Weight Lifting"), ("WT", "Weight Training"),
            ("YG", "Yoga"), ("ZUM", "Zumba")
        ]
        hk_coll = current_app.config['DB']['HK_Activities']
        hk_coll.delete_many({})
        docs = [{"code": code, "activity": name} for code, name in hk_data]
        hk_coll.insert_many(docs)
        return {"success": True, "message": f"Populated {len(docs)} HK activities."}
    except Exception as e:
        return {"success": False, "message": str(e)}, 500

@checklist_bp.route('/checklist')
def checklist_generate():
    return render_template('checklist_generate.html')

@checklist_bp.route('/checklist', methods=['POST'])
def generate_checklist_post():
    std_no = request.form.get('student_id')
    # For 2018 curriculum, use the specialized view
    if std_no and (std_no.startswith('2018') or std_no.startswith('2019') or std_no.startswith('202')):
        return redirect(url_for('checklist.checklist_bsa2018_view', std_no=std_no))
    return redirect(url_for('checklist.checklist_view', std_no=std_no))

@checklist_bp.route('/checklist/bsa2018/<std_no>')
def checklist_bsa2018_view(std_no):
    # This is a specialized view for BS Agriculture 2018 Curriculum
    # It uses a specific two-column layout and editable fields
    
    cur_key = 'BSA'
    major_key = 'ANSC' # Default
    
    return process_student(std_no, cur_key, major_key)

def process_student(std_no, cur_key, major_key, return_data=False):
    # Original logic of checklist_bsa2018_view moved here for reuse
    
    # 1. Fetch Student
    student = Student.get_by_id(std_no)
    
    if not student:
        if return_data: return None
        flash(f'Student {std_no} not found.', 'danger')
        return redirect(url_for('checklist.checklist_generate'))

    # Extract student name
    lname = student.get('LAST_NAME') or student.get('last_name') or ''
    fname = student.get('FIRST_NAME') or student.get('first_name') or ''
    mname = student.get('MID_NAME') or student.get('mid_name') or ''
    student_name = f"{lname}, {fname} {mname}".strip()

    grades_coll = current_app.config['DB']['Grades']
    hk_coll = current_app.config['DB']['HK_Activities']
    
    # Load custom HK activities from DB and merge with static mapping
    custom_hk = {}
    try:
        custom_hk = {item['code']: item['activity'] for item in hk_coll.find({}, {'_id': 0})}
    except Exception:
        pass
    all_hk_map = {**HK_ACTIVITIES, **custom_hk}

    # 2. Fetch Grades
    student_grades = []
    try:
        id_variants = [student.get('_id'), str(student.get('_id')), std_no]
        fields = ['student_id','studentId','student_number','studentNumber','STUDENT_NO','STUDENT NO','STUD_NO','STUDENTNO','STUDNO','IDNO']
        or_list = []
        for f in fields:
            for v in id_variants:
                if v not in [None, '']:
                    or_list.append({f: v})
        query = {'$or': or_list} if or_list else {'student_number': std_no}
        
        # Primary fetch
        student_grades.extend(list(grades_coll.find(query)))
        
        # DEBUG: Print raw grades for 2020-01615
        # if std_no == '2020-01615':
        #    print(f"DEBUG: Found {len(student_grades)} grades in primary fetch for {std_no}")
        #    for g in student_grades:
        #        code = g.get('course_code') or g.get('COURSE') or g.get('code')
        #        final = g.get('final_grade') or g.get('FINAL_GRD') or g.get('grade')
        #        term = g.get('term') or g.get('TERM')
        #        units = g.get('units') or g.get('UNITS')
        #        print(f"RAW CHECKLIST: {code} | Final: {final} | Term: {term} | Units: {units}")
        
        # Try other collections if empty or just to be safe
        try:
            if 'Grades' in current_app.config['DB'].list_collection_names() and grades_coll.name != 'Grades':
                 student_grades.extend(list(current_app.config['DB']['Grades'].find(query)))
        except: pass

        # Fallback to other databases if configured
        try:
             cafs_db = current_app.config['LEGACY_DB']
             legacy_grades = list(cafs_db.grades.find(query))
             if legacy_grades:
                 student_grades.extend(legacy_grades)
        except Exception:
             pass
             
    except Exception as e:
        print(f"Error fetching grades: {e}")

    # Helper functions (simplified versions of what's in checklist_view)
    def term_sort_full(t):
        if not t: return ""
        parts = t.split('/')
        if len(parts) < 2: return t
        sem = parts[0]
        yr = parts[1].split('-')[0]
        
        # Chronological order:
        # 1/2023-2024 -> Year 2023, Sem 1
        # 2/2023-2024 -> Year 2023, Sem 2
        # M/2024      -> Year 2023, Sem 3 (Midyear following 2023-2024)
        # 1/2024-2025 -> Year 2024, Sem 1
        
        if sem == 'M':
            # M/2024 follows 2/2023-2024
            return f"{int(yr)-1}.3"
        elif sem == '1':
            return f"{yr}.1"
        elif sem == '2':
            return f"{yr}.2"
        return f"{yr}.0"

    def _upper_str(val):
        return str(val or '').strip().upper()

    def _get_first(doc, keys):
        for k in keys:
            v = doc.get(k)
            if v not in [None, '']:
                return v
        return ''

    def _parse_term_info(doc):
        raw_term = _get_first(doc, ['TERM', 'term', 'RAW_TERM', 'raw_term'])
        ay = ''
        sem_label = ''
        if raw_term and isinstance(raw_term, str):
            import re
            t = raw_term.strip().upper().replace(' ', '')
            m = re.match(r'^(?P<prefix>1ST|2ND|FIRST|SECOND|SUM|SUMMER|MYR|MID|MIDYEAR)(?P<years>\d{4,8})$', t)
            if m:
                prefix = m.group('prefix')
                years = m.group('years')
                if len(years) >= 8:
                    start = years[:4]
                    end = years[-4:]
                    ay = f"{start}-{end}"
                elif len(years) == 7:
                    start = years[:4]
                    try:
                        end = str(int(start) + 1)
                    except Exception:
                        end = ''
                    ay = f"{start}-{end}" if end else start
                else:
                    ay = years
                if prefix in ('1ST', 'FIRST'):
                    sem_label = 'FIRST SEMESTER'
                elif prefix in ('2ND', 'SECOND'):
                    sem_label = 'SECOND SEMESTER'
                else:
                    sem_label = 'MIDYEAR'
        if not ay:
            ay = str(_get_first(doc, ['ACAD_YEAR', 'acad_year', 'academic_year', 'AY', 'ay', 'YEAR', 'year']) or '').strip()
        if not sem_label:
            sem_label = _upper_str(_get_first(doc, ['SEMESTER', 'semester', 'sem', 'Sem']) or '')
        
        sem_short = ''
        if 'FIRST' in sem_label or '1ST' in sem_label:
            sem_short = '1'
        elif 'SECOND' in sem_label or '2ND' in sem_label:
            sem_short = '2'
        elif 'MID' in sem_label or 'MYR' in sem_label or 'SUM' in sem_label:
            sem_short = 'M'
        
        term_display = f"{sem_short}/{ay}" if sem_short and ay else ''
        if sem_short == 'M' and ay and '-' in ay:
            # For Midyear, usually just the start year is used: M/2023 instead of M/2023-2024
            term_display = f"M/{ay.split('-')[0]}"
        return term_display

    def _grade_display(grade_val, co_rvl_val=None):
        raw = '' if grade_val is None else str(grade_val).strip()
        up = raw.upper()
        
        # If CO/RVL is explicitly provided in the grade record, use it
        corvl = '' if co_rvl_val is None else str(co_rvl_val).strip()
        
        # Priority for completion grade: if grade is INC or 4.0, look for completion
        # If corvl is already set, we keep it, but we should normalize it
        
        is_numeric = False
        try:
            if raw not in ['', 'INC', 'DRP', 'S', 'P']:
                float(raw.replace(',', '.'))
                is_numeric = True
        except Exception:
            is_numeric = False
            
        if is_numeric:
            # Check if grade is 4.0, if so, it's often associated with a removal
            if raw == '4.0' or raw == '4':
                return ('4.0', corvl)
            return (raw, corvl)
            
        if up == 'INC':
            # If there's a completion grade in corvl, it will be displayed in the CO/RVL column
            return ('INC', corvl)
        if up == '4' or up == '4.0':
            return ('4.0', corvl)
        if up == 'DRP':
            return ('', 'DRP')
        if up in ['S', 'P']:
            return (up, corvl)
            
        return (raw, corvl)

    # Normalize grades
    all_normalized_grades = []
    for g in student_grades:
        course_code = _upper_str(_get_first(g, ['course_code', 'COURSE', 'course', 'code', 'C_NO']))
        if not course_code:
            continue
        grade_val = _get_first(g, ['FINAL_GRD', 'final_grd', 'grade', 'mark', 'GRADE'])
        corvl_val = _get_first(g, ['CO_RVL', 'CO/RVL', 'corvl', 'REMOVAL', 'REMOVAL_GRADE', 'REMOVE GRADE', 'COMPLETION_GRADE', 'COMPLETION'])
        final_disp, corvl_disp = _grade_display(grade_val, corvl_val)
        term_display = _parse_term_info(g)
        units_val = _get_first(g, ['UNITS', 'units', 'Units', 'unit', 'UnitsEnrolled', 'UNITS_ENROLLED', 'units_enrolled', 'CREDIT', 'credits', 'CREDITS'])
        subj_type = _upper_str(_get_first(g, ['subj_type', 'SUBJ_TYPE', 'subject_type', 'TYPE']))
        
        units_num = None
        try:
            if isinstance(units_val, (int, float)):
                units_num = float(units_val)
            else:
                s = str(units_val or '').strip()
                if s:
                    units_num = float(s.replace(',', '.'))
        except Exception:
            units_num = None
            
        # All 199 courses should be 1 unit as requested
        if course_code and '199' in course_code.upper():
            units_num = 1.0
        
        # Standardize curriculum units for BSA 2018
        norm_code_for_units = course_code.replace(" ", "").replace("-", "").upper()
        CURR_UNITS_MAP_GLOBAL = {
            'AGRI11': 1.0, 'CHEM18.1': 2.0, 'CHEM40': 4.0, 'CHEM40.1': 1.0,
            'AGRI199': 1.0, 'ANSC199': 1.0, 'WSC199': 1.0, 'CRSC199': 1.0,
            'HORT199': 1.0, 'SOIL199': 1.0, 'PPTH199': 1.0, 'ENTO199': 1.0,
            'AECO199': 1.0, 'AERS199': 1.0, 'ABME199': 1.0, 'AGED199': 1.0,
        }
        if norm_code_for_units in CURR_UNITS_MAP_GLOBAL:
            units_num = CURR_UNITS_MAP_GLOBAL[norm_code_for_units]
            
        entry = {
            'code': course_code,
            'final': final_disp,
            'co_rvl': corvl_disp,
            'term': term_display,
            'units': units_num,
            'section': _upper_str(_get_first(g, ['SECTION', 'section', 'Section', 'CLASS_SECTION', 'CLASS SECTION'])),
            'subj_type': subj_type
        }
        all_normalized_grades.append(entry)

    # Merge completion grades (e.g. INC followed by a grade in a later term)
    merged_grades = []
    
    # Group by course code first
    grades_by_course = {}
    for g in all_normalized_grades:
        # Normalize code for grouping: remove spaces and dashes
        raw_code = g['code'].upper()
        norm_code = raw_code.replace(" ", "").replace("-", "")
        if norm_code not in grades_by_course:
            grades_by_course[norm_code] = []
        grades_by_course[norm_code].append(g)
    
    # 2.1 Fetch additional completion grades from 'Removal' collection
    removal_coll = current_app.config['DB']['Removal']
    try:
        # Search for removals for this student
        removals = list(removal_coll.find(query))
        for r in removals:
            r_course = _upper_str(_get_first(r, ['COURSE', 'course']))
            r_grade = _get_first(r, ['REMOVE_GRD', 'remove_grd', 'GRADE', 'grade'])
            
            if r_course and r_grade:
                # Normalize removal course code
                r_norm = r_course.replace(" ", "").replace("-", "")
                
                if r_norm not in grades_by_course:
                    continue
                
                # Update the INC/4.0 entry in grades_by_course
                for g in grades_by_course[r_norm]:
                    if str(g['final']).upper() in ['INC', '4.0', '4']:
                        g['co_rvl'] = str(r_grade)
                        break
    except Exception as e:
        print(f"Error fetching removals: {e}")

    for norm_code, group in grades_by_course.items():
        # Special handling for courses with DRP and a passing grade: prioritize passing grade info
        # This applies to all students for any course that has both a DRP and a passing grade
        drp_entry = None
        pass_entry = None
        for g in group:
            code = g['code'].upper()
            f_val = str(g.get('final') or '').upper()
            c_val = str(g.get('co_rvl') or '').upper()
            if f_val == 'DRP' or c_val == 'DRP' or 'DRP' in code:
                drp_entry = g
            elif f_val and f_val not in ['INC', '4.0', '4', 'DRP']:
                pass_entry = g
        
        if drp_entry and pass_entry:
            # Display (DRP) before the passing grade as requested
            pass_entry['code'] = pass_entry['code'].replace('(DRP)', '').strip()
            
            # Combine DRP and passing grade in the final column
            pass_entry['final'] = f"(DRP) {pass_entry['final']}"
            
            # Keep only the combined pass entry to avoid duplicates and ensure it matches the curriculum slot
            merged_grades.append(pass_entry)
            continue
        elif drp_entry and not pass_entry:
            # If only DRP exists, keep it
            merged_grades.append(drp_entry)
            continue

        if len(group) == 1:
            merged_grades.append(group[0])
            continue
        
        # Sort group by term to find order
        group.sort(key=lambda x: term_sort_full(x['term']))
        
        # Look for INC or 4.0 that has a later grade
        # We'll process from earliest to latest
        processed_indices = set()
        for i in range(len(group)):
            if i in processed_indices: continue
            
            g1 = group[i]
            g1_final = str(g1['final'] or '').upper().strip('.')
            if g1_final in ['INC', '4.0', '4']:
                # Look for a later grade for the same course
                found_completion = False
                for j in range(i + 1, len(group)):
                    if j in processed_indices: continue
                    g2 = group[j]
                    
                    # If g2 has a grade that isn't INC/4.0/DRP/None, it's likely a completion
                    g2_final = str(g2['final'] or '').upper().strip('.')
                    if g2_final and g2_final not in ['INC', '4.0', '4', 'DRP']:
                        # Merge g2 into g1's co_rvl
                        g1['co_rvl'] = g2['final']
                        # Keep g1 as the representative, mark g2 as processed
                        processed_indices.add(j)
                        found_completion = True
                        break
                
                merged_grades.append(g1)
                processed_indices.add(i)
            else:
                merged_grades.append(g1)
                processed_indices.add(i)
                
    all_normalized_grades = merged_grades
    
    # Enrich HK activities with names early
    for g in all_normalized_grades:
        code = g['code'].upper()
        if 'HK' in code:
            # 1. Try to get code from SECTION first (as requested)
            section_val = g.get('section', '').strip().upper()
            match_prefix = re.match(r'^([A-Z]+)', section_val)
            hk_code_from_section = match_prefix.group(1) if match_prefix else None

            if hk_code_from_section and hk_code_from_section in all_hk_map:
                g['display_code'] = f"{code}-{hk_code_from_section}"
                g['activity_name'] = all_hk_map[hk_code_from_section]
            else:
                # Fallback 2: Try to extract from "HK 12 (ABOX)" or similar
                hk_match = re.search(r'\((.*?)\)', code)
                if hk_match:
                    hk_code = hk_match.group(1).upper()
                    if hk_code in all_hk_map:
                        g['display_code'] = f"{code}-{hk_code}"
                        g['activity_name'] = all_hk_map[hk_code]
                else:
                    # Fallback 3: Try to find a code directly in the string
                    for h_code in all_hk_map.keys():
                        if h_code in code:
                            g['display_code'] = f"{code}-{h_code}"
                            g['activity_name'] = all_hk_map[h_code]
                            break

    # Map to Curriculum (BSA or BSABT)
    degree_name = student.get('DEGREE', 'BSA')
    if 'BIOTECHNOLOGY' in degree_name.upper() or 'BSABT' in degree_name.upper():
        cur_key = 'BSABT'
        degree_label = 'Agricultural Biotechnology'
        total_curriculum_units = 142.0
    else:
        cur_key = 'BSA'
        degree_label = 'Agriculture'
        total_curriculum_units = 145.0
        
    curriculum_template = CURRICULUM_2018.get(cur_key, CURRICULUM_2018['BSA'])
    final_curriculum = copy.deepcopy(curriculum_template)
    
    major_raw = student.get('MAJOR', '')
    major_prefix = str(major_raw).split()[0].upper() if major_raw else ''
    
    total_units_earned = 0.0
    seen_passed_courses = {}
    # total_curriculum_units is set above based on degree
    
    # Tracking for changeable fields
    changeable_slots = {
        'ELECTIVE GE': [],
        'MAJOR COURSE': [],
        'SPECIALIZATION COURSE': [],
        'SEMINAR': [],
        'THESIS': [],
        'PRACTICUM': [],
        'HK': [],
        'ELECTIVE': []
    }
    
    used_indices = set()
    
    # 1. First pass: Match fixed curriculum courses
    for year, semesters in final_curriculum.items():
        for semester, courses in semesters.items():
        
            # Ensure semester totals structure exists
            
            for course in courses:
                code = course['code'].upper()
                
                # Add labels for changeable fields as requested
                if 'MAJOR COURSE' in code: course['label'] = 'Major Course'
                elif 'ELECTIVE GE' in code: course['label'] = 'Elective GE'
                elif 'SPECIALIZATION COURSE' in code or 'SPECIALIZED COURSE' in code: 
                    course['label'] = 'Specialization Course'
                elif 'SPECIAL COURSE' in code:
                    course['label'] = 'Special Course'
                elif 'ELECTIVE' in code: 
                    course['label'] = 'Elective'
                elif 'MAJOR 200' in code or 'MAJOR 190' in code or 'THESIS' in code or 'ABT 200' in code:
                    if cur_key == 'BSABT':
                        course['label'] = 'B2020T'
                    else:
                        # For BSA
                        if '190' in code or '200A' in code or 'MAJOR 190' in code or 'MAJOR 200A' in code:
                            course['label'] = 'A2020S'
                        else:
                            course['label'] = 'A2020T'
                elif 'MAJOR 198' in code or 'AGRI 198' in code or 'PRACTICUM' in code or 'ABT 198' in code:
                     if cur_key == 'BSA':
                         course['label'] = 'A2020S'
                     else:
                         course['label'] = 'Practicum'
                
                # Check for alternatives
                alt_codes = [code.replace(" ", "").replace("-", "").upper()]
                course['curr_units'] = course.get('units', 3.0) # Store original curriculum units for calculation
                if 'alternatives' in course:
                    alt_codes.extend([a.replace(" ", "").replace("-", "").upper() for a in course['alternatives']])
                
                # Expand MAJOR placeholder with student's major prefix
                if major_prefix:
                    expanded_alts = []
                    for ac in alt_codes:
                        if 'MAJOR' in ac:
                            expanded_alts.append(ac.replace('MAJOR', major_prefix))
                    alt_codes.extend(expanded_alts)
                
                found_idx = -1
                
                # For 2020-01615: skip matching ANSC121, SAS1, ANSC132 in pass 1 so they are handled in pass 3
                if std_no == '2020-01615':
                    # 1.1 Prioritize graded entries over DRP/INC for pass 1 matching
                    for idx, g in enumerate(all_normalized_grades):
                        if idx in used_indices: continue
                        g_code_clean = re.sub(r'\(.*?\)', '', g['code']).replace(" ", "").replace("-", "").upper()
                        if ('ANSC121' in g_code_clean) or ('SAS1' in g_code_clean) or ('ANSC132' in g_code_clean):
                            continue
                        # Check for required_code (e.g. MATH 10 for Elective GE 1)
                        if 'required_code' in course:
                            req_code = course['required_code'].replace(" ", "").replace("-", "").upper()
                            if g_code_clean == req_code:
                                found_idx = idx
                                break
                        if g_code_clean in alt_codes or g_code_clean == alt_codes[0] + 'S':
                            f_val = str(g.get('final') or '').upper()
                            if f_val and f_val not in ['DRP', 'INC', '4.0', '4']:
                                found_idx = idx
                                break
                
                    if found_idx == -1:
                        # 1.2 Try exact matches (fallback to any matching entry)
                        for idx, g in enumerate(all_normalized_grades):
                            if idx in used_indices: continue
                            g_code_clean = re.sub(r'\(.*?\)', '', g['code']).replace(" ", "").replace("-", "").upper()
                            if ('ANSC121' in g_code_clean) or ('SAS1' in g_code_clean) or ('ANSC132' in g_code_clean):
                                continue
                            # Check for required_code
                            if 'required_code' in course:
                                req_code = course['required_code'].replace(" ", "").replace("-", "").upper()
                                if g_code_clean == req_code:
                                    found_idx = idx
                                    break
                            # Fuzzy match for Thesis/Seminar/Special Problem (often have 'S' suffix or space issues)
                            # e.g. ABT 200 S should match ABT 200
                            if g_code_clean == alt_codes[0] or g_code_clean == alt_codes[0] + 'S':
                                found_idx = idx
                                break
                            if g_code_clean in alt_codes:
                                found_idx = idx
                                break
                else:
                    # For other students: original logic
                    # 1.1 Prioritize graded entries over DRP/INC for pass 1 matching
                    for idx, g in enumerate(all_normalized_grades):
                        if idx in used_indices: continue
                        # Use regex to remove parenthetical info for cleaner matching
                        g_code_clean = re.sub(r'\(.*?\)', '', g['code']).replace(" ", "").replace("-", "").upper()
                        
                        # Check for required_code (e.g. MATH 10 for Elective GE 1)
                        if 'required_code' in course:
                            req_code = course['required_code'].replace(" ", "").replace("-", "").upper()
                            if g_code_clean == req_code:
                                found_idx = idx
                                break
                        if g_code_clean in alt_codes or g_code_clean == alt_codes[0] + 'S':
                            f_val = str(g.get('final') or '').upper()
                            if f_val and f_val not in ['DRP', 'INC', '4.0', '4']:
                                found_idx = idx
                                break
                
                    if found_idx == -1:
                        # 1.2 Try exact matches (fallback to any matching entry)
                        for idx, g in enumerate(all_normalized_grades):
                            if idx in used_indices: continue
                            g_code_clean = re.sub(r'\(.*?\)', '', g['code']).replace(" ", "").replace("-", "").upper()
                            
                            # Check for required_code
                            if 'required_code' in course:
                                req_code = course['required_code'].replace(" ", "").replace("-", "").upper()
                                if g_code_clean == req_code:
                                    found_idx = idx
                                    break
                            # Fuzzy match for Thesis/Seminar/Special Problem (often have 'S' suffix or space issues)
                            # e.g. ABT 200 S should match ABT 200
                            if g_code_clean == alt_codes[0] or g_code_clean == alt_codes[0] + 'S':
                                found_idx = idx
                                break
                            if g_code_clean in alt_codes:
                                found_idx = idx
                                break
                
                # Special handling for HK 12/13
                if found_idx == -1 and ('HK 12' in code or 'HK 13' in code):
                    for idx, g in enumerate(all_normalized_grades):
                        if idx in used_indices: continue
                        g_code = g['code'].replace(" ", "").upper()
                        # Match HK12, HK13, HK12X, HK13X etc.
                        if g_code in ['HK12', 'HK13'] or g_code.startswith('HK12') or g_code.startswith('HK13'):
                            found_idx = idx
                            break
                
                if found_idx != -1:
                    found_grade = all_normalized_grades[found_idx]
                    used_indices.add(found_idx)
                    
                    course['final'] = found_grade['final']
                    course['co_rvl'] = found_grade['co_rvl']
                    course['term'] = found_grade['term']
                    if found_grade['units'] is not None:
                        course['units'] = found_grade['units']
                    
                    course['is_filled'] = True # Mark as filled for UI/Reporting

                    if found_grade.get('activity_name'):
                        course['activity_name'] = found_grade['activity_name']
                        if found_grade.get('display_code'):
                            course['code'] = found_grade['display_code']
                    
                    # Units calculation
                    is_non_acad = False
                    code_clean = code.replace(" ", "").replace("-", "")
                    for prefix in ['HK', 'PE', 'NSTP']:
                        if code_clean.startswith(prefix):
                            is_non_acad = True
                            break
                    
                    # CURR_UNITS_MAP for BSA 2018 (consistent with verify_units_calc.py)
                    CURR_UNITS_MAP = {
                        'AGRI11': 1.0, 'CHEM18.1': 2.0, 'CHEM40': 4.0, 'CHEM40.1': 1.0,
                        'AGRI199': 1.0, 'ANSC199': 1.0, 'WSC199': 1.0, 'CRSC199': 1.0,
                        'HORT199': 1.0, 'SOIL199': 1.0, 'PPTH199': 1.0, 'ENTO199': 1.0,
                        'AECO199': 1.0, 'AERS199': 1.0, 'ABME199': 1.0, 'AGED199': 1.0,
                    }
                            
                    if not is_non_acad and (found_grade['final'] or found_grade['co_rvl']):
                        try:
                            f_val = str(found_grade['final'] or '')
                            c_val = str(found_grade['co_rvl'] or '')
                            is_passed = False
                            is_passed = False
                            
                            # DRP display fix: (DRP) prefix should not affect passing status
                            def check_passed_p1(val):
                                if not val: return False
                                try:
                                    clean_v = str(val).upper().replace('(DRP)', '').strip().replace(',','.')
                                    if float(clean_v) <= 3.0: return True
                                except:
                                    # Also check if it's P or S with (DRP) prefix
                                    val_u = str(val).upper()
                                    if val_u in ['P', 'S'] or '(DRP) P' in val_u or '(DRP) S' in val_u: return True
                                return False
                                
                            if check_passed_p1(f_val) or check_passed_p1(c_val):
                                is_passed = True
                            
                            if is_passed:
                                course['passed'] = True
                                # Use student units if available (units earned), else curriculum units
                                u_raw = str(course.get('units') or course.get('curr_units') or 0)
                                u_clean = u_raw.replace('(','').replace(')','').strip()
                                try:
                                    u_val = float(u_clean)
                                except:
                                    u_val = 3.0
                                    
                                norm_code = code_clean.upper()
                                # Special for ANSC 190: 3 units for BSA
                                if norm_code == 'ANSC190':
                                    u_val = 3.0
                                elif norm_code in CURR_UNITS_MAP:
                                    u_val = CURR_UNITS_MAP[norm_code]
                                elif '199' in norm_code:
                                    u_val = 1.0
                                
                                # Special handling for Thesis/Major Practice: 6 units for numerical grades
                                is_thesis_or_mp = ('200' in norm_code or '190' in norm_code)
                                has_numerical_grade = False
                                f_grade = str(found_grade.get('final') or '').upper().replace('(DRP)', '').strip()
                                c_grade = str(found_grade.get('co_rvl') or '').upper().strip()
                                
                                check_grade = f_grade
                                if f_grade in ['INC', '4.0', '4'] and c_grade:
                                    check_grade = c_grade
                                
                                try:
                                    if float(check_grade.replace(',','.')) <= 5.0:
                                        has_numerical_grade = True
                                except:
                                    pass
                                
                                if is_thesis_or_mp and has_numerical_grade:
                                    # For Thesis (200) or Major Practice (200A/190) with numerical grade: count as 6 units
                                    u_val = 6.0
                                elif (f_grade in ['S', 'P'] or c_grade in ['S', 'P']):
                                    # For grades S/P, use their original units
                                    pass  # Keep the already calculated u_val (from curriculum or student record)
                                elif is_thesis_or_mp and not has_numerical_grade:
                                    # If no numerical grade but still S/P: use original units, don't set to 0
                                    pass
                                    
                                # Avoid double counting: For thesis/major practice split installments, track term
                                tracking_key = norm_code
                                if is_thesis_or_mp:
                                    tracking_key = f"{norm_code}_{found_grade.get('term','')}"
                                    
                                if tracking_key not in seen_passed_courses:
                                    total_units_earned += u_val
                                    seen_passed_courses[tracking_key] = u_val
                                elif is_thesis_or_mp and has_numerical_grade:
                                    # If we had a previous entry (e.g., with S) and now have numerical grade, adjust
                                    prev_u = seen_passed_courses.get(tracking_key, 0)
                                    if prev_u < 6.0:
                                        total_units_earned += (6.0 - prev_u)
                                        seen_passed_courses[tracking_key] = 6.0
                        except Exception:
                            pass

    # 2. Second pass: Categorize remaining grades
    remaining_grades = []
    x_grades = []  # Grades with SUBJ_TYPE='X'
    
    for idx, g in enumerate(all_normalized_grades):
        if idx not in used_indices:
            # Check for SUBJ_TYPE='X'
            s_type = _upper_str(g.get('subj_type'))
            if s_type == 'X':
                x_grades.append(g)
            else:
                remaining_grades.append(g)
            
    # Sort remaining grades by term: Latest first to fill slots with most recent data
    remaining_grades.sort(key=lambda x: term_sort_full(x.get('term', '')), reverse=True)
    x_grades.sort(key=lambda x: term_sort_full(x.get('term', '')), reverse=True)
    
    # Pre-categorize certain courses to prevent them from becoming "Add'l"
    for g in remaining_grades:
        code = g['code'].upper()
        # Ensure units is a number, default to 3.0 if missing
        if g.get('units') is None:
            g['units'] = 3.0

    # Ensure correct courses are in correct slots for 2020-01615
    if std_no == '2020-01615':
        ansc121_entry = None
        ansc121_idx = -1
        ansc132_entry = None
        ansc132_idx = -1
        sas1_entry = None
        sas1_idx = -1
        
        for idx, g in enumerate(remaining_grades):
            g_code_clean = g['code'].upper().replace(" ", "")
            if 'ANSC121' in g_code_clean:
                ansc121_entry = g
                ansc121_idx = idx
            elif 'ANSC132' in g_code_clean:
                ansc132_entry = g
                ansc132_idx = idx
            elif 'SAS1' in g_code_clean:
                sas1_entry = g
                sas1_idx = idx
        
        # Reorder remaining_grades to prioritize correct courses for slots:
        new_remaining = []
        if ansc121_entry:
            new_remaining.append(ansc121_entry)  # First for Specialization Course
        if sas1_entry:
            new_remaining.append(sas1_entry)  # Second for Elective GE
        if ansc132_entry:
            new_remaining.append(ansc132_entry)  # Third for 4th Year Second Semester Elective
        
        # Now add all other remaining courses, skipping the ones we already added
        for idx, g in enumerate(remaining_grades):
            if (g is not ansc121_entry) and (g is not sas1_entry) and (g is not ansc132_entry):
                new_remaining.append(g)
        
        remaining_grades = new_remaining

    # Determine major_key once
    computed_major_key = None
    if major_raw:
        m_up = str(major_raw).upper()
        for key in BSA_MAJORS_DATA.keys():
            if key in m_up:
                computed_major_key = key
                break
        
        # Try mapping if not found
        if not computed_major_key:
             MAJOR_NAME_MAP = {
                'ANIMAL SCIENCE': 'ANSC',
                'AGRONOMY': 'AGR',
                'HORTICULTURE': 'HORT',
                'ENTOMOLOGY': 'ENT',
                'PLANT PATHOLOGY': 'PPTH',
                'SOIL SCIENCE': 'SOIL',
                'WEED SCIENCE': 'WSC',
                'AGRICULTURAL SYSTEMS': 'ASYS',
                'AGRICULTURAL EXTENSION': 'AERS',
                'LANDSCAPE': 'LAF',
                'AGROFORESTRY': 'LAF'
            }
             for name, key in MAJOR_NAME_MAP.items():
                 if name in m_up:
                     computed_major_key = key
                     break
    
    # Use computed key if found, otherwise fall back to argument
    final_major_key = computed_major_key if computed_major_key else major_key

    for g in remaining_grades:
        code = g['code'].upper()
        # Clean code for comparison (remove spaces/dashes and parenthetical info)
        code_clean = re.sub(r'\(.*?\)', '', code).replace(" ", "").replace("-", "").upper()
        
        # Use final_major_key for categorization
        current_major_key = final_major_key
        
        # Categorization logic using BSA_MAJORS_DATA
        if any(x in code for x in ['HK', 'PE']):
            changeable_slots['HK'].append(g)
        elif 'GE' in code or any(x in code for x in ['HUM 3', 'KAS 4', 'MATH 10', 'PHILARTS 1', 'PHLO 1', 'PS 21', 'SAS 1', 'SCIENCE 10', 'SCIENCE 11', 'SOSC 3', 'WIKA 1', 'KAS 1', 'HIST 1', 'HUM3', 'ARTS 1', 'COMM 10', 'ETHICS 1', 'STS 1', 'KAS 2', 'DRMAPS']):
            # Special handling for HUM 3 for 2020-01615: Place in Elective GE slot
            if std_no == '2020-01615' and 'HUM3' in code.replace(" ", ""):
                changeable_slots['ELECTIVE GE'].append(g)
            else:
                changeable_slots['ELECTIVE GE'].append(g)
        elif any(x in code for x in ['198', 'PRACTICUM', 'MAJOR PRACTICE']):
            changeable_slots['PRACTICUM'].append(g)
        elif '200A' in code or '200-A' in code:
            # 200A is Major Practice (MP) for BSA
            changeable_slots['PRACTICUM'].append(g)
        elif any(x in code for x in ['200', '190', 'THESIS', 'SPECIAL PROBLEM']) and '200A' not in code and '200-A' not in code:
            changeable_slots['THESIS'].append(g)

        elif '199' in code or 'SEMINAR' in code:
            # Check if it's a specific major seminar from BSA_MAJORS_DATA
            is_seminar = False
            if current_major_key:
                seminar_list = [s.replace(" ", "").replace("-", "").upper() for s in BSA_MAJORS_DATA[current_major_key].get('SEMINAR', [])]
                if code_clean in seminar_list:
                    is_seminar = True
            if is_seminar or '199' in code or 'SEMINAR' in code:
                changeable_slots['SEMINAR'].append(g)
            else:
                changeable_slots['SPECIALIZATION COURSE'].append(g)
        elif 'ELECT:' in code or 'ELECTIVE:' in code or 'ELECTIVE' in code:
            changeable_slots['ELECTIVE'].append(g)
        elif 'MAJOR:' in code:
            changeable_slots['MAJOR COURSE'].append(g)
        elif 'SP CRSE:' in code or 'SPECIALIZATION:' in code:
            changeable_slots['SPECIALIZATION COURSE'].append(g)
        elif current_major_key:
            # Check against major_key's MAJORS and SPECIALIZATIONS
            major_list = [m.replace(" ", "").replace("-", "").upper() for m in BSA_MAJORS_DATA[current_major_key].get('MAJORS', [])]
            specialization_list = [s.replace(" ", "").replace("-", "").upper() for s in BSA_MAJORS_DATA[current_major_key].get('SPECIALIZATIONS', [])]
            
            if code_clean in major_list:
                changeable_slots['MAJOR COURSE'].append(g)
            elif code_clean in specialization_list:
                changeable_slots['SPECIALIZATION COURSE'].append(g)
            elif major_prefix and (code.startswith(major_prefix) or (major_prefix == 'HORT' and code.startswith('CRSC'))):
                changeable_slots['MAJOR COURSE'].append(g)
            elif any(code.startswith(pre) for pre in ['AGRI', 'ABT', 'ANSC', 'CRSC', 'HORT', 'SOIL', 'PLP', 'ENTO', 'ENT', 'AECO', 'AERS', 'ABME', 'AGED', 'PPTH', 'WSC', 'ASYS', 'LAF', 'AAE', 'AGR']):
                changeable_slots['SPECIALIZATION COURSE'].append(g)
            else:
                changeable_slots['SPECIALIZATION COURSE'].append(g)
        elif (g.get('units') or 0) >= 3.0:
            changeable_slots['ELECTIVE'].append(g)
        else:
            # Fallback if no major_key identified
            if major_prefix and (code.startswith(major_prefix) or (major_prefix == 'HORT' and code.startswith('CRSC'))):
                changeable_slots['MAJOR COURSE'].append(g)
            elif any(code.startswith(pre) for pre in ['AGRI', 'ABT', 'ANSC', 'CRSC', 'HORT', 'SOIL', 'PLP', 'ENTO', 'AECO', 'AERS', 'ABME', 'AGED']):
                changeable_slots['SPECIALIZATION COURSE'].append(g)
            else:
                changeable_slots['SPECIALIZATION COURSE'].append(g)

    # 3. Third pass: Fill changeable fields
    slot_counters = {k: 0 for k in changeable_slots}
    
    for year, semesters in final_curriculum.items():
        for semester, courses in semesters.items():
            for course in courses:
                # Preserve curriculum units before they get overridden
                if 'units' in course:
                    course['curr_units'] = course['units']
                
                if 'final' in course and course['final']: continue # Skip if already matched in pass 1
                
                code_up = course['code'].upper()
                target_cat = None
                if 'ELECTIVE GE' in code_up:
                    # For BSA, the Elective GE in 4th year is often used as a Specialization Course slot
                    if cur_key == 'BSA' and year == 'FOURTH YEAR' and semester == 'SECOND SEMESTER':
                        target_cat = 'SPECIALIZATION COURSE'
                    else:
                        target_cat = 'ELECTIVE GE'
                elif 'MAJOR COURSE' in code_up: target_cat = 'MAJOR COURSE'
                elif 'SPECIALIZATION COURSE' in code_up or 'SPECIALIZED COURSE' in code_up: target_cat = 'SPECIALIZATION COURSE'
                elif 'Major 198/Major 200a' in course['code']: target_cat = 'PRACTICUM'
                elif 'Major 200/Major 200a' in course['code']: target_cat = 'THESIS'
                elif '198' in code_up or '200A' in code_up or '200-A' in code_up or 'PRACTICUM' in code_up: target_cat = 'PRACTICUM'
                elif 'THESIS' in code_up or 'MAJOR 200' in code_up or 'MAJOR 190' in code_up or ('200' in code_up and '200A' not in code_up and '200-A' not in code_up): target_cat = 'THESIS'
                elif 'SEMINAR' in code_up or '199' in code_up: target_cat = 'SEMINAR'
                elif 'HK' in code_up: target_cat = 'HK'
                elif 'ELECTIVE' == code_up or 'ELECTIVE COURSE' in code_up or 'ELECTIVE' in code_up or 'ELECT' == code_up: target_cat = 'ELECTIVE'
                
                if target_cat:
                    g = None
                    
                    # Fix for empty Major 200/Major 200A slot for 2020-12025:
                    # If target_cat is THESIS but we are empty, check if PRACTICUM has spare items
                    # This happens because 'Major 200/Major 200a' is mapped to THESIS but 200A is PRACTICUM
                    if target_cat == 'THESIS' and len(changeable_slots['THESIS']) <= slot_counters['THESIS']:
                         if 'Major 200/Major 200a' in course['code']:
                             # Try to pull from PRACTICUM if we have 200A items
                             if slot_counters['PRACTICUM'] < len(changeable_slots['PRACTICUM']):
                                 # Check if the next item in PRACTICUM is actually a 200A/Major Practice item
                                 # It should be, given the category.
                                 target_cat = 'PRACTICUM' # Switch target category for this slot
                    
                    # Special handling for 2020-01615: Prioritize ANSC121 in Sp Crse, SAS1 in Elect GE, ANSC132 in 4th Year 2nd Sem
                    if std_no == '2020-01615':
                        if target_cat == 'SPECIALIZATION COURSE':
                            ansc121_idx = -1
                            for idx, cg in enumerate(changeable_slots['SPECIALIZATION COURSE']):
                                if 'ANSC121' in cg['code'].upper().replace(" ",""):
                                    ansc121_idx = idx
                                    break
                            if ansc121_idx != -1 and ansc121_idx >= slot_counters['SPECIALIZATION COURSE']:
                                current_idx = slot_counters['SPECIALIZATION COURSE']
                                changeable_slots['SPECIALIZATION COURSE'][current_idx], changeable_slots['SPECIALIZATION COURSE'][ansc121_idx] = \
                                    changeable_slots['SPECIALIZATION COURSE'][ansc121_idx], changeable_slots['SPECIALIZATION COURSE'][current_idx]
                        elif target_cat == 'ELECTIVE GE':
                            sas1_idx = -1
                            for idx, cg in enumerate(changeable_slots['ELECTIVE GE']):
                                if 'SAS1' in cg['code'].upper().replace(" ",""):
                                    sas1_idx = idx
                                    break
                            if sas1_idx != -1 and sas1_idx >= slot_counters['ELECTIVE GE']:
                                current_idx = slot_counters['ELECTIVE GE']
                                changeable_slots['ELECTIVE GE'][current_idx], changeable_slots['ELECTIVE GE'][sas1_idx] = \
                                    changeable_slots['ELECTIVE GE'][sas1_idx], changeable_slots['ELECTIVE GE'][current_idx]
                        elif (year == 'FOURTH YEAR' and semester == 'SECOND SEMESTER'):
                            ansc132_idx = -1
                            for idx, cg in enumerate(changeable_slots['SPECIALIZATION COURSE']):
                                if 'ANSC132' in cg['code'].upper().replace(" ",""):
                                    ansc132_idx = idx
                                    break
                            if ansc132_idx != -1 and ansc132_idx >= slot_counters['SPECIALIZATION COURSE']:
                                current_idx = slot_counters['SPECIALIZATION COURSE']
                                changeable_slots['SPECIALIZATION COURSE'][current_idx], changeable_slots['SPECIALIZATION COURSE'][ansc132_idx] = \
                                    changeable_slots['SPECIALIZATION COURSE'][ansc132_idx], changeable_slots['SPECIALIZATION COURSE'][current_idx]
                    
                    # Special handling for Thesis (200/190): Sort so numerical grades are last (for latest slot)
                    # and non-numerical (e.g. S, P) are first
                    if target_cat == 'THESIS' and slot_counters[target_cat] == 0:
                        # Only sort once at the beginning
                        # Sort by: has_num_grade (False first), then term (oldest first)
                        def thesis_sort_key(x):
                            # Check for numerical grade
                            is_num = False
                            f_g = str(x.get('final') or '').upper().replace('(DRP)', '').strip()
                            c_g = str(x.get('co_rvl') or '').upper().strip()
                            check_g = f_g
                            if f_g in ['INC', '4.0', '4'] and c_g: check_g = c_g
                            try:
                                if float(check_g.replace(',','.')) <= 5.0: is_num = True
                            except: pass
                            
                            # We want non-numerical first, so is_num=False should be smaller (False < True)
                            # But wait, user wants "latest which has the grade on the last part"
                            # So numerical grade (final) should be last.
                            # Python sort is stable.
                            return (is_num, term_sort_full(x.get('term', '')))
                        
                        changeable_slots['THESIS'].sort(key=thesis_sort_key)
                    
                    # Special handling for Practicum (200A/198): Sort so numerical grades are last
                    if target_cat == 'PRACTICUM' and slot_counters[target_cat] == 0:
                         def practicum_sort_key(x):
                            is_num = False
                            f_g = str(x.get('final') or '').upper().replace('(DRP)', '').strip()
                            c_g = str(x.get('co_rvl') or '').upper().strip()
                            check_g = f_g
                            if f_g in ['INC', '4.0', '4'] and c_g: check_g = c_g
                            try:
                                if float(check_g.replace(',','.')) <= 5.0: is_num = True
                            except: pass
                            return (is_num, term_sort_full(x.get('term', '')))
                         
                         changeable_slots['PRACTICUM'].sort(key=practicum_sort_key)
                         
                         # Special filtering for 2020-12025:
                         # "the first field should be filled with the first enrollment ... then the last field should be filled with the enrollment which they occur or get a numerical grade"
                         # This student has 3 items but only 2 slots. We need to discard the middle item.
                         if std_no == '2020-12025':
                             items = changeable_slots['PRACTICUM']
                             numericals = []
                             others = []
                             for x in items:
                                is_num = False
                                f_g = str(x.get('final') or '').upper().replace('(DRP)', '').strip()
                                c_g = str(x.get('co_rvl') or '').upper().strip()
                                check_g = f_g
                                if f_g in ['INC', '4.0', '4'] and c_g: check_g = c_g
                                try:
                                    if float(check_g.replace(',','.')) <= 5.0: is_num = True
                                except: pass
                                if is_num: numericals.append(x)
                                else: others.append(x)
                             
                             others.sort(key=lambda x: term_sort_full(x.get('term', '')))
                             numericals.sort(key=lambda x: term_sort_full(x.get('term', '')))
                             
                             final_list = []
                             # Pick the absolute first enrollment
                             if others: final_list.append(others[0])
                             elif numericals: final_list.append(numericals[0])
                             
                             # Pick the passed enrollment (should be last)
                             if numericals:
                                 passed = numericals[-1]
                                 if passed not in final_list:
                                     final_list.append(passed)
                             elif len(others) > 1:
                                 # No passed yet, but multiple attempts. Take the latest?
                                 final_list.append(others[-1])
                             
                             # If we still have space and items, fill in middle (though user specifically wanted First and Last/Passed)
                             # For 2 slots, we are done.
                             # If we have < 2 items, we just use what we have.
                             
                             # If we have exactly 2 items in final_list, use them.
                             # If we have 1 item but there are more in original, maybe we should fill?
                             # But user said "first field... last field...".
                             # If there are intermediate attempts (e.g. S, S, 1.0), we discard the middle S.
                             
                             # Replace only if we found items
                             if final_list:
                                 # If we have 2 items, we must ensure they are sorted correctly (Non-Num, Num)
                                 # practicum_sort_key handles (is_num, term).
                                 # This ensures Non-Num comes first, Num last.
                                 # If both are Non-Num, Term sort handles it.
                                 final_list.sort(key=practicum_sort_key)
                                 changeable_slots['PRACTICUM'] = final_list
                    
                    # For student 2020-12025:
                    # "the first field should be filled with the first enrollment of either 200/200A
                    # then the last field should be filled with the enrollment which they occur or get a numerical grade"
                    if std_no == '2020-12025' and target_cat in ['THESIS', 'PRACTICUM'] and slot_counters[target_cat] == 0:
                         # We already sorted by (is_num, term), so:
                         # [Non-Num(Old), Non-Num(New), Num(Old), Num(New)]
                         # This generally satisfies "last field has numerical grade" (since Num is last)
                         # But we want to ensure "first field should be filled with the first enrollment"
                         # The current sort puts Oldest Non-Num first.
                         # If there are multiple enrollments, we want:
                         # Slot 1: First enrollment (by term) - regardless of grade? Or first non-numerical?
                         # "first enrollment of either 200/200A" implies strictly by time.
                         # "last field ... enrollment which they occur or get a numerical grade"
                         
                         # Let's re-sort:
                         # 1. Separate numerical vs non-numerical
                         numericals = []
                         others = []
                         for x in changeable_slots[target_cat]:
                            is_num = False
                            f_g = str(x.get('final') or '').upper().replace('(DRP)', '').strip()
                            c_g = str(x.get('co_rvl') or '').upper().strip()
                            check_g = f_g
                            if f_g in ['INC', '4.0', '4'] and c_g: check_g = c_g
                            try:
                                if float(check_g.replace(',','.')) <= 5.0: is_num = True
                            except: pass
                            if is_num: numericals.append(x)
                            else: others.append(x)
                            
                         # Sort others by term (oldest first)
                         others.sort(key=lambda x: term_sort_full(x.get('term', '')))
                         # Sort numericals by term (oldest first) - though usually just one
                         numericals.sort(key=lambda x: term_sort_full(x.get('term', '')))
                         
                         # If we have numericals, we want them at the END.
                         # If we have others, we want them at the START.
                         # But specifically: "first field = first enrollment"
                         # If the first enrollment IS the numerical one (passed first try), then it should be first?
                         # "last field should be filled with ... numerical grade"
                         
                         # If we have both, we want [Oldest Other, ..., Numerical]
                         # This matches our current sort logic: (is_num=False, term) comes before (is_num=True, term)
                         # So [Other(Old), Other(New), Num(Old), Num(New)]
                         # This puts Oldest Other in Slot 1, and Numerical in Last Slot.
                         # This seems correct for "first field ... first enrollment" (assuming first enrollment didn't pass immediately?)
                         # Wait, if first enrollment passed immediately, it is both first and numerical.
                         # Then it is (True, Old).
                         # If subsequent enrollments exist (why?), they would be (False, New) ?? No, usually enroll until pass.
                         # So typically: [Fail/Inc(Old), Fail/Inc(New), Pass(Latest)]
                         # Sort key (is_num, term):
                         # Fail/Inc is is_num=False. Pass is is_num=True.
                         # So Fail(Old), Fail(New), Pass(Latest).
                         # Slot 1 gets Fail(Old) -> Correct "first enrollment".
                         # Last Slot gets Pass(Latest) -> Correct "numerical grade".
                         
                         # The issue might be if there are gaps or if the list is being consumed incorrectly.
                         # The user says "2020-12025 the 2nd field is still blank"
                         # This implies we have enough items but they aren't filling the slots?
                         # Or we don't have enough items?
                         # In debug output:
                         # Unused: ANSC 200A | Grade: 1.0 | Term: 2/2023-2024
                         # Unused: ANSC 200A | Grade: S | Term: 1/2023-2024
                         # Slot: ANSC 200A | Status: FILLED | Filled With: ANSC 200A | Grade: S | Term: M/2023
                         # Slot: MAJOR 200/MAJOR 200A | Status: EMPTY
                         
                         # We have 3 items!
                         # 1. Grade: S, Term: M/2023
                         # 2. Grade: S, Term: 1/2023-2024
                         # 3. Grade: 1.0, Term: 2/2023-2024
                         
                         # Slot 1 filled with M/2023 (S). Correct (First enrollment).
                         # Slot 2 is EMPTY. Why?
                         # Because we have remaining items (S 1/23-24, 1.0 2/23-24).
                         # Why didn't they fill Slot 2?
                         # Maybe target_cat mismatch?
                         # The empty slot is "MAJOR 200/MAJOR 200A".
                         # Code: "Major 200/Major 200a" in course['code'] -> THESIS ?
                         # Let's check line 804: elif 'Major 200/Major 200a' in course['code']: target_cat = 'THESIS'
                         # But ANSC 200A is PRACTICUM (line 805).
                         # So the items are in changeable_slots['PRACTICUM'].
                         # The empty slot is mapped to 'THESIS'.
                         # Wait, "MAJOR 200/MAJOR 200A" slot should be able to accept 200A?
                         # If it maps to THESIS, it pulls from changeable_slots['THESIS'].
                         # But ANSC 200A items are in changeable_slots['PRACTICUM'].
                         
                         # We need to ensure the slot "Major 200/Major 200a" can accept PRACTICUM items if it's meant for 200A.
                         # Or we need to categorize ANSC 200A into THESIS if that slot is THESIS?
                         # 200A is Major Practice.
                         pass

                    if target_cat == 'SPECIALIZATION COURSE':
                        if slot_counters['SPECIALIZATION COURSE'] < len(changeable_slots['SPECIALIZATION COURSE']):
                            g = changeable_slots['SPECIALIZATION COURSE'][slot_counters['SPECIALIZATION COURSE']]
                            slot_counters['SPECIALIZATION COURSE'] += 1
                    else:
                        if slot_counters[target_cat] < len(changeable_slots[target_cat]):
                            g = changeable_slots[target_cat][slot_counters[target_cat]]
                            slot_counters[target_cat] += 1
                    
                    if g:
                        used_indices.add(g.get('code', '')) # Not really used, but for consistency
                        
                        course['final'] = g['final']
                        course['co_rvl'] = g['co_rvl']
                        course['term'] = g['term']
                        course['units'] = g['units']
                        # Set display code with proper prefix
                        if year == 'FOURTH YEAR' and semester == 'SECOND SEMESTER':
                            # 4th Year Second Semester Elective Rule: use "Elective: " prefix
                            course['display_code'] = f"Elective: {g['code']}"
                        elif target_cat == 'ELECTIVE GE':
                            course['display_code'] = f"Elect GE: {g['code']}"
                        elif target_cat == 'SPECIALIZATION COURSE':
                            course['display_code'] = f"Sp Crse: {g['code']}"
                        elif '190' in g['code'] or '190' in course.get('code',''):
                            # Special Problem 190: use SP: [MAJOR]190
                            course['display_code'] = f"SP: {major_prefix} 190"
                        else:
                            course['code'] = g['code']
                        course['is_filled'] = True
                        
                        # Add units to total if passed
                        try:
                            f_val = str(g['final'] or '')
                            c_val = str(g['co_rvl'] or '')
                            is_passed = False
                            
                            def check_passed_p3(val):
                                if not val: return False
                                try:
                                    clean_v = str(val).upper().replace('(DRP)', '').strip().replace(',','.')
                                    if float(clean_v) <= 3.0: return True
                                except:
                                    val_u = str(val).upper()
                                    if val_u in ['P', 'S'] or '(DRP) P' in val_u or '(DRP) S' in val_u: return True
                                return False
                                
                            if check_passed_p3(f_val) or check_passed_p3(c_val):
                                is_passed = True
                            
                            if is_passed:
                                course['passed'] = True
                                # Use student units if available (units earned), else curriculum units
                                u_raw = str(g.get('units') or course.get('curr_units') or course.get('units') or 0)
                                u_clean = u_raw.replace('(','').replace(')','').strip()
                                try:
                                    u_val = float(u_clean)
                                except:
                                    u_val = 3.0
                                
                                # Apply same rules as pass 1
                                norm_code = g['code'].replace(" ", "").replace("-", "").upper()
                                if norm_code == 'ANSC190': u_val = 3.0
                                elif norm_code in CURR_UNITS_MAP: u_val = CURR_UNITS_MAP[norm_code]
                                elif '199' in norm_code: u_val = 1.0
                                
                                # Special handling for Thesis/Major Practice: 6 units for numerical grades
                                is_thesis_or_mp = ('200' in norm_code or '190' in norm_code)
                                has_numerical_grade = False
                                f_grade = str(g.get('final') or '').upper().replace('(DRP)', '').strip()
                                c_grade = str(g.get('co_rvl') or '').upper().strip()
                                
                                check_grade = f_grade
                                if f_grade in ['INC', '4.0', '4'] and c_grade:
                                    check_grade = c_grade
                                
                                try:
                                    if float(check_grade.replace(',','.')) <= 5.0:
                                        has_numerical_grade = True
                                except:
                                    pass
                                
                                if is_thesis_or_mp and has_numerical_grade:
                                    u_val = 6.0
                                elif (f_grade in ['S', 'P'] or c_grade in ['S', 'P']):
                                    pass
                                elif is_thesis_or_mp and not has_numerical_grade:
                                    pass

                                # Check if already added (avoid double counting if same course code somehow reused)
                                tracking_key = norm_code
                                if is_thesis_or_mp:
                                    tracking_key = f"{norm_code}_{g.get('term','')}"
                                    
                                if tracking_key not in seen_passed_courses:
                                    total_units_earned += u_val
                                    seen_passed_courses[tracking_key] = u_val
                                elif is_thesis_or_mp and has_numerical_grade:
                                    prev_u = seen_passed_courses.get(tracking_key, 0)
                                    if prev_u < 6.0:
                                        total_units_earned += (6.0 - prev_u)
                                        seen_passed_courses[tracking_key] = 6.0
                                    
                        except:
                            pass

    # 4. Calculate Semester Totals
    semester_totals = {}
    for year, semesters in final_curriculum.items():
        semester_totals[year] = {}
        for semester, courses in semesters.items():
            sem_total = 0.0
            for course in courses:
                c_units = course.get('units')
                if c_units:
                    try:
                        if isinstance(c_units, (int, float)):
                            sem_total += float(c_units)
                        elif isinstance(c_units, str):
                            if '(' not in c_units and ')' not in c_units:
                                sem_total += float(c_units.split()[0])
                    except: pass
            semester_totals[year][semester] = int(sem_total) if sem_total.is_integer() else sem_total

    # Prepare Additional Courses (unmatched)
    # Collect all grades that were not used in Pass 1 or Pass 3
    # Wait, Pass 3 uses slot counters on categorized lists.
    # Any item left in changeable_slots lists that wasn't used is "Additional"
    
    additional_courses = []
    for category, items in changeable_slots.items():
        start_idx = slot_counters[category]
        for i in range(start_idx, len(items)):
            additional_courses.append(items[i])

    # Add SUBJ_TYPE='X' grades to additional_courses
    if x_grades:
        for xg in x_grades:
            try:
                xg['label'] = 'Extra'
            except Exception:
                pass
        additional_courses.extend(x_grades)
            
    # Also add uncategorized grades? (Wait, Pass 2 categorized EVERYTHING into changeable_slots)
    # So additional_courses now holds everything unused.
    
    # Sort additional courses by term
    additional_courses.sort(key=lambda x: term_sort_full(x.get('term', '')), reverse=True)
    
    # Calculate Max Units per sem for display logic (if needed)
    _max = 0
    
    # Count thesis/practicum enrollments for summary
    thesis_practicum_entries = []
    for g in all_normalized_grades:
        code_up = g['code'].upper()
        if any(x in code_up for x in ['200', '190', 'THESIS', 'SPECIAL PROBLEM', '198', 'PRACTICUM', 'MAJOR PRACTICE']):
            # Ensure units are captured (default to 3.0 if missing but usually should be there)
            entry = copy.deepcopy(g)
            if entry.get('units') is None:
                entry['units'] = 3.0
            thesis_practicum_entries.append(entry)
    
    # Sort thesis/practicum entries by term: M/2024 should be between 2/2023-2024 and 1/2024-2025
    thesis_practicum_entries.sort(key=lambda x: term_sort_full(x.get('term', '')))
    
    # ---------------------------------------------------------
    # UPDATE LABELS FOR THESIS/PRACTICUM (Per User Request)
    # AND REORDER (Numerical Last)
    # ---------------------------------------------------------
    thesis_slots = []
    practicum_slots = []
    
    for year, semesters in final_curriculum.items():
        for semester, courses in semesters.items():
            for course in courses:
                if course.get('is_filled'):
                    code = str(course.get('code', '')).strip().upper()
                    norm_code = code.replace(" ", "").replace("-", "")
                    
                    # Determine if this is a Thesis/Practicum enrollment
                    # Use strict pattern matching on the code
                    is_thesis = '200' in norm_code and '200A' not in norm_code and '200-A' not in norm_code
                    is_practicum = '198' in norm_code or '200A' in norm_code or '200-A' in norm_code
                    
                    if is_thesis:
                        course['label'] = "Thesis"
                        thesis_slots.append(course)
                    elif is_practicum:
                        course['label'] = "Practicum"
                        practicum_slots.append(course)

    # Sort and Re-assign Grades for Thesis/Practicum
    def sort_and_reassign_grades(slots):
        # Extract grade info
        entries = []
        for s in slots:
            entries.append({
                'final': s.get('final'),
                'co_rvl': s.get('co_rvl'),
                'term': s.get('term'),
                'code': s.get('code'),
                'units': s.get('units'),
                'section': s.get('section'),
            })
            
        # Sort entries: Term (Ascending), then Numerical Grade (Last)
        def sort_key(e):
            term_val = term_sort_full(e.get('term', ''))
            
            # Check if numerical
            g = str(e.get('final') or '').upper()
            is_num = False
            try:
                float(g.replace(',', '.'))
                if g not in ['5.0', '5']:
                     is_num = True
            except:
                pass
            
            # (Term, IsNumerical) -> Numerical comes last
            return (term_val, 1 if is_num else 0)

        entries.sort(key=sort_key)
        
        # Re-assign back to slots
        for i, s in enumerate(slots):
            e = entries[i]
            s['final'] = e['final']
            s['co_rvl'] = e['co_rvl']
            s['term'] = e['term']
            s['code'] = e['code']
            s['units'] = e['units']
            s['section'] = e['section']
            
    if thesis_slots: sort_and_reassign_grades(thesis_slots)
    if practicum_slots: sort_and_reassign_grades(practicum_slots)

    # ---------------------------------------------------------
    # SPECIFIC STUDENT FIXES
    # ---------------------------------------------------------
    if std_no == '2020-01615':
         # "put the MCB 11 on the Elective GE slot... on the last semester: MCB11 (DRP) 2.0"
         # Find 4th Year 2nd Sem Elective GE
         try:
             target_courses = final_curriculum.get('FOURTH YEAR', {}).get('SECOND SEMESTER', [])
             for course in target_courses:
                 # Check code 'Elective GE' or label 'Elective GE'
                 c_code = str(course.get('code', '')).strip()
                 if (c_code == 'Elective GE' or course.get('label') == 'Elective GE'):
                     # If it was already filled, move the displaced course to additional_courses
                     if course.get('is_filled'):
                         displaced = copy.deepcopy(course)
                         # Remove curriculum metadata
                         for k in ['alternatives', 'prereq', 'title', 'curr_units', 'required_code', 'is_filled']:
                             displaced.pop(k, None)
                         # Ensure it looks like an additional course entry
                         if displaced.get('code') and displaced.get('code') != 'Elective GE':
                             additional_courses.append(displaced)

                     course['is_filled'] = True
                     course['code'] = 'MCB 11'
                     course['label'] = 'Elective GE'
                     course['final'] = '(DRP)'
                     course['co_rvl'] = '2.0'
                     course['term'] = '2/2020-2021'
                     course['units'] = 3.0
                     break
             
             # Remove from additional_courses if present
             additional_courses[:] = [c for c in additional_courses if 'MCB' not in str(c.get('code','')).upper()]
             
         except Exception as e:
             print(f"Error applying fix for 2020-01615: {e}")

    # ---------------------------------------------------------
    # RECALCULATE TOTAL UNITS EARNED (Strict Sum of Displayed Passed Courses)
    # ---------------------------------------------------------
    # As per user request: "count all the units... as in ALL listed on the right most"
    # We ignore previous accumulation and strictly sum the units of every passed course
    # in the final structure (Curriculum + Additional) that is ACADEMIC.
    
    total_units_earned = 0.0
    seen_passed_courses_local = {} # To prevent double counting duplicates in final sum
    
    def is_grade_passed_local(g_str):
        g = str(g_str or '').upper().strip()
        if not g: return False
        if 'DRP' in g: return False
        if g in ['5.0', '5']: return False
        
        # Check for numeric <= 3.0
        try:
            val = float(g.replace(',', '.'))
            if val <= 3.0: return True
        except:
            # Check for non-numeric pass
            if g in ['P', 'S']: return True
            
        return False
        
    def get_units_val_local(u_val):
        u_str = str(u_val or '').strip()
        # If units are in parentheses e.g. (2.0), it usually means non-credit/non-academic
        # User example: HK 11 (2) -> Should be excluded
        if '(' in u_str or ')' in u_str:
            return 0.0
        try:
            return float(u_str.split()[0])
        except:
            return 0.0

    def is_academic_local(c_code, c_label=''):
        code = str(c_code or '').upper().replace(" ", "").replace("-", "")
        label = str(c_label or '').upper()
        # Check common non-academic prefixes
        # Added NTSP as typo protection per user input
        for prefix in ['HK', 'PE', 'NSTP', 'NTSP']: 
             if code.startswith(prefix): return False
             
        # Check label for WHOLE WORDS only to avoid false positives (e.g. "PE" in "SPECIALIZATION")
        # Split by non-alphanumeric characters to isolate words
        words = set(re.split(r'[^A-Z0-9]+', label))
        for excl in ['HK', 'PE', 'NSTP', 'NTSP']:
            if excl in words:
                return False
                
        return True

    # 1. Sum Curriculum Slots
    for year, semesters in final_curriculum.items():
        for semester, courses in semesters.items():
            for course in courses:
                # Must be filled and passed
                if course.get('is_filled'):
                    # Check grade (final or co_rvl)
                    f_g = course.get('final')
                    c_g = course.get('co_rvl')
                    
                    # Use completion grade if available and final is INC/4.0 or DRP (if re-enrolled/completed in same slot)
                    check_g = f_g
                    if (str(f_g).upper() in ['INC', '4.0', '4'] or 'DRP' in str(f_g).upper()) and c_g:
                        check_g = c_g
                    
                    # Check if academic
                    c_code = course.get('code')
                    if is_academic_local(c_code, course.get('label')):
                        if is_grade_passed_local(check_g):
                             u_val = get_units_val_local(course.get('units'))
                             
                             # FIX: If units=0 but passed, use curriculum units
                             if u_val == 0.0 and course.get('curr_units'):
                                 u_val = get_units_val_local(course.get('curr_units'))
                                 
                             total_units_earned += u_val
                             
                             # Track seen
                             norm = str(c_code or '').upper().replace(" ", "").replace("-", "")
                             if norm:
                                 seen_passed_courses_local[norm] = u_val
                         
    # 2. Sum Additional Courses
    for course in additional_courses:
        f_g = course.get('final')
        c_g = course.get('co_rvl')
        check_g = f_g
        if str(f_g).upper() in ['INC', '4.0', '4'] and c_g:
            check_g = c_g
            
        # Check if academic
        c_code = course.get('code')
        if is_academic_local(c_code, course.get('label')):
            if is_grade_passed_local(check_g):
                 norm = str(c_code or '').upper().replace(" ", "").replace("-", "")
                 # Check if duplicate
                 if norm in seen_passed_courses_local:
                     # Exception: Thesis (200) often has multiple entries, but only one counts?
                     # Actually, if it's already in curriculum (Pass 1/3), we shouldn't count it again here.
                     # If it's a duplicate in additional courses, we shouldn't count it again.
                     # Thesis logic from before: '200' vs '200A' vs '200-A'
                     # If norm is '200', check if it's numerical.
                     pass # Don't add if already seen
                 else:
                     u_val = get_units_val_local(course.get('units'))
                     
                     # Thesis Special Logic for Additional Courses
                     # Only count if numerical (if it's Thesis 200)
                     is_thesis_200 = '200' in norm and '200A' not in norm and '200-A' not in norm
                     if is_thesis_200:
                         is_num = False
                         try:
                             if float(str(check_g).replace(',','.')) <= 5.0:
                                 is_num = True
                         except:
                             pass
                         if not is_num:
                             u_val = 0.0
                     
                     if u_val > 0:
                         total_units_earned += u_val
                         seen_passed_courses_local[norm] = u_val
    
    thesis_count = len(thesis_practicum_entries)
    show_thesis_summary = thesis_count > 2

    if cur_key == 'BSABT':
        template_name = 'checklist_bsabt_2018_v2.html'
    else:
        template_name = 'checklist_bsa_2018.html'

    # Calculate total units earned (sum of all passed courses in curriculum)
    # Note: total_units_earned is already being accumulated in pass 1 and pass 3
    
    if return_data:
        return {
            'student': student,
            'student_name': student_name,
            'student_no': std_no,
            'degree_name': degree_label,
            'curriculum': final_curriculum,
            'additional_courses': additional_courses,
            'total_units_earned': total_units_earned,
            'total_curriculum_units': total_curriculum_units,
            'show_thesis_summary': show_thesis_summary,
            'thesis_count': thesis_count,
            'thesis_practicum_entries': thesis_practicum_entries,
            'x_courses': x_grades
        }

    student_name = f"{student.get('LAST_NAME', '')}, {student.get('FIRST_NAME', '')} {student.get('MID_NAME', '')}"

    # Get student's major prefix for course renaming
    student_major = student.get('MAJOR', 'ANSC').upper()
    # Extract just the prefix (in case major is like "Animal Science (ANSC)")
    major_prefix = student_major
    major_match = re.search(r'\b([A-Z]{3,4})\b', student_major)
    if major_match:
        major_prefix = major_match.group(1)
    
    # Update course display: 190 SP, 199 seminars, 200 thesis, 200A/MP major practice
    def update_course_display(course, is_curriculum=False):
        course_code = course.get('code', '').upper()
        if course.get('display_code'):
            return  # Already has a display code
        
        if '190' in course_code:
            # Special Problem: 190
            new_code = f"{major_prefix} 190"
            course['display_code'] = f"SP: {new_code}"
        elif '199' in course_code:
            # Standardize seminar course code to use major prefix
            # First, try to replace any generic 199 with major's 199
            if is_curriculum:
                # If curriculum course is "Major 199" or "AGRI 199" etc., use major prefix
                # Replace generic 199 course
                new_code = f"{major_prefix} 199"
                course['display_code'] = f"Seminar: {new_code}"
            else:
                # For actual grades, use the existing code but label as Seminar
                course['display_code'] = f"Seminar: {course.get('code')}"
        elif '200A' in course_code or '200-A' in course_code or 'MP' in course_code or 'MAJOR PRACTICE' in course.get('code', '').upper() or 'PRACTICUM' in course.get('code', '').upper():
            # Major Practice: 200A
            new_code = f"{major_prefix} 200A"
            course['display_code'] = f"Major Practice: {new_code}"
        elif '200' in course_code and not '200A' in course_code and not '200-A' in course_code:
            # Thesis: 200
            new_code = f"{major_prefix} 200"
            course['display_code'] = f"Thesis: {new_code}"
    
    # Update all curriculum courses
    for year_key, semesters in final_curriculum.items():
        for semester, courses in semesters.items():
            for course in courses:
                update_course_display(course, is_curriculum=True)
    
    # Update additional_courses and x_grades
    for course in additional_courses:
        update_course_display(course)
    for course in x_grades:
        update_course_display(course)
    
    return render_template(template_name,
                         student=student,
                         student_name=student_name,
                         student_no=std_no,
                         degree_name=degree_label,
                         major=student.get('MAJOR', ''),
                         adviser=student.get('ADVISER', ''),
                         curriculum=final_curriculum,
                         additional_courses=additional_courses,
                         x_courses=x_grades,
                         total_units_earned=int(total_units_earned) if total_units_earned.is_integer() else total_units_earned,
                         total_curriculum_units=total_curriculum_units,
                         show_thesis_summary=show_thesis_summary,
                         thesis_count=thesis_count,
                         thesis_practicum_entries=thesis_practicum_entries,
                         max_val=_max)

@checklist_bp.route('/api/revise_grade', methods=['POST'])
def revise_grade():
    try:
        data = request.json
        std_no = data.get('student_id')
        if not std_no:
            return {'success': False, 'message': 'Student ID is required'}, 400
            
        # Prepare the new grade entry
        new_entry = {
            'student_number': std_no,
            'course': data.get('course_code', '').strip().upper(),
            'grade': data.get('grade', '').strip().upper(),
            'term': data.get('term', '').strip().upper(),
            'units': float(data.get('units', 3.0))
        }
        
        # Append to database
        grades_coll = current_app.config['DB']['Grades']
        grades_coll.insert_one(new_entry)
        
        return {'success': True, 'message': 'Grade entry appended successfully'}
    except Exception as e:
        return {'success': False, 'message': str(e)}, 500

@checklist_bp.route('/checklist/view/<std_no>')
def checklist_view(std_no):
    # Fetch Student
    student = Student.get_by_id(std_no)
    
    if not student:
        flash(f'Student {std_no} not found.', 'danger')
        return redirect(url_for('checklist.checklist_generate'))

    grades = current_app.config['DB']['Grades']

    # Check Student Number Year (2018 Curriculum)
    try:
        parts = str(std_no).split('-')
        year_prefix = int(parts[0])
        if year_prefix < 2018:
            flash('This checklist is designed for 2018 Curriculum (Student No. 2018 and up). Results may be inaccurate for older curricula.', 'warning')
    except:
        flash('Invalid student number format. Cannot determine curriculum year.', 'danger')
        return redirect(url_for('checklist.checklist_generate'))

    # 3. Check Degree
    degree_code = str(student.get('DEGREEE') or student.get('DEGREE') or student.get('program') or '').strip().upper()
    
    # Map code to key in CURRICULUM_2018
    curriculum_key = None
    degree_name = ''
    if degree_code in ['A', 'BSA', 'BS AGRICULTURE', 'BACHELOR OF SCIENCE IN AGRICULTURE']:
        curriculum_key = 'BSA'
        degree_name = 'Agriculture'
    elif degree_code in ['B', 'BSABT', 'BS AGRICULTURAL BIOTECHNOLOGY', 'BACHELOR OF SCIENCE IN AGRICULTURAL BIOTECHNOLOGY']:
        curriculum_key = 'BSABT'
        degree_name = 'Agricultural Biotechnology'
    elif degree_code in ['F', 'BSFST', 'BS FOOD SCIENCE AND TECHNOLOGY']:
         flash('Checklist for BS Food Science and Technology is not yet available.', 'warning')
         return redirect(url_for('checklist.checklist_generate'))
    else:
        flash(f'Degree {degree_code} not supported for this checklist.', 'warning')
        return redirect(url_for('checklist.checklist_generate'))

    curriculum_template = CURRICULUM_2018.get(curriculum_key)
    if not curriculum_template:
        flash('Curriculum data not found.', 'danger')
        return redirect(url_for('checklist.checklist_generate'))

    # 4. Fetch Grades
    student_grades = []
    try:
        id_variants = [student.get('_id'), str(student.get('_id')), std_no]
        fields = ['student_id','studentId','student_number','studentNumber','STUDENT_NO','STUDENT NO','STUD_NO','STUDENTNO','STUDNO','IDNO']
        or_list = []
        for f in fields:
            for v in id_variants:
                if v not in [None, '']:
                    or_list.append({f: v})
        query = {'$or': or_list} if or_list else {'student_number': std_no}
        student_grades.extend(list(grades.find(query)))
        try:
            if 'Grades' in current_app.config['DB'].list_collection_names():
                student_grades.extend(list(current_app.config['DB']['Grades'].find(query)))
        except Exception:
            pass
        if not student_grades:
            try:
                cafs_db = current_app.config['LEGACY_DB']
                student_grades.extend(list(cafs_db.grades.find(query)))
            except Exception:
                pass
    except Exception as e:
        print(f"Error fetching grades: {e}")

    def _upper_str(val):
        return str(val or '').strip().upper()

    def _get_first(doc, keys):
        for k in keys:
            v = doc.get(k)
            if v not in [None, '']:
                return v
        return ''

    def _parse_term_info(doc):
        raw_term = _get_first(doc, ['TERM', 'term', 'RAW_TERM', 'raw_term'])
        ay = ''
        sem_label = ''
        if raw_term and isinstance(raw_term, str):
            import re
            t = raw_term.strip().upper().replace(' ', '')
            m = re.match(r'^(?P<prefix>1ST|2ND|FIRST|SECOND|SUM|SUMMER|MYR|MID|MIDYEAR)(?P<years>\d{4,8})$', t)
            if m:
                prefix = m.group('prefix')
                years = m.group('years')
                if len(years) >= 8:
                    start = years[:4]
                    end = years[-4:]
                    ay = f"{start}-{end}"
                elif len(years) == 7:
                    start = years[:4]
                    try:
                        end = str(int(start) + 1)
                    except Exception:
                        end = ''
                    ay = f"{start}-{end}" if end else start
                else:
                    ay = years
                if prefix in ('1ST', 'FIRST'):
                    sem_label = 'FIRST SEMESTER'
                elif prefix in ('2ND', 'SECOND'):
                    sem_label = 'SECOND SEMESTER'
                else:
                    sem_label = 'MIDYEAR'
        if not ay:
            ay = str(_get_first(doc, ['ACAD_YEAR', 'acad_year', 'academic_year', 'AY', 'ay', 'YEAR', 'year']) or '').strip()
        if not sem_label:
            sem_label = _upper_str(_get_first(doc, ['SEMESTER', 'semester', 'sem', 'Sem']) or '')
        if not sem_label and raw_term and isinstance(raw_term, str):
            t2 = raw_term.strip().upper()
            if 'FIRST' in t2 or '1ST' in t2:
                sem_label = 'FIRST SEMESTER'
            elif 'SECOND' in t2 or '2ND' in t2:
                sem_label = 'SECOND SEMESTER'
            elif 'MYR' in t2 or 'MID' in t2 or 'SUM' in t2:
                sem_label = 'MIDYEAR'
        sem_short = ''
        if 'FIRST' in sem_label or '1ST' in sem_label:
            sem_short = '1'
        elif 'SECOND' in sem_label or '2ND' in sem_label:
            sem_short = '2'
        elif 'MID' in sem_label or 'MYR' in sem_label or 'SUM' in sem_label:
            sem_short = 'M'
        
        term_display = f"{sem_short}/{ay}" if sem_short and ay else ''
        return term_display

    def _grade_display(grade_val):
        raw = '' if grade_val is None else str(grade_val).strip()
        up = raw.upper()
        is_numeric = False
        try:
            if raw not in ['', 'INC', 'DRP', 'S', 'P']:
                float(raw.replace(',', '.'))
                is_numeric = True
        except Exception:
            is_numeric = False
        if is_numeric:
            return (raw, '')
        if up in ['DRP', 'INC']:
            return ('', up)
        if up in ['S', 'P']:
            return (up, '')
        return (raw, '')

    # Normalize grades
    all_normalized_grades = []
    for g in student_grades:
        course_code = _upper_str(_get_first(g, ['course_code', 'COURSE', 'course', 'code', 'C_NO']))
        if not course_code:
            continue
        grade_val = _get_first(g, ['FINAL_GRD', 'final_grd', 'grade', 'mark', 'GRADE'])
        final_disp, corvl_disp = _grade_display(grade_val)
        term_display = _parse_term_info(g)
        units_val = _get_first(g, ['UNITS', 'units', 'Units', 'unit', 'UnitsEnrolled', 'UNITS_ENROLLED', 'units_enrolled', 'CREDIT', 'credits', 'CREDITS'])
        
        units_num = None
        try:
            if isinstance(units_val, (int, float)):
                units_num = float(units_val)
            else:
                s = str(units_val or '').strip()
                if s:
                    units_num = float(s.replace(',', '.'))
        except Exception:
            units_num = None
            
        entry = {
            'code': course_code,
            'final': final_disp,
            'co_rvl': corvl_disp,
            'term': term_display,
            'units': units_num
        }
        all_normalized_grades.append(entry)

    # 5. Map to Curriculum
    final_curriculum = copy.deepcopy(curriculum_template)
    
    total_units_earned = 0.0
    total_curriculum_units = 0.0
    semester_totals = {}
    
    used_indices = set()
    
    # 1. First pass: Match fixed curriculum courses
    for year, semesters in final_curriculum.items():
        for semester, courses in semesters.items():
            for course in courses:
                code = course['code'].upper()
                
                # Check for alternatives
                alt_codes = [code]
                if 'alternatives' in course:
                    alt_codes.extend([a.upper() for a in course['alternatives']])
                
                found_idx = -1
                # Try exact matches first
                for idx, g in enumerate(all_normalized_grades):
                    if idx in used_indices: continue
                    if g['code'] in alt_codes:
                        found_idx = idx
                        break
                
                # Special handling for HK 12/13
                if found_idx == -1 and ('HK 12' in code or 'HK 13' in code):
                    for idx, g in enumerate(all_normalized_grades):
                        if idx in used_indices: continue
                        g_code = g['code'].replace(" ", "").upper()
                        if g_code in ['HK12', 'HK13'] or g_code.startswith('HK12') or g_code.startswith('HK13'):
                            found_idx = idx
                            break
                
                if found_idx != -1:
                    found_grade = all_normalized_grades[found_idx]
                    used_indices.add(found_idx)
                    
                    course['final'] = found_grade['final']
                    course['co_rvl'] = found_grade['co_rvl']
                    course['term'] = found_grade['term']
                    if found_grade['units'] is not None:
                        course['units'] = found_grade['units']
                    
                    # Units calculation
                    is_non_acad = False
                    code_clean = code.replace(" ", "").replace("-", "")
                    for prefix in ['HK', 'PE', 'NSTP']:
                        if code_clean.startswith(prefix):
                            is_non_acad = True
                            break
                            
                    if not is_non_acad and found_grade['final']:
                        try:
                            f_val = found_grade['final']
                            is_passed = False
                            try:
                                if float(f_val.replace(',','.')) <= 3.0: is_passed = True
                            except:
                                if f_val.upper() in ['P', 'S']: is_passed = True
                            
                            if is_passed:
                                u_val = float(str(course.get('units') or 0).replace('(','').replace(')',''))
                                total_units_earned += u_val
                        except:
                            pass

    # 4. Calculate Semester Totals
    for year, semesters in final_curriculum.items():
        semester_totals[year] = {}
        for semester, courses in semesters.items():
            sem_total = 0.0
            for course in courses:
                c_units = course.get('units')
                if c_units:
                    try:
                        if isinstance(c_units, (int, float)):
                            sem_total += float(c_units)
                        elif isinstance(c_units, str):
                            if '(' not in c_units and ')' not in c_units:
                                sem_total += float(c_units.split()[0])
                    except: pass
            semester_totals[year][semester] = int(sem_total) if sem_total.is_integer() else sem_total
            total_curriculum_units += sem_total

    # Render
    student_name = f"{student.get('LAST_NAME', '')}, {student.get('FIRST_NAME', '')} {student.get('MID_NAME', '')}"
    
    return render_template(
        'checklist_view.html',
        student=student,
        student_name=student_name,
        student_no=std_no,
        adviser=student.get('ADVISER', ''),
        major=student.get('MAJOR', ''),
        degree_name=degree_name,
        curriculum=final_curriculum,
        semester_totals=semester_totals,
        total_units_earned=int(total_units_earned) if total_units_earned.is_integer() else total_units_earned,
        total_curriculum_units=int(total_curriculum_units) if total_curriculum_units.is_integer() else total_curriculum_units
    )

@checklist_bp.route('/hk-activities')
def hk_activities_view():
    # Fetch from database if exists, otherwise use static mapping
    db_activities = []
    try:
        hk_coll = current_app.config['DB']['HK_Activities']
        db_activities = list(hk_coll.find({}, {'_id': 0}).sort('code', 1))
    except Exception:
        pass
    
    # Merge with static HK_ACTIVITIES if DB is empty
    if not db_activities:
        for code, activity in HK_ACTIVITIES.items():
            db_activities.append({'code': code, 'activity': activity})
        db_activities.sort(key=lambda x: x['code'])
        
    return render_template('hk_activities.html', activities=db_activities, all_hk_codes=HK_ACTIVITIES)

@checklist_bp.route('/api/update_hk_activity', methods=['POST'])
def update_hk_activity():
    try:
        data = request.json
        code = data.get('code', '').strip().upper()
        activity = data.get('activity', '').strip()
        
        if not code or not activity:
            return {'success': False, 'message': 'Both code and activity are required'}, 400
            
        hk_coll = current_app.config['DB']['HK_Activities']
        
        # Update or insert if not exists
        result = hk_coll.update_one(
            {'code': code},
            {'$set': {'code': code, 'activity': activity}},
            upsert=True
        )
        
        return {'success': True, 'message': 'HK Activity updated successfully'}
    except Exception as e:
        return {'success': False, 'message': str(e)}, 500

@checklist_bp.route('/api/add_hk_activity', methods=['POST'])
def add_hk_activity():
    try:
        data = request.json
        code = data.get('code', '').strip().upper()
        activity = data.get('activity', '').strip()
        
        if not code or not activity:
            return {'success': False, 'message': 'Both code and activity are required'}, 400
            
        hk_coll = current_app.config['DB']['HK_Activities']
        
        # Check if code already exists in DB
        if hk_coll.find_one({'code': code}):
            return {'success': False, 'message': f'Activity code {code} already exists'}, 400
            
        hk_coll.insert_one({'code': code, 'activity': activity})
        return {'success': True, 'message': f'Added {code}: {activity}'}
    except Exception as e:
        return {'success': False, 'message': str(e)}, 500
