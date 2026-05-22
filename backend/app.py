from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import jwt
import os
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import re

app = Flask(__name__)
CORS(app)

# Configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-super-secret-key-change-this-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:Sam123%40%23%25@localhost:5432/cms_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'uploads'

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)

# ========== Database Models ==========

class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(20), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    full_name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    role = db.relationship('Role', backref='users')

class Course(db.Model):
    __tablename__ = 'courses'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    instructor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    max_students = db.Column(db.Integer, default=30)
    schedule = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    instructor = db.relationship('User', backref='courses')

class Enrollment(db.Model):
    __tablename__ = 'enrollments'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    status = db.Column(db.String(20), default='enrolled')
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('student_id', 'course_id', name='unique_enrollment'),)

class Assignment(db.Model):
    __tablename__ = 'assignments'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    due_date = db.Column(db.DateTime, nullable=False)
    max_score = db.Column(db.Numeric(5,2), default=100)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    course = db.relationship('Course', backref='assignments')

class Submission(db.Model):
    __tablename__ = 'submissions'
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey('assignments.id'))
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    file_path = db.Column(db.String(500))
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='submitted')
    
    __table_args__ = (db.UniqueConstraint('assignment_id', 'student_id', name='unique_submission'),)

class Grade(db.Model):
    __tablename__ = 'grades'
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey('submissions.id'))
    score = db.Column(db.Numeric(5,2))
    feedback = db.Column(db.Text)
    graded_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    graded_at = db.Column(db.DateTime, default=datetime.utcnow)

class CourseMaterial(db.Model):
    __tablename__ = 'course_materials'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    title = db.Column(db.String(200))
    file_path = db.Column(db.String(500))
    link = db.Column(db.String(500))
    uploaded_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

# ========== Helper Functions ==========

def validate_password(password):
    """Validate password has minimum 8 characters"""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    return True, "Valid"

def validate_email(email):
    """Basic email validation"""
    email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if re.match(email_regex, email):
        return True, "Valid"
    return False, "Invalid email format"

# ========== JWT Authentication ==========

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({'message': 'Token is missing!'}), 401
        try:
            token = token.split(' ')[1] if ' ' in token else token
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            current_user = User.query.get(data['user_id'])
            if not current_user:
                return jsonify({'message': 'User not found!'}), 401
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired!'}), 401
        except:
            return jsonify({'message': 'Token is invalid!'}), 401
        return f(current_user, *args, **kwargs)
    return decorated

def role_required(allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated(current_user, *args, **kwargs):
            if not current_user.role or current_user.role.name not in allowed_roles:
                return jsonify({'message': 'Access denied! Insufficient permissions.'}), 403
            return f(current_user, *args, **kwargs)
        return decorated
    return decorator

# ========== API Routes ==========

@app.route('/api/register', methods=['POST'])
def register():
    """Register a new user with role selection"""
    data = request.json
    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    role_name = data.get('role', 'Student')
    full_name = data.get('full_name', '').strip()
    
    # Validation
    if not username or not email or not password:
        return jsonify({'message': 'All fields are required!'}), 400
    
    # Check username length
    if len(username) < 3:
        return jsonify({'message': 'Username must be at least 3 characters long'}), 400
    
    # Validate email
    is_valid_email, email_msg = validate_email(email)
    if not is_valid_email:
        return jsonify({'message': email_msg}), 400
    
    # Validate password
    is_valid_password, password_msg = validate_password(password)
    if not is_valid_password:
        return jsonify({'message': password_msg}), 400
    
    # Check if username already exists
    if User.query.filter_by(username=username).first():
        return jsonify({'message': 'Username already exists. Please choose another.'}), 400
    
    # Check if email already exists
    if User.query.filter_by(email=email).first():
        return jsonify({'message': 'Email already registered. Please use another email or login.'}), 400
    
    # Validate role (only allow valid roles)
    valid_roles = ['Student', 'Instructor', 'Admin']
    if role_name not in valid_roles:
        return jsonify({'message': f'Invalid role. Choose from: {", ".join(valid_roles)}'}), 400
    
    # Get or create role
    role = Role.query.filter_by(name=role_name).first()
    if not role:
        role = Role(name=role_name)
        db.session.add(role)
        db.session.commit()
    
    # Create new user
    user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(password),
        role_id=role.id,
        full_name=full_name if full_name else username
    )
    
    try:
        db.session.add(user)
        db.session.commit()
        
        # Generate token for auto-login after registration
        token = jwt.encode({
            'user_id': user.id,
            'exp': datetime.utcnow() + timedelta(hours=24)
        }, app.config['SECRET_KEY'], algorithm='HS256')
        
        return jsonify({
            'message': f'Account created successfully! Welcome {full_name or username}!',
            'token': token,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role.name,
                'full_name': user.full_name
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': f'Error creating account: {str(e)}'}), 500

@app.route('/api/login', methods=['POST'])
def login():
    """Login existing user"""
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    if not username or not password:
        return jsonify({'message': 'Username and password are required!'}), 400
    
    user = User.query.filter_by(username=username).first()
    
    if not user:
        # Check if email was used instead of username
        user = User.query.filter_by(email=username).first()
    
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'message': 'Invalid username/email or password!'}), 401
    
    token = jwt.encode({
        'user_id': user.id,
        'exp': datetime.utcnow() + timedelta(hours=24)
    }, app.config['SECRET_KEY'], algorithm='HS256')
    
    return jsonify({
        'message': f'Welcome back, {user.full_name or user.username}!',
        'token': token,
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': user.role.name if user.role else 'Student',
            'full_name': user.full_name
        }
    })

