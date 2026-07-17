from flask import Blueprint, render_template, request, flash, redirect, url_for, current_app, jsonify
from bson import ObjectId
from datetime import datetime

grades_entry_bp = Blueprint('grades_entry', __name__)

@grades_entry_bp.route('/grades/search_student', methods=['GET'])
def search_student():
    db = current_app.config['DB']
    legacy_db = current_app.config.get('LEGACY_DB')
    student_no = request.args.get('student_no', '').strip()
    
    if not student_no:
        return jsonify({'success': False, 'message': 'Student number is required'})

    # Handle student number without hyphens if provided
    # If student_no is e.g. 202412345, try to format it as 2024-12345
    formatted_no = student_no
    if len(student_no) >= 5 and '-' not in student_no:
        formatted_no = f"{student_no[:4]}-{student_no[4:]}"

    from app.models.student import Student
    student = Student.get_by_id(formatted_no) or Student.get_by_id(student_no)
    
    if student:
        # Get transaction history (recent grades added via this module)
        history_query = {'$or': [{'STUDENT_NO': student_no}, {'STUDENT_NO': formatted_no}]}
        history = list(db.grades.find(history_query).sort('inserted_at', -1).limit(10))
        
        # Format history for JSON
        formatted_history = []
        for h in history:
            formatted_history.append({
                'course_code': h.get('course_code', ''),
                'grade': h.get('grade', ''),
                'completion_removal': h.get('completion_removal', ''),
                'term': h.get('term', ''),
                'inserted_at': h.get('inserted_at', '').strftime('%Y-%m-%d %H:%M') if h.get('inserted_at') else ''
            })

        return jsonify({
            'success': True,
            'student': {
                'student_no': student.get('STUDENT_NO') or student.get('student_number'),
                'name': f"{student.get('LAST_NAME', student.get('last_name', ''))}, {student.get('FIRST_NAME', student.get('first_name', ''))} {student.get('MID_NAME', student.get('middle_name', ''))}".strip(),
                'degree': student.get('DEGREE') or student.get('DEGREEE') or student.get('program', ''),
                'major': student.get('MAJOR', ''),
                'email': student.get('email') or student.get('EMAIL') or student.get('E-MAIL') or '',
                'contact_number': student.get('contact_number') or student.get('CONTACT_NUMBER') or student.get('TEL_NO') or student.get('MOBILE') or ''
            },
            'history': formatted_history
        })
    
    return jsonify({'success': False, 'message': 'Student not found'})

@grades_entry_bp.route('/grades/entry', methods=['GET', 'POST'])
def entry():
    db = current_app.config['DB']
    
    if request.method == 'POST':
        student_no_raw = request.form.get('student_no', '').strip()
        # Handle student number formatting
        student_no = student_no_raw
        if len(student_no_raw) >= 5 and '-' not in student_no_raw:
             student_no = f"{student_no_raw[:4]}-{student_no_raw[4:]}"

        course_code = request.form.get('course_code', '').strip().upper()
        grade = request.form.get('grade', '').strip()
        completion_grade = request.form.get('completion_grade', '').strip()
        units = request.form.get('units', '').strip()
        term = request.form.get('term', '').strip() # Not forcing upper here, user might type "Second Trimester..."
        remarks = request.form.get('remarks', '').strip()
        
        if not all([student_no, course_code, term]):
            flash('Student Number, Course Code, and Term are required.', 'danger')
        else:
            try:
                # Prepare grade record
                # Extract AY and Semester from term if possible (e.g. 1/2023-2024)
                ay = ''
                semester = ''
                if '/' in term:
                    parts = term.split('/')
                    sem_part = parts[0].strip().upper()
                    ay = parts[1].strip()
                    if sem_part == '1':
                        semester = 'FIRST SEMESTER'
                    elif sem_part == '2':
                        semester = 'SECOND SEMESTER'
                    elif sem_part in ['M', 'MID', 'MIDYEAR']:
                        semester = 'MIDYEAR'
                
                grade_record = {
                    'STUDENT_NO': student_no,
                    'course_code': course_code,
                    'grade': grade,
                    'completion_removal': completion_grade,
                    'units': units,
                    'term': term,
                    'AY': ay,
                    'SEMESTER': semester,
                    'remarks': remarks,
                    'inserted_at': datetime.now()
                }
                
                # Append to 'grades' collection
                db.grades.insert_one(grade_record)
                flash(f'Grade for {course_code} successfully added for student {student_no}.', 'success')
                return redirect(url_for('grades_entry.entry'))
                
            except Exception as e:
                flash(f'Error inserting grade: {str(e)}', 'danger')
    
    return render_template('grades/entry.html')
