from app.models.database import students, legacy_students
from bson.objectid import ObjectId
import random
from datetime import datetime, timedelta

class StudentGenerator:
    """
    Module for generating students by major with realistic data
    """
    
    # Common first names for realistic student generation
    FIRST_NAMES = [
        'Maria', 'Juan', 'Ana', 'Jose', 'Carmen', 'Antonio', 'Rosa', 'Francisco',
        'Teresa', 'Manuel', 'Josefa', 'Ramon', 'Isabel', 'Miguel', 'Dolores',
        'Carlos', 'Luz', 'Jorge', 'Mercedes', 'Pedro', 'Consuelo', 'Ricardo',
        'Angel', 'Rafael', 'Martha', 'Eduardo', 'Gloria', 'Alberto', 'Sofia',
        'Fernando', 'Andrea', 'Roberto', 'Patricia', 'Daniel', 'Laura', 'Enrique',
        'Monica', 'Javier', 'Veronica', 'Arturo', 'Alejandra', 'Oscar', 'Claudia',
        'Armando', 'Gabriela', 'Raul', 'Adriana', 'Sergio', 'Natalia', 'Victor'
    ]
    
    # Common last names for realistic student generation
    LAST_NAMES = [
        'Santos', 'Reyes', 'Cruz', 'Bautista', 'Ocampo', 'Garcia', 'Ramos',
        'Mendoza', 'Torres', 'Flores', 'Villanueva', 'Delos Santos', 'Castillo',
        'Navarro', 'Rodriguez', 'Fernandez', 'Gonzales', 'Perez', 'Lopez',
        'Martinez', 'Sanchez', 'Rivera', 'Diaz', 'Gomez', 'Romero', 'Hernandez',
        'Aquino', 'Morales', 'Castro', 'De Leon', 'Salazar', 'Vargas', 'Alvarez',
        'Jimenez', 'Ortega', 'Silva', 'Medina', 'Chavez', 'Valdez', 'Rivas'
    ]
    
    # Available majors from the database
    AVAILABLE_MAJORS = ['AECO', 'AERS', 'AGR', 'ANBIO', 'ANSC', 'ASYS', 'CROPBIO', 
                       'CRPTBIO', 'ENT', 'FOODBIO', 'HORT', 'LAF', 'PPTH', 'SOIL', 'WEEDS']
    
    # Program codes mapping
    PROGRAM_CODES = {
        'A': 'BS Agriculture',
        'F': 'BS Food Technology',
        'B': 'BS Agricultural Biotechnology'
    }
    
    @staticmethod
    def generate_students_by_major(major, count=10, year_range=(2015, 2024)):
        """
        Generate students for a specific major
        
        Args:
            major (str): The major code (e.g., 'ANSC', 'AGR')
            count (int): Number of students to generate
            year_range (tuple): Range of years for student numbers
            
        Returns:
            list: List of generated student documents
        """
        if major not in StudentGenerator.AVAILABLE_MAJORS:
            raise ValueError(f"Invalid major. Available majors: {StudentGenerator.AVAILABLE_MAJORS}")
        
        generated_students = []
        
        for i in range(count):
            student = StudentGenerator._generate_single_student(major, year_range)
            generated_students.append(student)
        
        return generated_students
    
    @staticmethod
    def _generate_single_student(major, year_range):
        """Generate a single student document"""
        # Generate random student number (YYYY-XXXXX format)
        year = random.randint(year_range[0], year_range[1])
        sequence = random.randint(10000, 99999)
        student_no = f"{year}-{sequence}"
        
        # Generate random name
        first_name = random.choice(StudentGenerator.FIRST_NAMES)
        last_name = random.choice(StudentGenerator.LAST_NAMES)
        middle_name = random.choice(StudentGenerator.FIRST_NAMES)[0]  # Single letter middle name
        
        # Random program code (A, F, or B)
        program_code = random.choice(['A', 'F', 'B'])
        
        # Random year level (1-5)
        year_level = random.randint(1, 5)
        
        # Random gender
        sex = random.choice(['M', 'F'])
        
        student_data = {
            'STUDENT_NO': student_no,
            'LAST_NAME': last_name,
            'FIRST_NAME': first_name,
            'MID_NAME': middle_name,
            'SEX': sex,
            'DEGREEE': program_code,
            'DEGREE': program_code,
            'MAJOR': major,
            'CURRIC': f'BSA{year - 2000}',  # Simplified curriculum code
            'STATUS': 'S',  # Active student
            'YEAR_LEVEL': year_level,
            'program': StudentGenerator.PROGRAM_CODES.get(program_code, 'BS Agriculture'),
            'year_level': year_level,
            'student_number': student_no,
            'last_name': last_name,
            'first_name': first_name,
            'middle_name': middle_name,
            'created_at': datetime.now(),
            'updated_at': datetime.now()
        }
        
        # Add optional fields with some probability
        if random.random() > 0.3:  # 70% chance
            student_data['HOME_ADD'] = f"{random.randint(100, 9999)} Some Street, Some City, Laguna"
        
        if random.random() > 0.5:  # 50% chance
            student_data['REGION'] = 'IV-A'
        
        if random.random() > 0.4:  # 60% chance
            birth_year = year - random.randint(18, 25)
            birth_date = f"{random.randint(1, 28)}/{random.randint(1, 12)}/{birth_year}"
            student_data['BIRTHDATE'] = birth_date
        
        if random.random() > 0.2:  # 80% chance
            student_data['CITIZENSHP'] = 'FILIPINO'
        
        return student_data
    
    @staticmethod
    def save_students_to_database(students_list, collection='primary'):
        """
        Save generated students to the database
        
        Args:
            students_list (list): List of student documents
            collection (str): 'primary' for main collection, 'legacy' for legacy
            
        Returns:
            list: List of inserted IDs
        """
        target_collection = students if collection == 'primary' else legacy_students
        
        inserted_ids = []
        for student in students_list:
            # Check if student number already exists
            existing = target_collection.find_one({
                '$or': [
                    {'STUDENT_NO': student['STUDENT_NO']},
                    {'student_number': student['STUDENT_NO']}
                ]
            })
            
            if not existing:
                result = target_collection.insert_one(student)
                inserted_ids.append(result.inserted_id)
        
        return inserted_ids
    
    @staticmethod
    def get_students_by_major(major, limit=100, collection='primary'):
        """
        Get existing students by major from database
        
        Args:
            major (str): Major code to filter by
            limit (int): Maximum number of students to return
            collection (str): 'primary' or 'legacy'
            
        Returns:
            list: List of student documents
        """
        target_collection = students if collection == 'primary' else legacy_students
        
        return list(target_collection.find({
            'MAJOR': major
        }).limit(limit))
    
    @staticmethod
    def count_students_by_major(major):
        """Count students in a specific major"""
        if major not in StudentGenerator.AVAILABLE_MAJORS:
            raise ValueError(f"Invalid major. Available majors: {StudentGenerator.AVAILABLE_MAJORS}")
        
        # Count from both collections - use 'MAJOR' field for primary (contains major codes)
        count_primary = students.count_documents({"MAJOR": major})
        count_legacy = legacy_students.count_documents({"MAJOR": major})
        
        return count_primary + count_legacy

    @staticmethod
    def get_students_by_major(major):
        """Get all students for a specific major from both collections"""
        if major not in StudentGenerator.AVAILABLE_MAJORS:
            raise ValueError(f"Invalid major. Available majors: {StudentGenerator.AVAILABLE_MAJORS}")
        
        # Get students from both collections - use 'MAJOR' field for primary (contains major codes)
        primary_students = list(students.find({"MAJOR": major}))
        legacy_students_list = list(legacy_students.find({"MAJOR": major}))
        
        # Combine both lists
        all_students = primary_students + legacy_students_list
        
        return all_students
    
    @staticmethod
    def get_all_majors_with_counts():
        """
        Get all majors with student counts
        
        Returns:
            dict: Dictionary with major codes as keys and counts as values
        """
        pipeline = [
            {'$match': {'MAJOR': {'$exists': True, '$ne': None}}},
            {'$group': {'_id': '$MAJOR', 'count': {'$sum': 1}}}
        ]
        
        results = students.aggregate(pipeline)
        major_counts = {result['_id']: result['count'] for result in results}
        
        # Include legacy students
        legacy_results = legacy_students.aggregate(pipeline)
        for result in legacy_results:
            major = result['_id']
            if major in major_counts:
                major_counts[major] += result['count']
            else:
                major_counts[major] = result['count']
        
        return major_counts