@app.route('/api/courses', methods=['GET'])
@token_required
def get_courses(current_user):
    """Get all courses (filtered by role)"""
    if current_user.role.name == 'Admin':
        courses = Course.query.all()
    elif current_user.role.name == 'Instructor':
        courses = Course.query.filter_by(instructor_id=current_user.id).all()
    else:  # Student
        courses = Course.query.all()
    
    return jsonify([{
        'id': c.id,
        'code': c.code,
        'title': c.title,
        'description': c.description,
        'schedule': c.schedule,
        'instructor': c.instructor.full_name if c.instructor else 'Not Assigned',
        'max_students': c.max_students,
        'enrolled_count': Enrollment.query.filter_by(course_id=c.id).count()
    } for c in courses])

@app.route('/api/courses', methods=['POST'])
@token_required
@role_required(['Admin', 'Instructor'])
def create_course(current_user):
    """Create a new course (Admin or Instructor)"""
    data = request.json
    
    if not data.get('code') or not data.get('title'):
        return jsonify({'message': 'Course code and title are required!'}), 400
    
    # Check if course code already exists
    if Course.query.filter_by(code=data['code']).first():
        return jsonify({'message': 'Course code already exists!'}), 400
    
    course = Course(
        code=data['code'],
        title=data['title'],
        description=data.get('description', ''),
        instructor_id=current_user.id if current_user.role.name == 'Instructor' else data.get('instructor_id'),
        max_students=data.get('max_students', 30),
        schedule=data.get('schedule', '')
    )
    
    db.session.add(course)
    db.session.commit()
    return jsonify({'message': 'Course created successfully!', 'id': course.id}), 201

@app.route('/api/courses/<int:course_id>', methods=['DELETE'])
@token_required
@role_required(['Admin'])
def delete_course(current_user, course_id):
    """Delete a course (Admin only)"""
    course = Course.query.get(course_id)
    if not course:
        return jsonify({'message': 'Course not found'}), 404
    db.session.delete(course)
    db.session.commit()
    return jsonify({'message': 'Course deleted successfully'}), 200

@app.route('/api/enroll', methods=['POST'])
@token_required
@role_required(['Student'])
def enroll_course(current_user):
    """Enroll a student in a course"""
    data = request.json
    course_id = data.get('course_id')
    
    existing = Enrollment.query.filter_by(student_id=current_user.id, course_id=course_id).first()
    if existing:
        return jsonify({'message': 'You are already enrolled in this course!'}), 400
    
    course = Course.query.get(course_id)
    if not course:
        return jsonify({'message': 'Course not found'}), 404
    
    current_count = Enrollment.query.filter_by(course_id=course_id).count()
    
    if current_count >= course.max_students:
        return jsonify({'message': 'Course is full! You have been added to the waitlist.', 'status': 'waitlisted'}), 200
    
    enrollment = Enrollment(student_id=current_user.id, course_id=course_id, status='enrolled')
    db.session.add(enrollment)
    db.session.commit()
    
    return jsonify({'message': 'Successfully enrolled in the course!', 'status': 'enrolled'}), 201

@app.route('/api/my-courses', methods=['GET'])
@token_required
def my_courses(current_user):
    """Get courses for the current user based on role"""
    if current_user.role.name == 'Student':
        enrollments = Enrollment.query.filter_by(student_id=current_user.id).all()
        courses = [Course.query.get(e.course_id) for e in enrollments if Course.query.get(e.course_id)]
    elif current_user.role.name == 'Instructor':
        courses = Course.query.filter_by(instructor_id=current_user.id).all()
    else:
        courses = Course.query.all()
    
    return jsonify([{
        'id': c.id,
        'code': c.code,
        'title': c.title,
        'schedule': c.schedule,
        'instructor': c.instructor.full_name if c.instructor else 'Not Assigned'
    } for c in courses])

