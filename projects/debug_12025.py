from pymongo import MongoClient

def debug():
    client = MongoClient('mongodb://localhost:27017/')
    db = client['college_secretary']
    
    std_no = '2020-12025'
    print(f"\n--- Student: {std_no} ---")
    
    query = {'$or': [{'STUDENT_NO': std_no}, {'student_number': std_no}]}
    
    collections = ['Grades', 'grades', 'UE_200', 'Removal', 'tcg']
    
    total_earned = 0
    
    for coll_name in collections:
        if coll_name in db.list_collection_names():
            docs = list(db[coll_name].find(query))
            if docs:
                print(f"[{coll_name} Documents] {len(docs)} found")
                for doc in docs:
                    course = doc.get('COURSE') or doc.get('course_code') or doc.get('course') or doc.get('C_NO')
                    grade = doc.get('FINAL_GRD') or doc.get('grade') or doc.get('REMOVE_GRD') or doc.get('GRADE')
                    units = doc.get('UNITS') or doc.get('units')
                    term = doc.get('TERM') or doc.get('term')
                    
                    print(f"  - {course}: {grade} (Units: {units}, Term: {term})")
                    
                    # Rough count of units for passing grades
                    try:
                        if grade:
                            g_up = str(grade).upper()
                            is_passed = False
                            try:
                                if float(str(grade).replace(',','.')) <= 3.0: is_passed = True
                            except:
                                if g_up in ['S', 'P']: is_passed = True
                            
                            if is_passed:
                                u_val = 0
                                try:
                                    u_val = float(str(units))
                                except:
                                    u_val = 3.0 # Default
                                total_earned += u_val
                    except:
                        pass

    print(f"\nRough Total Units Earned: {total_earned}")

if __name__ == '__main__':
    debug()
