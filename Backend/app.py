import os
import uuid
from werkzeug.utils import secure_filename
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity
)
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from prometheus_flask_exporter import PrometheusMetrics
from dotenv import load_dotenv

from database import get_db_connection


UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)



# =====================================
# CONFIGURATION
# =====================================

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.abspath(
    os.path.join(BASE_DIR, "../Frontend")
)

# RESUME UPLOAD CONFIGURATION
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads", "resumes")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf", "doc", "docx"}

app = Flask(
    __name__,
    static_folder=FRONTEND_DIR,
    static_url_path=""
)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024




CORS(app)



app.config["JWT_SECRET_KEY"] = os.getenv(
    "JWT_SECRET_KEY",
    "change-this-secret-before-deployment"
)

jwt = JWTManager(app)

@jwt.unauthorized_loader
def missing_token_callback(error):
    print("JWT UNAUTHORIZED ERROR:", error)
    return jsonify({"message": str(error)}), 401


@jwt.invalid_token_loader
def invalid_token_callback(error):
    print("JWT INVALID TOKEN ERROR:", error)
    return jsonify({"message": str(error)}), 401

metrics = PrometheusMetrics(app)


# =====================================
# DATABASE HELPER
# =====================================

def get_cursor_connection():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    return conn, cursor

# =====================================
# ADMIN AUTHENTICATION
# =====================================

def admin_required(fn):

    @wraps(fn)
    def wrapper(*args, **kwargs):

        user_id = get_jwt_identity()

        conn = None
        cursor = None

        try:
            conn, cursor = get_cursor_connection()

            cursor.execute(
                "SELECT role FROM users WHERE id = %s",
                (user_id,)
            )

            user = cursor.fetchone()

            if not user or user["role"] != "admin":
                return jsonify({
                    "message": "Admin access required"
                }), 403

        except Exception as e:
            print("Admin authentication error:", e)

            return jsonify({
                "message": "Authentication verification failed"
            }), 500

        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

        return fn(*args, **kwargs)

    return wrapper

# =====================================
# HOME PAGE
# =====================================

@app.route("/")
def home():
    return send_from_directory(FRONTEND_DIR, "index.html")


# =====================================
# REGISTER
# =====================================

