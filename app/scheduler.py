import random
import copy
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple, Set

from app.utils import (
    load_faculty_data, load_students_data, load_courses_data,
    load_rooms_data, load_nep_constraints, setup_logging
)

# Set up logger
logger = setup_logging("scheduler")

class TimetableScheduler:
    """Core scheduler module for timetable generation"""
    
    def __init__(self, constraints=None):
        # Load all required data
        self.faculty_data = load_faculty_data()
        self.students_data = load_students_data()
        self.courses_data = load_courses_data()
        self.rooms_data = load_rooms_data()
        self.constraints = constraints if constraints else load_nep_constraints()
        
        # Initialize timetable structure
        self.timetable = {}
        self.initialize_timetable()
        
        # Track assignments for clash detection
        self.faculty_assignments = {}
        self.room_assignments = {}
        self.batch_assignments = {}
        
        logger.info("Scheduler initialized with data")
    
    def initialize_timetable(self):
        """Initialize empty timetable structure"""
        working_days = self.constraints["time_constraints"]["working_days"]
        working_hours = self.constraints["time_constraints"]["working_hours"]
        slot_duration = self.constraints["time_constraints"]["slot_duration_minutes"]
        
        # Calculate time slots
        start_time = datetime.strptime(working_hours["start"], "%H:%M")
        end_time = datetime.strptime(working_hours["end"], "%H:%M")
        lunch_start = datetime.strptime(self.constraints["time_constraints"]["lunch_break"]["start"], "%H:%M")
        lunch_end = datetime.strptime(self.constraints["time_constraints"]["lunch_break"]["end"], "%H:%M")
        
        time_slots = []
        current_time = start_time
        
        while current_time < end_time:
            slot_end = current_time + timedelta(minutes=slot_duration)
            
            # Skip lunch break
            if not (current_time >= lunch_start and current_time < lunch_end):
                time_slot = f"{current_time.strftime('%H:%M')}-{slot_end.strftime('%H:%M')}"
                time_slots.append(time_slot)
            
            current_time = slot_end
        
        # Create timetable structure
        for day in working_days:
            self.timetable[day] = {}
            for time_slot in time_slots:
                self.timetable[day][time_slot] = []
        
        logger.info(f"Initialized timetable with {len(working_days)} days and {len(time_slots)} time slots per day")
    
    def check_faculty_availability(self, faculty_id: str, day: str, time_slot: str) -> bool:
        """Check if faculty is available at the given day and time slot"""
        if faculty_id not in self.faculty_assignments:
            self.faculty_assignments[faculty_id] = {}
        
        if day not in self.faculty_assignments[faculty_id]:
            self.faculty_assignments[faculty_id][day] = []
        
        # Check if faculty is already assigned to this time slot
        if time_slot in self.faculty_assignments[faculty_id][day]:
            return False
        
        # Check faculty preferences
        for faculty in self.faculty_data:
            if faculty["id"] == faculty_id:
                # Check preferred days
                if "preferences" in faculty and "preferred_days" in faculty["preferences"]:
                    if day not in faculty["preferences"]["preferred_days"]:
                        return False
                
                # Check preferred time slots
                if "preferences" in faculty and "preferred_time_slots" in faculty["preferences"]:
                    if time_slot not in faculty["preferences"]["preferred_time_slots"]:
                        return False
                
                # Check max courses per day
                if "max_courses_per_day" in faculty:
                    if len(self.faculty_assignments[faculty_id].get(day, [])) >= faculty["max_courses_per_day"]:
                        return False
                
                break
        
        return True
    
    def check_room_availability(self, room_id: str, day: str, time_slot: str) -> bool:
        """Check if room is available at the given day and time slot"""
        if room_id not in self.room_assignments:
            self.room_assignments[room_id] = {}
        
        if day not in self.room_assignments[room_id]:
            self.room_assignments[room_id][day] = []
        
        # Check if room is already assigned to this time slot
        if time_slot in self.room_assignments[room_id][day]:
            return False
        
        return True
    
    def check_batch_availability(self, batch: str, day: str, time_slot: str) -> bool:
        """Check if batch is available at the given day and time slot"""
        if batch not in self.batch_assignments:
            self.batch_assignments[batch] = {}
        
        if day not in self.batch_assignments[batch]:
            self.batch_assignments[batch][day] = []
        
        # Check if batch is already assigned to this time slot
        if time_slot in self.batch_assignments[batch][day]:
            return False
        
        # Check max courses per day for batch
        max_courses_per_day = self.constraints["workload"]["max_courses_per_day"]
        if len(self.batch_assignments[batch].get(day, [])) >= max_courses_per_day:
            return False
        
        return True
    
    def check_room_facilities(self, room_id: str, course_code: str) -> bool:
        """Check if room has required facilities for the course"""
        required_facilities = self.constraints["room_constraints"]["required_facilities"].get(course_code, [])
        
        if not required_facilities:
            return True
        
        # Find room facilities
        room_facilities = []
        for room in self.rooms_data:
            if room["id"] == room_id:
                room_facilities = room["facilities"]
                break
        
        # Check if all required facilities are available
        for facility in required_facilities:
            if facility not in room_facilities:
                return False
        
        return True
    
    def check_room_capacity(self, room_id: str, batch: str) -> bool:
        """Check if room has sufficient capacity for the batch"""
        # Find room capacity
        room_capacity = 0
        for room in self.rooms_data:
            if room["id"] == room_id:
                room_capacity = room["capacity"]
                break
        
        # Count students in batch
        batch_size = sum(1 for student in self.students_data if student["batch"] == batch)
        
        # Check if room capacity is sufficient
        min_capacity_percentage = self.constraints["room_constraints"]["min_capacity_percentage"]
        required_capacity = batch_size * 100 / min_capacity_percentage
        
        return room_capacity >= required_capacity
    
    def assign_slot(self, course_code: str, faculty_id: str, room_id: str, batch: str, day: str, time_slot: str):
        """Assign a course to a specific slot in the timetable"""
        # Update timetable
        self.timetable[day][time_slot].append({
            "course_code": course_code,
            "faculty_id": faculty_id,
            "room_id": room_id,
            "batch": batch
        })
        
        # Update assignments for clash detection
        if faculty_id not in self.faculty_assignments:
            self.faculty_assignments[faculty_id] = {}
        if day not in self.faculty_assignments[faculty_id]:
            self.faculty_assignments[faculty_id][day] = []
        self.faculty_assignments[faculty_id][day].append(time_slot)
        
        if room_id not in self.room_assignments:
            self.room_assignments[room_id] = {}
        if day not in self.room_assignments[room_id]:
            self.room_assignments[room_id][day] = []
        self.room_assignments[room_id][day].append(time_slot)
        
        if batch not in self.batch_assignments:
            self.batch_assignments[batch] = {}
        if day not in self.batch_assignments[batch]:
            self.batch_assignments[batch][day] = []
        self.batch_assignments[batch][day].append(time_slot)
        
        logger.info(f"Assigned {course_code} to {batch} on {day} at {time_slot} in {room_id} with {faculty_id}")
    
    def generate_timetable(self):
        """Generate a complete timetable based on constraints"""
        logger.info("Starting timetable generation")
        
        # Reset timetable and assignments
        self.initialize_timetable()
        self.faculty_assignments = {}
        self.room_assignments = {}
        self.batch_assignments = {}
        
        # Get all batches
        batches = set(student["batch"] for student in self.students_data)
        
        # Get all days and time slots
        days = list(self.timetable.keys())
        
        # Process each course
        for course in self.courses_data:
            course_code = course["code"]
            faculty_ids = course["faculty_ids"]
            
            # Skip if no faculty assigned
            if not faculty_ids:
                logger.warning(f"Course {course_code} has no assigned faculty, skipping")
                continue
            
            # Find batches taking this course
            course_batches = []
            for batch in batches:
                # Check if any student in the batch is taking this course
                for student in self.students_data:
                    if student["batch"] == batch and (course_code in student.get("electives", []) or course["type"] == "core"):
                        course_batches.append(batch)
                        break
            
            # Skip if no batches are taking this course
            if not course_batches:
                logger.warning(f"Course {course_code} has no assigned batches, skipping")
                continue
            
            # Find suitable rooms
            suitable_rooms = []
            for room in self.rooms_data:
                if self.check_room_facilities(room["id"], course_code):
                    suitable_rooms.append(room["id"])
            
            # Skip if no suitable rooms
            if not suitable_rooms:
                logger.warning(f"No suitable rooms for course {course_code}, skipping")
                continue
            
            # Assign course to each batch
            for batch in course_batches:
                # Filter rooms by capacity
                capacity_rooms = [room_id for room_id in suitable_rooms if self.check_room_capacity(room_id, batch)]
                
                if not capacity_rooms:
                    logger.warning(f"No rooms with sufficient capacity for {batch} taking {course_code}, skipping")
                    continue
                
                # Try to assign the course
                assigned = False
                
                # Shuffle days and faculty for randomness
                random.shuffle(days)
                random_faculty = random.choice(faculty_ids)
                
                for day in days:
                    if assigned:
                        break
                    
                    for time_slot in self.timetable[day].keys():
                        if assigned:
                            break
                        
                        # Check availability
                        if self.check_faculty_availability(random_faculty, day, time_slot) and \
                           self.check_batch_availability(batch, day, time_slot):
                            
                            # Try each suitable room
                            for room_id in capacity_rooms:
                                if self.check_room_availability(room_id, day, time_slot):
                                    # Assign the course
                                    self.assign_slot(course_code, random_faculty, room_id, batch, day, time_slot)
                                    assigned = True
                                    break
                
                if not assigned:
                    logger.warning(f"Could not assign {course_code} to {batch} due to constraints")
        
        logger.info("Timetable generation completed")
        return self.timetable
    
    def validate_timetable(self):
        """Validate the generated timetable against constraints"""
        logger.info("Validating timetable against constraints")
        
        validation_results = {
            "valid": True,
            "issues": []
        }
        
        # Check faculty workload
        max_courses_per_faculty = self.constraints["faculty_constraints"]["max_courses_per_faculty"]
        for faculty_id, assignments in self.faculty_assignments.items():
            total_assignments = sum(len(slots) for slots in assignments.values())
            if total_assignments > max_courses_per_faculty:
                validation_results["valid"] = False
                validation_results["issues"].append({
                    "type": "faculty_overload",
                    "faculty_id": faculty_id,
                    "assigned": total_assignments,
                    "max_allowed": max_courses_per_faculty
                })
        
        # Check batch workload
        max_courses_per_day = self.constraints["workload"]["max_courses_per_day"]
        for batch, assignments in self.batch_assignments.items():
            for day, slots in assignments.items():
                if len(slots) > max_courses_per_day:
                    validation_results["valid"] = False
                    validation_results["issues"].append({
                        "type": "batch_overload",
                        "batch": batch,
                        "day": day,
                        "assigned": len(slots),
                        "max_allowed": max_courses_per_day
                    })
        
        # More validation checks can be added here
        
        logger.info(f"Timetable validation completed: {validation_results['valid']}")
        if not validation_results["valid"]:
            logger.warning(f"Validation issues: {validation_results['issues']}")
        
        return validation_results

# Function to generate timetable
def generate_timetable(constraints=None):
    """Generate a timetable and return it as JSON
    
    Args:
        constraints: Optional NEP constraints to use for timetable generation
        
    Returns:
        Dictionary containing timetable and validation results
    """
    scheduler = TimetableScheduler(constraints=constraints)
    timetable = scheduler.generate_timetable()
    validation = scheduler.validate_timetable()
    
    result = {
        "timetable": timetable,
        "validation": validation
    }
    
    return result