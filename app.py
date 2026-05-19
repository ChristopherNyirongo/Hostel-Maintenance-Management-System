from flask import Flask, render_template, request, redirect, url_for, session, flash
from database import get_connection
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "hmms_secret_key_2024"


# ---------------- HOME ----------------
@app.route('/')
def home():
    return redirect(url_for('login'))


# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        full_name = request.form['full_name']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        year = request.form.get('year_of_study', 1)

        hashed_password = generate_password_hash(password)

        conn = get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute('''
                INSERT INTO Users (full_name, email, password, role)
                VALUES (%s, %s, %s, %s)
            ''', (full_name, email, hashed_password, role))

            user_id = cursor.lastrowid

            if role == "student":
                cursor.execute('''
                    INSERT INTO Student (user_id, year_of_study)
                    VALUES (%s, %s)
                ''', (user_id, year))
            elif role == "admin":
                cursor.execute('INSERT INTO Admin (user_id) VALUES (%s)', (user_id,))
            elif role == "staff":
                cursor.execute('INSERT INTO Staff (user_id) VALUES (%s)', (user_id,))

            conn.commit()
            flash("Registration successful!", "success")
            return redirect(url_for('login'))

        except Exception as e:
            print(e)
            flash("Registration failed.", "error")

        finally:
            conn.close()

    return render_template('register.html')


# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM Users WHERE email=%s', (email,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['user_id']
            session['user_role'] = user['role']
            session['user_name'] = user['full_name']

            if user['role'] == 'student':
                return redirect(url_for('student_dashboard'))
            elif user['role'] == 'staff':
                return redirect(url_for('staff_dashboard'))
            else:
                return redirect(url_for('admin_dashboard'))

        flash("Invalid login details", "error")

    return render_template('login.html')


# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# =========================================================
# STUDENT DASHBOARD
# =========================================================
@app.route('/dashboard/student', methods=['GET', 'POST'])
def student_dashboard():
    if session.get('user_role') != 'student':
        return redirect(url_for('login'))

    if request.method == 'POST':
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute('SELECT student_id FROM Student WHERE user_id=%s', (session['user_id'],))
        student = cursor.fetchone()
        student_id = student['student_id']

        hostel_name = request.form['hostel_name']
        room_number = request.form['room_number']
        issue_description = request.form['issue_description']

        cursor.execute('''
            INSERT INTO Maintenance_Request
            (hostel_name, room_number, issue_description, status, submission_date, student_id)
            VALUES (%s, %s, %s, %s, NOW(), %s)
        ''', (hostel_name, room_number, issue_description, "Pending", student_id))

        conn.commit()
        conn.close()
        flash("Request submitted successfully!", "success")
        return redirect(url_for('student_dashboard'))

    # GET
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute('SELECT student_id FROM Student WHERE user_id=%s', (session['user_id'],))
    student = cursor.fetchone()
    student_id = student['student_id']

    cursor.execute('''
        SELECT
            request_id      AS id,
            hostel_name,
            room_number,
            issue_description,
            status,
            submission_date AS created_at
        FROM Maintenance_Request
        WHERE student_id=%s
        ORDER BY submission_date DESC
    ''', (student_id,))

    data = cursor.fetchall()
    conn.close()

    return render_template("student_dashboard.html", my_requests=data, unread_count=0)


# =========================================================
# STAFF DASHBOARD
# =========================================================
@app.route('/dashboard/staff', methods=['GET', 'POST'])
def staff_dashboard():
    if session.get('user_role') != 'staff':
        return redirect(url_for('login'))

    if request.method == 'POST':
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        req_id = request.form['request_id']
        status = request.form['new_status']

        cursor.execute('''
            UPDATE Maintenance_Request
            SET status=%s
            WHERE request_id=%s
        ''', (status, req_id))

        conn.commit()
        conn.close()
        flash("Status updated!", "success")
        return redirect(url_for('staff_dashboard'))

    # GET
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute('''
        SELECT
            mr.request_id      AS id,
            mr.hostel_name,
            mr.room_number,
            mr.issue_description,
            mr.status,
            mr.submission_date AS created_at,
            u.full_name        AS student_name
        FROM Maintenance_Request mr
        JOIN Student s ON mr.student_id = s.student_id
        JOIN Users u   ON s.user_id = u.user_id
        ORDER BY mr.submission_date DESC
    ''')

    data = cursor.fetchall()
    conn.close()

    return render_template("staff_dashboard.html", assigned_requests=data)


