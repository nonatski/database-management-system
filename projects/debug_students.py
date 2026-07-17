
from pymongo import MongoClient
import os

def debug():
    client = MongoClient('mongodb://localhost:27017/')
    db = client['college_secretary']
    
    student_nos = ['2020-01615', '2020-12025', '2020-65786']
    
    for std_no in student_nos:
        if std_no != '2020-01615': continue
        print(f"\n--- Student: {std_no} ---")
        
        query = {'$or': [{'STUDENT_NO': std_no}, {'student_number': std_no}]}
        
        # Check Grades
        grades = list(db['Grades'].find(query))
        for g in grades:
            if 'SAS' in str(g) or 'HUM' in str(g):
                print(f"[Grades] {g.get('COURSE') or g.get('course_code')}: {g.get('FINAL_GRD') or g.get('grade')} ({g.get('TERM') or g.get('term')})")

if __name__ == "__main__":
    debug()