@app.route('/api/assignments', methods=['GET'])
@token_required
def get_assignments(current_user):
    """Get assignments based on user role"""
    if current_user.role.name == 'Student':
        enrollments = Enrollment.query.filter_by(student_id=current_user.id).all()
        course_ids = [e.course_id for e in enrollments]
        assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).all() if course_ids else []
    elif current_user.role.name == 'Instructor':
        courses = Course.query.filter_by(instructor_id=current_user.id).all()
        course_ids = [c.id for c in courses]
        assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).all() if course_ids else []
    else:
        assignments = Assignment.query.all()
    
    result = []
    for a in assignments:
        submission = Submission.query.filter_by(assignment_id=a.id, student_id=current_user.id).first() if current_user.role.name == 'Student' else None
        result.append({
            'id': a.id,
            'title': a.title,
            'description': a.description,
            'due_date': a.due_date.isoformat(),
            'max_score': float(a.max_score),
            'course_title': a.course.title,
            'submitted': submission is not None,
            'submission_status': submission.status if submission else 'not_submitted'
        })
    return jsonify(result)

@app.route('/api/assignments', methods=['POST'])
@token_required
@role_required(['Instructor'])
def create_assignment(current_user):
    """Create a new assignment (Instructor only)"""
    data = request.json
    
    if not data.get('course_id') or not data.get('title') or not data.get('due_date'):
        return jsonify({'message': 'Course, title, and due date are required!'}), 400
    
    course = Course.query.get(data['course_id'])
    if not course:
        return jsonify({'message': 'Course not found'}), 404
    
    if course.instructor_id != current_user.id:
        return jsonify({'message': 'You can only create assignments for your own courses!'}), 403
    
    assignment = Assignment(
        course_id=data['course_id'],
        title=data['title'],
        description=data.get('description', ''),
        due_date=datetime.fromisoformat(data['due_date']),
        max_score=data.get('max_score', 100)
    )
    db.session.add(assignment)
    db.session.commit()
    return jsonify({'message': 'Assignment created successfully!', 'id': assignment.id}), 201

@app.route('/api/submissions', methods=['POST'])
@token_required
@role_required(['Student'])
def submit_assignment(current_user):
    """Submit an assignment (Student only)"""
    assignment_id = request.form.get('assignment_id')
    file = request.files.get('file')
    
    if not assignment_id:
        return jsonify({'message': 'Assignment ID is required!'}), 400
    
    assignment = Assignment.query.get(assignment_id)
    if not assignment:
        return jsonify({'message': 'Assignment not found'}), 404
    
    # Check if already submitted
    existing = Submission.query.filter_by(assignment_id=assignment_id, student_id=current_user.id).first()
    if existing:
        return jsonify({'message': 'You have already submitted this assignment!'}), 400
    
    filename = None
    if file:
        filename = secure_filename(f"{current_user.id}_{assignment_id}_{file.filename}")
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
    
    # Check if late
    status = 'submitted'
    if datetime.utcnow() > assignment.due_date:
        status = 'late'
    
    submission = Submission(
        assignment_id=assignment_id,
        student_id=current_user.id,
        file_path=filename,
        status=status
    )
    db.session.add(submission)
    db.session.commit()
    
    return jsonify({'message': 'Assignment submitted successfully!', 'status': status}), 201

@app.route('/api/grades', methods=['GET'])
@token_required
def get_grades(current_user):
    """Get grades based on user role"""
    if current_user.role.name == 'Student':
        submissions = Submission.query.filter_by(student_id=current_user.id).all()
        grades = Grade.query.filter(Grade.submission_id.in_([s.id for s in submissions])).all()
    elif current_user.role.name == 'Instructor':
        courses = Course.query.filter_by(instructor_id=current_user.id).all()
        course_ids = [c.id for c in courses]
        assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).all()
        assignment_ids = [a.id for a in assignments]
        submissions = Submission.query.filter(Submission.assignment_id.in_(assignment_ids)).all()
        grades = Grade.query.filter(Grade.submission_id.in_([s.id for s in submissions])).all()
    else:
        grades = Grade.query.all()
    
    return jsonify([{
        'id': g.id,
        'score': float(g.score),
        'feedback': g.feedback,
        'assignment_title': Submission.query.get(g.submission_id).assignment.title,
        'student_name': Submission.query.get(g.submission_id).student.full_name,
        'graded_at': g.graded_at.isoformat()
    } for g in grades])