# =========================================================
# ADMIN DASHBOARD
# =========================================================
@app.route('/dashboard/admin', methods=['GET', 'POST'])
def admin_dashboard():
    if session.get('user_role') != 'admin':
        return redirect(url_for('login'))

    if request.method == 'POST':                               # ✅ correct indent
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        req_id   = request.form['request_id']
        staff_id = request.form['staff_id']

        # look up real admin_id (not user_id)
        cursor.execute('SELECT admin_id FROM Admin WHERE user_id=%s', (session['user_id'],))
        admin    = cursor.fetchone()
        admin_id = admin['admin_id']

        cursor.execute('''
            INSERT INTO Task_Assignment
            (priority, assignment_date, due_date, staff_id, admin_id, request_id)
            VALUES (%s, NOW(), DATE_ADD(NOW(), INTERVAL 7 DAY), %s, %s, %s)
        ''', ("Normal", staff_id, admin_id, req_id))

        conn.commit()
        conn.close()
        flash("Task assigned successfully!", "success")
        return redirect(url_for('admin_dashboard'))            # ✅ inside POST block

    # GET — only reached when method is GET
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute('''
        SELECT
            mr.request_id      AS id,
            mr.hostel_name,
            mr.room_number,
            mr.issue_description,
            mr.status,
            mr.submission_date AS created_at,
            u.full_name        AS student_name,
            su.full_name       AS staff_name
        FROM Maintenance_Request mr
        JOIN Student s             ON mr.student_id = s.student_id
        JOIN Users u               ON s.user_id = u.user_id
        LEFT JOIN Task_Assignment ta ON ta.request_id = mr.request_id
        LEFT JOIN Staff st         ON ta.staff_id = st.staff_id
        LEFT JOIN Users su         ON st.user_id = su.user_id
        ORDER BY mr.submission_date DESC
    ''')
    requests = cursor.fetchall()

    cursor.execute('''
        SELECT s.staff_id AS id, u.full_name
        FROM Staff s
        JOIN Users u ON s.user_id = u.user_id
    ''')
    staff = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) AS total FROM Maintenance_Request")
    total_requests = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) AS total FROM Maintenance_Request WHERE status='Pending'")
    total_pending = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) AS total FROM Maintenance_Request WHERE status='In Progress'")
    total_in_progress = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) AS total FROM Maintenance_Request WHERE status='Completed'")
    total_completed = cursor.fetchone()['total']

    cursor.execute('''
        SELECT COUNT(*) AS total FROM Maintenance_Request
        WHERE request_id NOT IN (SELECT request_id FROM Task_Assignment)
    ''')
    total_unassigned = cursor.fetchone()['total']

    cursor.execute('''
        SELECT hostel_name, COUNT(*) AS total
        FROM Maintenance_Request
        GROUP BY hostel_name
    ''')
    requests_per_hostel = cursor.fetchall()

    cursor.execute('SELECT user_id AS id, full_name, email, role FROM Users')
    all_users = cursor.fetchall()

    conn.close()

    return render_template("admin_dashboard.html",
                           all_requests=requests,
                           staff_members=staff,
                           total_requests=total_requests,
                           total_pending=total_pending,
                           total_in_progress=total_in_progress,
                           total_completed=total_completed,
                           total_unassigned=total_unassigned,
                           requests_per_hostel=requests_per_hostel,
                           all_users=all_users)


# =========================================================
# RUN APP
# =========================================================
if __name__ == '__main__':
    app.run(debug=True)