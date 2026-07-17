from flask import Flask
from pymongo import MongoClient
import os
from dotenv import load_dotenv
# Support both Bootstrap-Flask (Bootstrap5) and legacy Flask-Bootstrap (Bootstrap)
try:
    from flask_bootstrap import Bootstrap5 as Bootstrap
except ImportError:
    try:
        from flask_bootstrap import Bootstrap as Bootstrap
    except ImportError:
        class Bootstrap:
            def __init__(self, app=None):
                # Fallback no-op if bootstrap package is not installed
                pass

def create_app():
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.config['SECRET_KEY'] = 'your-secret-key'
    
    # Load environment variables from .env if present
    try:
        load_dotenv()
    except Exception:
        pass
    
    # Setup MongoDB
    MONGO_URI = (
        os.environ.get('MONGO_URI')
        or os.environ.get('MONGODB_URI')
        or 'mongodb://127.0.0.1:27017/'
    )
    app.config['MONGO_URI'] = MONGO_URI
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        client.admin.command('ping')
    except Exception as e:
        print(f'MongoDB connection error: {e}')
    
    DB_NAME = os.environ.get('MONGO_DB_NAME', 'college_secretary')
    app.db = client[DB_NAME]
    LEGACY_DB_NAME = os.environ.get('MONGO_LEGACY_DB_NAME', 'college_agriculture_food_science')
    app.config['LEGACY_DB_NAME'] = LEGACY_DB_NAME
    app.config['LEGACY_DB'] = client[LEGACY_DB_NAME]
    
    # Store database and collections in app config for access in routes
    app.config['DB'] = app.db
    app.config['STUDENTS_COLL'] = os.environ.get('MONGO_STUDENTS_COLLECTION', 'Students')
    
    # Register blueprints
    from app.routes import main_bp, students_bp, advisers_bp
    from app.routes_grades import grades_entry_bp
    from app.routes_checklist import checklist_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(advisers_bp)
    app.register_blueprint(grades_entry_bp)
    app.register_blueprint(checklist_bp)
    
    @app.context_processor
    def inject_helpers():
        from datetime import datetime
        return {
            'now': datetime.now(),
            'max': max,
            'min': min
        }
    
    return app
