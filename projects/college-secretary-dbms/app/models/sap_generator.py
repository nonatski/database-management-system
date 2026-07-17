from app.models.database import students, grades, legacy_students, legacy_grades, courses, course_list, db as primary_db, legacy_db
from flask import current_app
import re

class SAPGenerator:
    @staticmethod
    def _upper_str(val):
        return str(val or '').strip().upper()

    @staticmethod
    def _get_first(doc, fields):
        for f in fields:
            if f in doc and doc[f] not in [None, '']:
                return doc[f]
        return None

    @staticmethod
    def _is_passed_grade(grade_val):
        if grade_val is None: return False
        raw = str(grade_val).strip().upper()
        try:
            f = float(raw.replace(',', '.'))
            return f <= 3.0
        except Exception:
            return raw in ['P', 'PASS', 'PASSED', 'S', 'SATISFACTORY']

    @staticmethod
    def _is_failed_grade(grade_val):
        if grade_val is None: return False
        raw = str(grade_val).strip().upper()
        try:
            f = float(raw.replace(',', '.'))
            return f > 3.0 and f <= 5.0
        except Exception:
            return raw in ['F', 'FAIL', 'FAILED', 'U', 'UNSATISFACTORY']

    @staticmethod
    def _is_inc_drp_4(grade_val):
        if grade_val is None: return False
        raw = str(grade_val).strip().upper()
        return raw in ['INC', 'DRP', '4.0', '4']

    @staticmethod
    def _parse_term_info(doc):
        term_val = str(SAPGenerator._get_first(doc, ['TERM', 'term', 'GRAD_TERM', 'grad_term', 'RAW_TERM', 'raw_term']) or '').strip().upper()
        if not term_val: return None, 0, 0
        
        # Typical formats: "1ST 2021-2022", "2ND 2021-2022", "SUMMER 2021-2022", "1ST19711972"
        sem_order = 0
        if '1ST' in term_val or 'FIRST' in term_val: sem_order = 1
        elif '2ND' in term_val or 'SECOND' in term_val: sem_order = 2
        elif 'SUMMER' in term_val or 'MIDYEAR' in term_val or 'MYR' in term_val or 'MID' in term_val: sem_order = 3
        
        # Try to find year
        match = re.search(r'(\d{4})', term_val)
        year = int(match.group(1)) if match else 0
        
        # Format display label
        sem_name = "1ST" if sem_order == 1 else "2ND" if sem_order == 2 else "MIDYEAR" if sem_order == 3 else "UNKNOWN"
        if year > 0:
            display_label = f"{sem_name} {year}-{year+1}"
        else:
            display_label = term_val
            
        return display_label, year, sem_order

    @staticmethod
    def get_student(student_no):
        fields = ['STUDENT_NO', 'student_number', 'STUD_NO', 'STUDENT NO', 'STUDENTNO', 'IDNO']
        or_list = [{f: student_no} for f in fields]
        student = students.find_one({'$or': or_list})
        if not student and legacy_students is not None:
            student = legacy_students.find_one({'$or': or_list})
        return student

    @staticmethod
    def get_sap_data(student_no):
        student = SAPGenerator.get_student(student_no)
        if not student:
            return None

        # Fetch all grades from all possible collections
        query = {'$or': [{'STUDENT_NO': student_no}, {'student_number': student_no}]}
        student_grades = []
        
        # Check all collections in primary and legacy db for grades
        for d in [primary_db, legacy_db]:
            if d is None: continue
            for coll_name in d.list_collection_names():
                if 'grade' in coll_name.lower():
                    student_grades.extend(list(d[coll_name].find(query)))

        # Fetch activities/remarks for "Previous action & by whom"
        activities = {}
        for d in [primary_db, legacy_db]:
            if d is None: continue
            for coll_name in d.list_collection_names():
                low = coll_name.lower()
                if ('remark' in low) or ('activity' in low) or ('sem' in low and ('status' in low or 'remark' in low or 'activity' in low)):
                    docs = list(d[coll_name].find(query))
                    for rd in docs:
                        term_label, year, order = SAPGenerator._parse_term_info(rd)
                        if not term_label: continue
                        
                        action = SAPGenerator._get_first(rd, ['DESCRIPT', 'descript', 'DESCRIPTION', 'description', 'ACTION', 'action'])
                        by_whom = SAPGenerator._get_first(rd, ['BY_WHOM', 'by_whom', 'SIGNATORY', 'signatory', 'EVALUATOR', 'evaluator'])
                        
                        if action:
                            key = (year, order, term_label)
                            val = action
                            if by_whom:
                                val += f" by {by_whom}"
                            
                            if key not in activities:
                                activities[key] = []
                            activities[key].append(val)

        # Group by semester
        semesters = {}
        for g in student_grades:
            term_label, year, order = SAPGenerator._parse_term_info(g)
            if not term_label: continue
            
            # Normalize term label for grouping
            key = (year, order, term_label)
            if key not in semesters:
                semesters[key] = []
            semesters[key].append(g)

        # Merge activity keys into semesters if they don't exist
        for k in activities:
            if k not in semesters:
                semesters[k] = []

        # Process each semester
        sap_rows = []
        total_units_earned = 0.0
        
        if not semesters:
            return {
                'student': student,
                'rows': [],
                'summary': {
                    'residency': 0,
                    'total_earned': 0,
                    'total_required': 143,
                    'total_remaining': 143
                }
            }

        sorted_keys = sorted(semesters.keys())
        # Fill in gaps between semesters
        all_keys = []
        if sorted_keys:
            first_key = sorted_keys[0]
            last_key = sorted_keys[-1]
            
            curr_year, curr_order = first_key[0], first_key[1]
            if curr_year > 0:
                while (curr_year, curr_order) <= (last_key[0], last_key[1]):
                    found = False
                    for k in sorted_keys:
                        if k[0] == curr_year and k[1] == curr_order:
                            all_keys.append(k)
                            found = True
                            break
                    
                    if not found:
                        sem_name = "1ST" if curr_order == 1 else "2ND" if curr_order == 2 else "MIDYEAR"
                        term_label = f"{sem_name} {curr_year}-{curr_year+1}"
                        all_keys.append((curr_year, curr_order, term_label, True))
                    
                    curr_order += 1
                    if curr_order > 3:
                        curr_order = 1
                        curr_year += 1
            else:
                all_keys = sorted_keys

        for key in all_keys:
            term_remarks = "; ".join(activities.get(key[:3], []))
            
            if len(key) == 4 and key[3]: # Not Enrolled gap
                sap_rows.append({
                    'term': key[2],
                    'units_enrolled': 0,
                    'units_earned': 0,
                    'units_failed': 0,
                    'fail_percent': 0,
                    'standing': "Not Enrolled",
                    'inc_drp_4': 0,
                    'remarks': term_remarks
                })
                continue

            year, order, term_label = key
            grads = semesters[key]
            
            units_enrolled = 0.0
            units_earned = 0.0
            units_failed = 0.0
            units_inc_drp_4 = 0.0
            
            for g in grads:
                u_val = SAPGenerator._get_first(g, ['UNITS', 'units', 'Units', 'CREDIT', 'credits'])
                if u_val in [None, '', 0, '0', 0.0]:
                    code = SAPGenerator._upper_str(SAPGenerator._get_first(g, ['COURSE', 'course', 'course_code']))
                    course_doc = courses.find_one({'course_code': code})
                    if not course_doc:
                        course_doc = course_list.find_one({'COURSE': code})
                    
                    if course_doc:
                        u_val = SAPGenerator._get_first(course_doc, ['UNITS', 'units'])
                
                try:
                    u = float(str(u_val).replace(',', '.')) if u_val else 0.0
                except:
                    u = 0.0
                
                grade = SAPGenerator._get_first(g, ['FINAL_GRD', 'final_grd', 'grade', 'mark', 'GRADE'])
                subj_type = SAPGenerator._upper_str(SAPGenerator._get_first(g, ['SUBJ_TYPE', 'subj_type', 'TYPE', 'type']))
                code = SAPGenerator._upper_str(SAPGenerator._get_first(g, ['COURSE', 'course', 'course_code']))
                
                units_enrolled += u
                if SAPGenerator._is_passed_grade(grade):
                    # Enrolled subjects with SUBJ_TYPE "X" should not be counted in units earned
                    # Non-academic subjects (HK, PE, NSTP) also not counted in units earned
                    is_non_academic = False
                    code_clean = code.replace(" ", "").replace("-", "")
                    for prefix in ['HK', 'PE', 'NSTP']:
                        if code_clean.startswith(prefix):
                            is_non_academic = True
                            break
                    
                    if subj_type != 'X' and not is_non_academic:
                        units_earned += u
                elif SAPGenerator._is_failed_grade(grade):
                    units_failed += u
                elif SAPGenerator._is_inc_drp_4(grade):
                    units_inc_drp_4 += u
            
            denom = units_earned + units_failed
            fail_percent = (units_failed / denom * 100) if denom > 0 else 0.0
            
            # UPLB Academic Standing Logic
            standing = "Good"
            if fail_percent > 75:
                standing = "P.D."
            elif fail_percent >= 50:
                standing = "Probation"
            elif fail_percent >= 25:
                standing = "Warning"
            
            sap_rows.append({
                'term': term_label,
                'units_enrolled': units_enrolled,
                'units_earned': units_earned,
                'units_failed': units_failed,
                'fail_percent': fail_percent,
                'standing': standing,
                'inc_drp_4': units_inc_drp_4,
                'remarks': term_remarks
            })
            total_units_earned += units_earned

        # Summary data
        # Residency: (Count of 1st and 2nd semesters) / 2.0
        # Midyear (order 3) is not counted
        reg_sems = [k for k in semesters.keys() if k[0] > 0 and k[1] in [1, 2]]
        residency = float(len(reg_sems)) / 2.0
        
        # Total units by Degree
        degree = SAPGenerator._upper_str(SAPGenerator._get_first(student, ['DEGREE', 'DEGREEE', 'program', 'course']))
        if 'BSA' in degree and 'ABT' not in degree:
            total_required = 145.0
        elif 'BSABT' in degree or 'AGRICULTURAL BIOTECHNOLOGY' in degree:
            total_required = 142.0
        elif 'BSFST' in degree or 'FOOD SCIENCE' in degree:
            total_required = 143.0
        else:
            total_required = 143.0 # Default fallback
        
        return {
            'student': student,
            'rows': sap_rows,
            'summary': {
                'residency': residency,
                'total_earned': total_units_earned,
                'total_required': total_required,
                'total_remaining': max(0, total_required - total_units_earned)
            }
        }
