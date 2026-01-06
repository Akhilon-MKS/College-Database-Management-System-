# TODO: Implement Role-Based Access Control

## Step 1: Define Permissions and Role Logic
- Add role definitions and permission dictionaries in app.py
- Define viewable_tables and editable_tables for each role

## Step 2: Modify Admin Login
- Update /login route to fetch role from Users table (assume Role column exists)
- Set session['role'] = 'Admin'

## Step 3: Add Student Login Route
- Create /student_login route querying Student table
- Set session['role'] = 'Student', session['user_id'] = student_id

## Step 4: Add Faculty Login Route
- Create /faculty_login route querying Faculty table
- Set session['role'] = 'Faculty', session['user_id'] = faculty_id

## Step 5: Add Permission Checks to Routes
- Add check_permissions function
- Update show_table, add_record, edit_record, delete_record routes with permission checks

## Step 6: Modify Home Route
- Filter tables based on role in home route

## Step 7: Update Templates
- Modify index.html to show only viewable tables
- Modify table.html to conditionally show add/edit/delete buttons

## Step 8: Create New Login Templates
- Create student_login.html (copy of login.html)
- Create faculty_login.html (copy of login.html)

## Step 9: Update Login Template
- Modify login.html to include links to student/faculty login

## Step 10: Test and Followup
- Ensure Password columns exist in Student and Faculty tables
- Test all logins and access controls
