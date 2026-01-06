from flask import Flask, render_template, request, redirect, url_for, session, abort
import MySQLdb
import MySQLdb.cursors

app = Flask(__name__)
app.secret_key = 'admin123'

def get_db_conn():
    return MySQLdb.connect(
        host="localhost",
        user="root",
        passwd="root",
        db="collage"
    )

tables = [
    "Student", "Faculty", "Department", "Course",
    "Enrollment", "Attendance", "Examination", "Exam_Result"
]

# Role-based permissions
permissions = {
    'Admin': {
        'viewable_tables': tables,
        'editable_tables': tables
    },
    'Faculty': {
        'viewable_tables': tables,
        'editable_tables': ["Student", "Attendance", "Examination", "Exam_Result"]
    },
    'Student': {
        'viewable_tables': ["Student", "Attendance", "Examination", "Exam_Result"],
        'editable_tables': []
    }
}

def check_permissions(table, action, role):
    if not role:
        return False
    if action == 'view':
        return table in permissions[role]['viewable_tables']
    elif action in ['add', 'edit', 'delete']:
        return table in permissions[role]['editable_tables']
    return False

# ---------------- Login / Logout ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    msg = ''
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Users WHERE Username=%s AND Password=%s", (username, password))
        account = cursor.fetchone()
        cursor.close()
        conn.close()
        if account:
            session['loggedin'] = True
            session['username'] = username
            if username.startswith('faculty'):
                session['role'] = 'Faculty'
                session['user_id'] = username.replace('faculty', '')
            elif username.startswith('student'):
                session['role'] = 'Student'
                session['user_id'] = username.replace('student', '')
            else:
                session['role'] = 'Admin'
                session['user_id'] = None
            return redirect(url_for('home'))
        else:
            msg = 'Incorrect username or password!'
    return render_template('login.html', msg=msg)

@app.route('/student_login', methods=['GET', 'POST'])
def student_login():
    msg = ''
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Users WHERE Username=%s AND Password=%s", (username, password))
        account = cursor.fetchone()
        cursor.close()
        conn.close()
        if account and username.startswith('student'):
            session['loggedin'] = True
            session['username'] = username
            session['role'] = 'Student'
            # Extract student ID from username (e.g., student1 -> 1001)
            session['user_id'] = int(username.replace('student', '')) + 1000
            return redirect(url_for('home'))
        else:
            msg = 'Incorrect username or password!'
    return render_template('student_login.html', msg=msg)

@app.route('/faculty_login', methods=['GET', 'POST'])
def faculty_login():
    msg = ''
    if request.method == 'POST':
        faculty_id = request.form['faculty_id']
        password = request.form['password']
        conn = get_db_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Faculty WHERE Faculty_ID=%s AND Password=%s", (faculty_id, password))
        account = cursor.fetchone()
        cursor.close()
        conn.close()
        if account:
            session['loggedin'] = True
            session['username'] = f"Faculty {faculty_id}"
            session['role'] = 'Faculty'
            session['user_id'] = faculty_id
            return redirect(url_for('home'))
        else:
            msg = 'Incorrect faculty ID or password!'
    return render_template('faculty_login.html', msg=msg)

@app.route('/logout')
def logout():
    session.pop('loggedin', None)
    session.pop('username', None)
    session.pop('role', None)
    session.pop('user_id', None)
    return redirect(url_for('login'))

# ---------------- Home ----------------
@app.route('/')
def home():
    if not session.get('loggedin'):
        return redirect(url_for('login'))
    role = session.get('role')
    viewable_tables = permissions[role]['viewable_tables']
    return render_template('index.html', tables=viewable_tables, username=session.get('username'), role=role)

# ---------------- Show Table ----------------
@app.route('/table/<table>')
def show_table(table):
    if not session.get('loggedin'):
        return redirect(url_for('login'))
    # validate table name to avoid SQL injection via the URL
    if table not in tables:
        abort(404)

    role = session.get('role')
    if not check_permissions(table, 'view', role):
        abort(403)

    conn = get_db_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"SHOW COLUMNS FROM `{table}`")
            columns_info = cursor.fetchall()
            columns = [col[0] for col in columns_info]

            # find primary key and its index
            pk_list = [col[0] for col in columns_info if col[3] == 'PRI']
            if not pk_list:
                primary_key = None
                pk_index = None
            else:
                primary_key = pk_list[0]
                pk_index = columns.index(primary_key)

            # Filter data for students
            if role == 'Student' and table.lower() == 'student':
                user_id = session.get('user_id')
                cursor.execute(f"SELECT * FROM `{table}` WHERE `{primary_key}`=%s", (user_id,))
            elif role == 'Student' and table.lower() == 'attendance':
                user_id = session.get('user_id')
                cursor.execute(f"SELECT * FROM `{table}` WHERE Student_ID=%s", (user_id,))
            elif role == 'Student' and table.lower() == 'exam_result':
                user_id = session.get('user_id')
                cursor.execute(f"SELECT * FROM `{table}` WHERE Student_ID=%s", (user_id,))
            elif role == 'Student' and table.lower() == 'examination':
                user_id = session.get('user_id')
                cursor.execute(f"SELECT * FROM `{table}` WHERE Course_ID IN (SELECT Course_ID FROM Enrollment WHERE Student_ID=%s)", (user_id,))
            else:
                cursor.execute(f"SELECT * FROM `{table}`")
            data = cursor.fetchall()
    finally:
        conn.close()

    can_edit = check_permissions(table, 'edit', role)
    return render_template('table.html', table=table, columns=columns, data=data, primary_key=primary_key, pk_index=pk_index, username=session.get('username'), can_edit=can_edit)

