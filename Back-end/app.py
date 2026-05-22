from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import jwt
import os
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
CORS(app)

# Configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'postgresql://cms_user:cms_password123@localhost:5432/cms_db')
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
        except:
            return jsonify({'message': 'Token is invalid!'}), 401
        return f(current_user, *args, **kwargs)
    return decorated

def role_required(allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated(current_user, *args, **kwargs):
            if not current_user.role or current_user.role.name not in allowed_roles:
                return jsonify({'message': 'Access denied!'}), 403
            return f(current_user, *args, **kwargs)
        return decorated
    return decorator

# ========== API Routes ==========

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    role_name = data.get('role', 'Student')
    
    if User.query.filter_by(username=username).first():
        return jsonify({'message': 'Username already exists'}), 400
    
    if User.query.filter_by(email=email).first():
        return jsonify({'message': 'Email already exists'}), 400
    
    role = Role.query.filter_by(name=role_name).first()
    if not role:
        role = Role(name=role_name)
        db.session.add(role)
        db.session.commit()
    
    user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(password),
        role_id=role.id,
        full_name=data.get('full_name', username)
    )
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'message': 'User created successfully'}), 201

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    user = User.query.filter_by(username=username).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'message': 'Invalid credentials'}), 401
    
    token = jwt.encode({
        'user_id': user.id,
        'exp': datetime.utcnow() + timedelta(hours=24)
    }, app.config['SECRET_KEY'], algorithm='HS256')
    
    return jsonify({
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
    if current_user.role.name == 'Admin':
        courses = Course.query.all()
    elif current_user.role.name == 'Instructor':
        courses = Course.query.filter_by(instructor_id=current_user.id).all()
    else:  # Student
        enrolled = db.session.query(Enrollment.course_id).filter_by(student_id=current_user.id).all()
        enrolled_ids = [e[0] for e in enrolled]
        courses = Course.query.all()
    
    return jsonify([{
        'id': c.id,
        'code': c.code,
        'title': c.title,
        'description': c.description,
        'schedule': c.schedule,
        'instructor': c.instructor.full_name if c.instructor else 'TBD',
        'max_students': c.max_students,
        'enrolled_count': Enrollment.query.filter_by(course_id=c.id).count()
    } for c in courses])

@app.route('/api/courses', methods=['POST'])
@token_required
@role_required(['Admin', 'Instructor'])
def create_course(current_user):
    data = request.json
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
    return jsonify({'message': 'Course created', 'id': course.id}), 201

@app.route('/api/enroll', methods=['POST'])
@token_required
@role_required(['Student'])
def enroll_course(current_user):
    data = request.json
    course_id = data.get('course_id')
    
    existing = Enrollment.query.filter_by(student_id=current_user.id, course_id=course_id).first()
    if existing:
        return jsonify({'message': 'Already enrolled'}), 400
    
    course = Course.query.get(course_id)
    if not course:
        return jsonify({'message': 'Course not found'}), 404
    
    current_count = Enrollment.query.filter_by(course_id=course_id).count()
    status = 'enrolled' if current_count < course.max_students else 'waitlisted'
    
    enrollment = Enrollment(student_id=current_user.id, course_id=course_id, status=status)
    db.session.add(enrollment)
    db.session.commit()
    
    return jsonify({'message': f'Successfully {status}', 'status': status})

@app.route('/api/my-courses', methods=['GET'])
@token_required
def my_courses(current_user):
    if current_user.role.name == 'Student':
        enrollments = Enrollment.query.filter_by(student_id=current_user.id).all()
        courses = [Course.query.get(e.course_id) for e in enrollments]
    elif current_user.role.name == 'Instructor':
        courses = Course.query.filter_by(instructor_id=current_user.id).all()
    else:
        courses = Course.query.all()
    
    return jsonify([{
        'id': c.id,
        'code': c.code,
        'title': c.title,
        'schedule': c.schedule,
        'instructor': c.instructor.full_name if c.instructor else 'TBD'
    } for c in courses if c])

@app.route('/api/assignments', methods=['GET'])
@token_required
def get_assignments(current_user):
    if current_user.role.name == 'Student':
        enrollments = Enrollment.query.filter_by(student_id=current_user.id).all()
        course_ids = [e.course_id for e in enrollments]
        assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).all()
    elif current_user.role.name == 'Instructor':
        courses = Course.query.filter_by(instructor_id=current_user.id).all()
        course_ids = [c.id for c in courses]
        assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).all()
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
    data = request.json
    course = Course.query.get(data['course_id'])
    if not course or course.instructor_id != current_user.id:
        return jsonify({'message': 'You do not own this course'}), 403
    
    assignment = Assignment(
        course_id=data['course_id'],
        title=data['title'],
        description=data.get('description', ''),
        due_date=datetime.fromisoformat(data['due_date']),
        max_score=data.get('max_score', 100)
    )
    db.session.add(assignment)
    db.session.commit()
    return jsonify({'message': 'Assignment created', 'id': assignment.id}), 201

@app.route('/api/submissions', methods=['POST'])
@token_required
@role_required(['Student'])
def submit_assignment(current_user):
    data = request.form
    assignment_id = data.get('assignment_id')
    file = request.files.get('file')
    
    assignment = Assignment.query.get(assignment_id)
    if not assignment:
        return jsonify({'message': 'Assignment not found'}), 404
    
    # Check if already submitted
    existing = Submission.query.filter_by(assignment_id=assignment_id, student_id=current_user.id).first()
    if existing:
        return jsonify({'message': 'Already submitted'}), 400
    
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
    
    return jsonify({'message': 'Assignment submitted', 'status': status})

@app.route('/api/grades', methods=['GET'])
@token_required
def get_grades(current_user):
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
    data = request.json
    submission = Submission.query.get(data['submission_id'])
    if not submission:
        return jsonify({'message': 'Submission not found'}), 404
    
    assignment = Assignment.query.get(submission.assignment_id)
    if assignment.course.instructor_id != current_user.id:
        return jsonify({'message': 'Not authorized to grade this'}), 403
    
    grade = Grade(
        submission_id=data['submission_id'],
        score=data['score'],
        feedback=data.get('feedback', ''),
        graded_by=current_user.id
    )
    db.session.add(grade)
    db.session.commit()
    
    return jsonify({'message': 'Grade submitted'})

@app.route('/api/users', methods=['GET'])
@token_required
@role_required(['Admin'])
def get_users(current_user):
    users = User.query.all()
    return jsonify([{
        'id': u.id,
        'username': u.username,
        'email': u.email,
        'full_name': u.full_name,
        'role': u.role.name if u.role else 'None'
    } for u in users])

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Create default roles
        for role_name in ['Admin', 'Instructor', 'Student']:
            if not Role.query.filter_by(name=role_name).first():
                db.session.add(Role(name=role_name))
        db.session.commit()
        
        # Create admin user if not exists
        if not User.query.filter_by(username='admin').first():
            admin_role = Role.query.filter_by(name='Admin').first()
            admin = User(
                username='admin',
                email='admin@cms.com',
                password_hash=generate_password_hash('admin123'),
                role_id=admin_role.id,
                full_name='System Admin'
            )
            db.session.add(admin)
            db.session.commit()
    
    app.run(host='0.0.0.0', port=5000, debug=True)