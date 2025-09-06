import os
import json
from pathlib import Path
import sys
from dotenv import load_dotenv
from supabase import create_client, Client

# Add parent directory to path to import app modules
sys.path.append(str(Path(__file__).resolve().parent.parent))
from app.utils import setup_logging

# Set up logger
logger = setup_logging("seed_supabase")

# Load environment variables
load_dotenv()

# Get Supabase credentials
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    logger.error("Supabase credentials not found in environment variables")
    print("Error: Supabase credentials not found. Please set SUPABASE_URL and SUPABASE_KEY in .env file.")
    sys.exit(1)

# Initialize Supabase client
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Define paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# Define table schemas
TABLE_SCHEMAS = {
    "faculty": """
    CREATE TABLE IF NOT EXISTS faculty (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        department TEXT NOT NULL,
        designation TEXT NOT NULL,
        preferences JSONB,
        home_distance FLOAT,
        max_courses_per_day INTEGER,
        specializations JSONB
    );
    """,
    
    "students": """
    CREATE TABLE IF NOT EXISTS students (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        batch TEXT NOT NULL,
        semester INTEGER NOT NULL,
        electives JSONB,
        credits_registered INTEGER,
        credits_completed INTEGER
    );
    """,
    
    "courses": """
    CREATE TABLE IF NOT EXISTS courses (
        code TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        credits INTEGER NOT NULL,
        type TEXT NOT NULL,
        department TEXT NOT NULL,
        hours_per_week INTEGER,
        prerequisites JSONB,
        faculty_ids JSONB
    );
    """,
    
    "rooms": """
    CREATE TABLE IF NOT EXISTS rooms (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        capacity INTEGER NOT NULL,
        type TEXT NOT NULL,
        building TEXT NOT NULL,
        floor INTEGER,
        facilities JSONB
    );
    """,
    
    "nep_constraints": """
    CREATE TABLE IF NOT EXISTS nep_constraints (
        id SERIAL PRIMARY KEY,
        credit_limits JSONB,
        workload JSONB,
        faculty_constraints JSONB,
        room_constraints JSONB,
        time_constraints JSONB
    );
    """
}

def load_json_data(filename):
    """Load data from a JSON file"""
    file_path = DATA_DIR / filename
    try:
        with open(file_path, 'r') as file:
            return json.load(file)
    except FileNotFoundError:
        logger.error(f"Data file not found: {file_path}")
        return []
    except json.JSONDecodeError:
        logger.error(f"Invalid JSON format in file: {file_path}")
        return []

def create_tables():
    """Create tables in Supabase if they don't exist"""
    logger.info("Creating tables in Supabase")
    
    for table_name, schema in TABLE_SCHEMAS.items():
        try:
            # Execute SQL to create table
            supabase.table(table_name).select("*").limit(1).execute()
            logger.info(f"Table '{table_name}' already exists")
        except Exception:
            # Table doesn't exist, create it
            try:
                # Note: This is a simplified approach. In a real-world scenario,
                # you would use Supabase's SQL editor or migrations for schema creation.
                # For this example, we're assuming the tables already exist or
                # have been created manually through the Supabase dashboard.
                logger.info(f"Table '{table_name}' needs to be created manually in Supabase dashboard")
                print(f"\nTable '{table_name}' schema:")
                print(schema)
            except Exception as e:
                logger.error(f"Error creating table '{table_name}': {str(e)}")

def seed_data():
    """Seed data into Supabase tables"""
    logger.info("Seeding data into Supabase tables")
    
    # Seed faculty data
    faculty_data = load_json_data("faculty.json")
    if faculty_data:
        logger.info(f"Seeding {len(faculty_data)} faculty records")
        for faculty in faculty_data:
            try:
                supabase.table("faculty").upsert(faculty).execute()
            except Exception as e:
                logger.error(f"Error seeding faculty {faculty['id']}: {str(e)}")
    
    # Seed students data
    students_data = load_json_data("students.json")
    if students_data:
        logger.info(f"Seeding {len(students_data)} student records")
        for student in students_data:
            try:
                supabase.table("students").upsert(student).execute()
            except Exception as e:
                logger.error(f"Error seeding student {student['id']}: {str(e)}")
    
    # Seed courses data
    courses_data = load_json_data("courses.json")
    if courses_data:
        logger.info(f"Seeding {len(courses_data)} course records")
        for course in courses_data:
            try:
                supabase.table("courses").upsert(course).execute()
            except Exception as e:
                logger.error(f"Error seeding course {course['code']}: {str(e)}")
    
    # Seed rooms data
    rooms_data = load_json_data("rooms.json")
    if rooms_data:
        logger.info(f"Seeding {len(rooms_data)} room records")
        for room in rooms_data:
            try:
                supabase.table("rooms").upsert(room).execute()
            except Exception as e:
                logger.error(f"Error seeding room {room['id']}: {str(e)}")
    
    # Seed NEP constraints
        # Seed NEP constraints
    nep_constraints = load_json_data("nep_constraints.json")
    if nep_constraints:
        logger.info("Seeding NEP constraints")
        try:
            # Direct upsert without truncate
            supabase.table("nep_constraints").upsert(nep_constraints).execute()
        except Exception as e:
            logger.error(f"Error seeding NEP constraints: {str(e)}")


def main():
    """Main function to seed data into Supabase"""
    print("Seeding data into Supabase...")
    
    # Create tables if they don't exist
    create_tables()
    
    # Seed data
    seed_data()
    
    print("\nData seeding completed!")
    print("\nNote: If tables don't exist, please create them manually in the Supabase dashboard using the schemas provided above.")

if __name__ == "__main__":
    main()