@app.route('/api/grades', methods=['POST'])
@token_required
@role_required(['Instructor'])
def create_grade(current_user):
    """Submit a grade for a submission (Instructor only)"""
    data = request.json
    
    if not data.get('submission_id') or data.get('score') is None:
        return jsonify({'message': 'Submission ID and score are required!'}), 400
    
    submission = Submission.query.get(data['submission_id'])
    if not submission:
        return jsonify({'message': 'Submission not found'}), 404
    
    assignment = Assignment.query.get(submission.assignment_id)
    if assignment.course.instructor_id != current_user.id:
        return jsonify({'message': 'You can only grade submissions for your own courses!'}), 403
    
    # Check if grade already exists
    existing_grade = Grade.query.filter_by(submission_id=data['submission_id']).first()
    if existing_grade:
        return jsonify({'message': 'This submission has already been graded!'}), 400
    
    score = float(data['score'])
    if score < 0 or score > float(assignment.max_score):
        return jsonify({'message': f'Score must be between 0 and {assignment.max_score}'}), 400
    
    grade = Grade(
        submission_id=data['submission_id'],
        score=score,
        feedback=data.get('feedback', ''),
        graded_by=current_user.id
    )
    db.session.add(grade)
    db.session.commit()
    
    return jsonify({'message': 'Grade submitted successfully!'}), 201

@app.route('/api/users', methods=['GET'])
@token_required
@role_required(['Admin'])
def get_users(current_user):
    """Get all users (Admin only)"""
    users = User.query.all()
    return jsonify([{
        'id': u.id,
        'username': u.username,
        'email': u.email,
        'full_name': u.full_name,
        'role': u.role.name if u.role else 'None',
        'created_at': u.created_at.isoformat() if u.created_at else None
    } for u in users])

@app.route('/api/users/<int:user_id>', methods=['DELETE'])
@token_required
@role_required(['Admin'])
def delete_user(current_user, user_id):
    """Delete a user (Admin only)"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': 'User not found'}), 404
    
    # Prevent admin from deleting themselves
    if user.id == current_user.id:
        return jsonify({'message': 'You cannot delete your own account!'}), 400
    
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': 'User deleted successfully!'}), 200

@app.route('/api/stats', methods=['GET'])
@token_required
@role_required(['Admin'])
def get_stats(current_user):
    """Get system statistics (Admin only)"""
    total_users = User.query.count()
    total_students = User.query.join(Role).filter(Role.name == 'Student').count()
    total_instructors = User.query.join(Role).filter(Role.name == 'Instructor').count()
    total_admins = User.query.join(Role).filter(Role.name == 'Admin').count()
    total_courses = Course.query.count()
    total_enrollments = Enrollment.query.count()
    total_assignments = Assignment.query.count()
    total_submissions = Submission.query.count()
    
    return jsonify({
        'total_users': total_users,
        'total_students': total_students,
        'total_instructors': total_instructors,
        'total_admins': total_admins,
        'total_courses': total_courses,
        'total_enrollments': total_enrollments,
        'total_assignments': total_assignments,
        'total_submissions': total_submissions
    })

@app.route('/api/profile', methods=['GET'])
@token_required
def get_profile(current_user):
    """Get current user profile"""
    return jsonify({
        'id': current_user.id,
        'username': current_user.username,
        'email': current_user.email,
        'full_name': current_user.full_name,
        'role': current_user.role.name if current_user.role else 'Student',
        'created_at': current_user.created_at.isoformat() if current_user.created_at else None
    })

# ========== Initialize Database ==========
if __name__ == '__main__':
    with app.app_context():
        # Create all tables
        db.create_all()
        
        # Create roles if they don't exist
        roles_created = False
        for role_name in ['Admin', 'Instructor', 'Student']:
            if not Role.query.filter_by(name=role_name).first():
                db.session.add(Role(name=role_name))
                roles_created = True
        
        if roles_created:
            db.session.commit()
            print("✅ Default roles created: Admin, Instructor, Student")
        
        print("=" * 60)
        print("🎓 COURSE MANAGEMENT SYSTEM")
        print("=" * 60)
        print("📊 Database: PostgreSQL")
        print("✅ Database initialized successfully!")
        print("📝 No test accounts created - users must register")
        print("🔐 Password policy: Minimum 8 characters")
        print("=" * 60)
        print("🌐 Server running on http://0.0.0.0:5000")
        print("📋 API endpoints ready at /api/*")
        print("=" * 60)
    
    app.run(host='0.0.0.0', port=5000, debug=True)