# ---------------- Add Record ----------------
@app.route('/table/<table>/add', methods=['GET', 'POST'])
def add_record(table):
    if not session.get('loggedin'):
        return redirect(url_for('login'))
    # validate table name
    if table not in tables:
        abort(404)

    role = session.get('role')
    if not check_permissions(table, 'add', role):
        abort(403)

    conn = get_db_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"SHOW COLUMNS FROM `{table}`")
            columns_info = cursor.fetchall()
            # exclude auto_increment columns more safely
            columns = [col[0] for col in columns_info if 'auto_increment' not in (col[5] or '')]

            if request.method == 'POST':
                values = [request.form.get(col) for col in columns]
                placeholders = ", ".join(["%s"] * len(values))
                sql = f"INSERT INTO `{table}` ({', '.join([f'`{c}`' for c in columns])}) VALUES ({placeholders})"
                cursor.execute(sql, values)
                conn.commit()
                return redirect(url_for('show_table', table=table))
    finally:
        conn.close()

    return render_template('add_record.html', table=table, columns=columns, username=session.get('username'))

# ---------------- Edit Record ----------------
@app.route('/table/<table>/edit/<pk>', methods=['GET', 'POST'])
def edit_record(table, pk):
    if not session.get('loggedin'):
        return redirect(url_for('login'))
    # validate table name
    if table not in tables:
        abort(404)

    role = session.get('role')
    if not check_permissions(table, 'edit', role):
        abort(403)

    conn = get_db_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"SHOW COLUMNS FROM `{table}`")
            columns_info = cursor.fetchall()
            columns = [col[0] for col in columns_info]
            pk_list = [col[0] for col in columns_info if col[3] == 'PRI']
            if not pk_list:
                # no primary key - can't edit by pk; redirect back
                return redirect(url_for('show_table', table=table))
            primary_key = pk_list[0]

            if request.method == 'POST':
                values = [request.form.get(col) for col in columns if col != primary_key]
                set_clause = ", ".join([f"`{col}`=%s" for col in columns if col != primary_key])
                sql = f"UPDATE `{table}` SET {set_clause} WHERE `{primary_key}`=%s"
                cursor.execute(sql, values + [pk])
                conn.commit()
                return redirect(url_for('show_table', table=table))

            cursor.execute(f"SELECT * FROM `{table}` WHERE `{primary_key}`=%s", (pk,))
            row = cursor.fetchone()
    finally:
        conn.close()

    return render_template('edit_record.html', table=table, columns=columns, row=row, primary_key=primary_key, username=session.get('username'))

# ---------------- Delete Record ----------------
# ---------------- Delete Record (with manual cascading) ----------------
@app.route('/table/<table>/delete/<pk>')
def delete_record(table, pk):
    if not session.get('loggedin'):
        return redirect(url_for('login'))

    try:
        # validate table name
        if table not in tables:
            abort(404)

        role = session.get('role')
        if not check_permissions(table, 'delete', role):
            abort(403)

        conn = get_db_conn()
        try:
            with conn.cursor() as cursor:
                # Manual cascading for Student
                if table.lower() == 'student':
                    cursor.execute("DELETE FROM Attendance WHERE Student_ID=%s", (pk,))
                    cursor.execute("DELETE FROM Enrollment WHERE Student_ID=%s", (pk,))
                    cursor.execute("DELETE FROM Exam_Result WHERE Student_ID=%s", (pk,))

                # Manual cascading for Faculty
                elif table.lower() == 'faculty':
                    cursor.execute("UPDATE Department SET Head_of_Department=NULL WHERE Head_of_Department=%s", (pk,))
                    cursor.execute("DELETE FROM Examination WHERE Faculty_ID=%s", (pk,))

                # Manual cascading for Department
                elif table.lower() == 'department':
                    cursor.execute("UPDATE Course SET Department_ID=NULL WHERE Department_ID=%s", (pk,))

                # Manual cascading for Course
                elif table.lower() == 'course':
                    cursor.execute("DELETE FROM Enrollment WHERE Course_ID=%s", (pk,))
                    cursor.execute("DELETE FROM Examination WHERE Course_ID=%s", (pk,))

                # Determine primary key dynamically
                cursor.execute(f"SHOW COLUMNS FROM `{table}`")
                columns_info = cursor.fetchall()
                pk_list = [col[0] for col in columns_info if col[3] == 'PRI']
                if not pk_list:
                    abort(400, description="Table has no primary key")
                primary_key = pk_list[0]

                # Delete the main record
                cursor.execute(f"DELETE FROM `{table}` WHERE `{primary_key}`=%s", (pk,))
                conn.commit()
        finally:
            conn.close()

        return redirect(url_for('show_table', table=table))

    except Exception as e:
        return f"Error: {str(e)}"


if __name__ == '__main__':
    app.run(debug=True)