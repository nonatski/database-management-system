
from app import create_app
import re

app = create_app()

def debug_student(std_no):
    grades_coll = app.db['Grades']
    id_variants = [std_no]
    fields = ['student_id','studentId','student_number','studentNumber','STUDENT_NO','STUDENT NO','STUD_NO','STUDENTNO','STUDNO','IDNO']
    or_list = []
    for f in fields:
        for v in id_variants:
            or_list.append({f: v})
    query = {'$or': or_list}
    
    grades = list(grades_coll.find(query))
    print(f"--- All Grades for {std_no} ---")
    for g in grades:
        code = g.get('COURSE') or g.get('course_code') or g.get('course') or g.get('code') or g.get('C_NO')
        grade = g.get('FINAL_GRD') or g.get('final_grd') or g.get('grade') or g.get('mark') or g.get('GRADE')
        term = g.get('TERM') or g.get('term') or g.get('RAW_TERM') or g.get('raw_term')
        print(f"Code: {code}, Grade: {grade}, Term: {term}")

if __name__ == "__main__":
    debug_student('2020-01615')
