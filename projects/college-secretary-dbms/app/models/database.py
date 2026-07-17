from pymongo import MongoClient
import os
from dotenv import load_dotenv

try:
    load_dotenv()
except Exception:
    pass

# MongoDB connection
MONGO_URI = (
    os.environ.get('MONGO_URI')
    or os.environ.get('MONGODB_URI')
    or 'mongodb://127.0.0.1:27017/'
)
DB_NAME = os.environ.get('MONGO_DB_NAME', 'college_secretary')
client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
try:
    client.admin.command('ping')
except Exception as e:
    print(f'MongoDB connection error (models): {e}')
db = client[DB_NAME]

# Collections - use Students collection as requested
students = db['Students']
grades = db['grades']
courses = db['courses']
course_list = db['Course List']
faculty = db['faculty']
LEGACY_DB_NAME = os.environ.get('MONGO_LEGACY_DB_NAME', 'college_agriculture_food_science')
legacy_db = client[LEGACY_DB_NAME]
legacy_students = legacy_db['Students']
legacy_grades = legacy_db['grades']
legacy_Grades = legacy_db['Grades']