@app.route("/api/register", methods=["POST"])
def register():

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    resume = request.files.get("resume")

    if not name or not email or len(password) < 8:
        return jsonify({
            "message": "Enter valid details. Password must contain at least 8 characters"
        }), 400

    resume_filename = None
    resume_path = None

    if resume and resume.filename:
        original_name = secure_filename(resume.filename)
        extension = original_name.rsplit(".", 1)[-1].lower()

        if extension not in ALLOWED_EXTENSIONS:
            return jsonify({
                "message": "Only PDF, DOC and DOCX files are allowed"
            }), 400

        unique_name = f"{uuid.uuid4().hex}_{original_name}"
        resume_path = os.path.join(UPLOAD_FOLDER, unique_name)
        resume.save(resume_path)
        resume_filename = original_name

    conn = None
    cursor = None

    try:
        conn, cursor = get_cursor_connection()

        cursor.execute(
            "SELECT id FROM users WHERE email = %s",
            (email,)
        )

        if cursor.fetchone():
            return jsonify({
                "message": "Email already registered"
            }), 409

        hashed_password = generate_password_hash(password)

        cursor.execute(
            """
            INSERT INTO users
            (name, email, password, resume_filename, resume_path)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (name, email, hashed_password, resume_filename, resume_path)
        )

        conn.commit()

        return jsonify({
            "message": "Registration successful"
        }), 201

    except Exception as e:
        if conn:
            conn.rollback()

        print("Registration error:", e)

        return jsonify({
            "message": "Registration failed"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# =====================================
# LOGIN
# =====================================

@app.route("/api/login", methods=["POST"])
def login():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "message": "Email and password required"
        }), 400

    conn = None
    cursor = None

    try:
        conn, cursor = get_cursor_connection()

        cursor.execute(
            "SELECT * FROM users WHERE email = %s",
            (email,)
        )

        user = cursor.fetchone()

        if not user or not check_password_hash(
            user["password"], password
        ):
            return jsonify({
                "message": "Invalid email or password"
            }), 401

        token = create_access_token(
            identity=str(user["id"])
        )

        return jsonify({
            "message": "Login successful",
            "token": token,
            "user": {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
                "role": user.get("role", "job_seeker")
            }
        }), 200

    except Exception as e:
        print("Login error:", e)

        return jsonify({
            "message": "Login failed"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# =====================================
# GET JOBS + SEARCH + FILTER
# =====================================

@app.route("/api/jobs", methods=["GET"])
def get_jobs():

    conn = None
    cursor = None

    try:
        conn, cursor = get_cursor_connection()

        search = request.args.get("search", "").strip()
        location = request.args.get("location", "").strip()
        job_type = request.args.get("job_type", "").strip()

        query = """
            SELECT
                id,
                title,
                company,
                location,
                salary,
                description,
                job_type
            FROM jobs
            WHERE status = 'active'
        """

        params = []

        if search:
            query += """
                AND (
                    title LIKE %s
                    OR company LIKE %s
                    OR description LIKE %s
                )
            """

            value = f"%{search}%"

            params.extend([value, value, value])

        if location:
            query += " AND location LIKE %s"
            params.append(f"%{location}%")

        if job_type:
            query += " AND job_type = %s"
            params.append(job_type)

        query += " ORDER BY id DESC"

        cursor.execute(query, tuple(params))

        jobs = cursor.fetchall()

        return jsonify(jobs), 200

    except Exception as e:
        print("Get jobs error:", e)

        return jsonify({
            "message": "Unable to fetch jobs"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# =====================================
# GET SINGLE JOB DETAILS
# =====================================

@app.route("/api/jobs/<int:job_id>", methods=["GET"])
def get_job_details(job_id):

    conn = None
    cursor = None

    try:
        conn, cursor = get_cursor_connection()

        cursor.execute(
            """
            SELECT
                id,
                title,
                company,
                location,
                salary,
                description,
                job_type
            FROM jobs
            WHERE id = %s AND status = 'active'
            """,
            (job_id,)
        )

        job = cursor.fetchone()

        if not job:
            return jsonify({
                "message": "Job not found"
            }), 404

        return jsonify(job), 200

    except Exception as e:
        print("Job details error:", e)

        return jsonify({
            "message": "Unable to fetch job details"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# =====================================
# APPLY FOR JOB
# =====================================


@app.route("/api/apply", methods=["POST"])
@jwt_required()
def apply_job():

    user_id = int(get_jwt_identity())

    job_id = request.form.get("job_id")
    resume = request.files.get("resume")

    if not job_id:
        return jsonify({"message": "Job ID required"}), 400

    if not resume or resume.filename == "":
        return jsonify({"message": "Please upload your resume"}), 400

    allowed_extensions = {"pdf", "doc", "docx"}
    extension = resume.filename.rsplit(".", 1)[-1].lower()

    if extension not in allowed_extensions:
        return jsonify({
            "message": "Only PDF, DOC and DOCX files are allowed"
        }), 400

    safe_name = secure_filename(resume.filename)

    if not safe_name:
        return jsonify({"message": "Invalid resume filename"}), 400

    unique_filename = f"{uuid.uuid4().hex}_{safe_name}"

    upload_folder = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "uploads",
        "resumes"
    )

    os.makedirs(upload_folder, exist_ok=True)

    conn = None
    cursor = None
    saved_path = os.path.join(upload_folder, unique_filename)

    try:
        conn, cursor = get_cursor_connection()

        cursor.execute(
            "SELECT id FROM jobs WHERE id = %s AND status = 'active'",
            (job_id,)
        )

        if not cursor.fetchone():
            return jsonify({"message": "Job not found"}), 404

        cursor.execute(
            """
            SELECT id FROM applications
            WHERE user_id = %s AND job_id = %s
            """,
            (user_id, job_id)
        )

        if cursor.fetchone():
            return jsonify({
                "message": "Already applied for this job"
            }), 409

        resume.save(saved_path)

        cursor.execute(
            """
            INSERT INTO applications
            (user_id, job_id, resume_filename)
            VALUES (%s, %s, %s)
            """,
            (user_id, job_id, unique_filename)
        )

        conn.commit()

        return jsonify({
            "message": "Application submitted successfully!"
        }), 201

    except Exception as e:
        if conn:
            conn.rollback()

        if os.path.exists(saved_path):
            os.remove(saved_path)

        print("Apply job error:", e)

        return jsonify({
            "message": "Application failed"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# =====================================
# MY APPLICATIONS
# =====================================

@app.route("/api/my-applications", methods=["GET"])
@jwt_required()
def my_applications():

    user_id = int(get_jwt_identity())

    conn = None
    cursor = None

    try:
        conn, cursor = get_cursor_connection()

        cursor.execute(
            """
            SELECT
                applications.id,
                applications.job_id,
                jobs.title,
                jobs.company,
                jobs.location,
                applications.status
            FROM applications
            JOIN jobs
                ON applications.job_id = jobs.id
            WHERE applications.user_id = %s
            ORDER BY applications.id DESC
            """,
            (user_id,)
        )

        applications = cursor.fetchall()

        return jsonify(applications), 200

    except Exception as e:
        print("My applications error:", e)

        return jsonify({
            "message": "Unable to fetch applications"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
# =====================================
# ADMIN DASHBOARD STATISTICS
# =====================================

@app.route("/api/admin/stats", methods=["GET"])
@jwt_required()
@admin_required
def admin_stats():

    conn = None
    cursor = None

    try:
        conn, cursor = get_cursor_connection()

        cursor.execute("SELECT COUNT(*) AS total_users FROM users")
        total_users = cursor.fetchone()["total_users"]

        cursor.execute("SELECT COUNT(*) AS total_jobs FROM jobs")
        total_jobs = cursor.fetchone()["total_jobs"]

        cursor.execute(
            "SELECT COUNT(*) AS total_applications FROM applications"
        )
        total_applications = cursor.fetchone()["total_applications"]

        cursor.execute(
            """SELECT COUNT(*) AS pending_applications FROM applications WHERE status = 'pending'"""
        )
        pending = cursor.fetchone()["pending_applications"]

        return jsonify({
            "total_users": total_users,
            "total_jobs": total_jobs,
            "total_applications": total_applications,
            "pending_applications": pending
        }), 200

    except Exception as e:
        print("Admin stats error:", str (e))
        return jsonify({"message": "Unable to load dashboard"}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# =====================================
# ADMIN - VIEW ALL APPLICATIONS
# =====================================

@app.route("/api/admin/applications", methods=["GET"])
@jwt_required()
@admin_required
def admin_applications():

    conn = None
    cursor = None

    try:
        conn, cursor = get_cursor_connection()

        cursor.execute("""
            SELECT
                applications.id,
                applications.user_id,
                applications.job_id,
                applications.status,
                applications.created_at AS applied_at,
                users.name AS candidate_name,
                users.email AS candidate_email,
                jobs.title AS job_title,
                jobs.company
            FROM applications
            JOIN users
                ON applications.user_id = users.id
            JOIN jobs
                ON applications.job_id = jobs.id
            ORDER BY applications.id DESC
        """)

        applications = cursor.fetchall()

        return jsonify(applications), 200

    except Exception as e:
        print("Admin applications error:", e)
        return jsonify({"message": "Unable to fetch applications"}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
# UPDATE APPLICATION STATUS

@app.route("/api/admin/applications/<int:application_id>/status", methods=["PUT"])
@jwt_required()
@admin_required
def update_application_status(application_id):

    conn = None
    cursor = None

    try:
        data = request.get_json(silent=True) or {}
        status = data.get("status", "")

        if not isinstance(status, str):
            return jsonify({"message": "Invalid status"}), 400

        status = status.strip()

        allowed_statuses = [
            "Pending",
            "Shortlisted",
            "Interview Scheduled",
            "Selected",
            "Rejected"
        ]

        if status not in allowed_statuses:
            return jsonify({"message": "Invalid status"}), 400

        conn, cursor = get_cursor_connection()

        cursor.execute(
            "SELECT id FROM applications WHERE id = %s",
            (application_id,)
        )

        application = cursor.fetchone()

        if not application:
            return jsonify({
                "message": "Application not found"
            }), 404

        cursor.execute(
            """
            UPDATE applications
            SET status = %s
            WHERE id = %s
            """,
            (status, application_id)
        )

        conn.commit()

        return jsonify({
            "message": "Application status updated successfully",
            "status": status
        }), 200

    except Exception as e:
        if conn:
            conn.rollback()

        print("Status Update Error:", str(e))

        return jsonify({
            "message": "Unable to update status"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# =====================================
# HEALTH CHECK
# =====================================

@app.route('/health')
def health():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()      
        cursor.close()
        conn.close()
        return jsonify({"status": "healthy", "database": "connected"})
    except Exception as e:
        return jsonify({"status": "unhealthy", "database": "disconnected", "error": str(e)}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# =====================================
# RUN FLASK APPLICATION
# =====================================
# ==============================
# ADD JOB API
# ==============================

@app.route("/api/admin/jobs", methods=["POST"])
@jwt_required()
@admin_required
def add_job():

    connection = None
    cursor = None

    try:
        data = request.get_json()

        if not data:
            return jsonify({"message": "Invalid job data"}), 400

        title = data.get("title", "").strip()
        company = data.get("company", "").strip()
        location = data.get("location", "").strip()
        salary = data.get("salary", "").strip()
        description = data.get("description", "").strip()
        job_type = data.get("job_type", "Full Time").strip()

        if not title or not company:
            return jsonify({
                "message": "Job title and company are required"
            }), 400

        connection = get_db_connection()
        cursor = connection.cursor()

        sql = """
            INSERT INTO jobs
            (title, company, location, salary, description, job_type, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """

        values = (
            title,
            company,
            location or None,
            salary or None,
            description or None,
            job_type or "Full Time",
            "active"
        )

        cursor.execute(sql, values)
        connection.commit()

        job_id = cursor.lastrowid

        return jsonify({
            "message": "Job added successfully",
            "job_id": job_id
        }), 201

    except Exception as e:

        if connection:
            connection.rollback()

        print("Add Job Error:", str(e))

        return jsonify({
            "message": "Failed to add job"
        }), 500

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

# ==============================
# GET ALL JOBS API
# ==============================

@app.route("/api/admin/jobs", methods=["GET"])
@jwt_required()
@admin_required
def get_admin_jobs():

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT id, title, company, location,
                   salary, description, job_type,
                   status, created_at
            FROM jobs
            ORDER BY id DESC
        """)

        jobs = cursor.fetchall()

        return jsonify({
            "jobs": jobs
        }), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        print("Admin applications error:", repr(e))

        return jsonify({
        "message": "Unable to fetch applications",
        "error": str(e)
    }), 500
    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

# EDIT JOB API
@app.route("/api/admin/jobs/<int:job_id>", methods=["PUT"])
@jwt_required()
@admin_required
def edit_job(job_id):
    connection = None
    cursor = None

    try:
        data = request.get_json() or {}

        title = data.get("title", "").strip()
        company = data.get("company", "").strip()
        location = data.get("location", "").strip()
        salary = data.get("salary", "").strip()
        description = data.get("description", "").strip()
        job_type = data.get("job_type", "Full Time").strip()

        if not title or not company:
            return jsonify({"message": "Title and company are required"}), 400

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE jobs
            SET title=%s, company=%s, location=%s,
                salary=%s, description=%s, job_type=%s
            WHERE id=%s
        """, (
            title, company, location, salary,
            description, job_type, job_id
        ))

        if cursor.rowcount == 0:
            return jsonify({"message": "Job not found"}), 404

        connection.commit()

        return jsonify({"message": "Job updated successfully"}), 200

    except Exception as e:
        if connection:
            connection.rollback()
        print("Edit Job Error:", str(e))
        return jsonify({"message": "Failed to update job"}), 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# DELETE JOB API
@app.route("/api/admin/jobs/<int:job_id>", methods=["DELETE"])
@jwt_required()
@admin_required
def delete_job(job_id):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM jobs WHERE id=%s",
            (job_id,)
        )

        if cursor.rowcount == 0:
            return jsonify({"message": "Job not found"}), 404

        connection.commit()

        return jsonify({"message": "Job deleted successfully"}), 200

    except Exception as e:
        if connection:
            connection.rollback()
        print("Delete Job Error:", str(e))
        return jsonify({"message": "Failed to delete job"}), 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

if __name__ == "__main__":

    app.run(
        "0.0.0.0",
        port=5000,
        debug=True
    )
