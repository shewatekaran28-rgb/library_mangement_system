from flask import Flask, render_template, request, redirect, session, flash, url_for
from db import get_db_connection
import datetime

app = Flask(__name__)
app.secret_key = 'super_secret_library_key'

# 🔹 Home Page
@app.route('/')
def home():
    if 'user_id' in session:
        if session.get('role') == 'admin':
            return redirect('/admin_dashboard')
        else:
            return redirect('/user_dashboard')
    return render_template("index.html")

# 🔹 Register
@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        if session.get('role') == 'admin':
            return redirect('/admin_dashboard')
        else:
            return redirect('/user_dashboard')
            
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO Users(name, email, password, role) VALUES (%s, %s, %s, %s)",
            (name, email, password, role)
        )

        conn.commit()
        conn.close()

        return redirect('/login')

    return render_template('register.html')

# 🔹 Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        if session.get('role') == 'admin':
            return redirect('/admin_dashboard')
        else:
            return redirect('/user_dashboard')
            
    message = None

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM Users WHERE email=%s AND password=%s",
            (email, password)
        )

        user = cursor.fetchone()
        conn.close()

        if user:
            session['user_id'] = user['user_id']
            session['role'] = user['role']
            session['user_name'] = user['name']

            if user['role'] == 'admin':
                return redirect('/admin_dashboard')
            else:
                return redirect('/user_dashboard')
        else:
            flash("Invalid email or password", "error")

    return render_template('login.html', message=message)
@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect('/login')

# 🔹 Admin Dashboard
@app.route('/admin_dashboard')
def admin_dashboard():
    if 'user_id' not in session or session.get('role') != 'admin':
        flash("Please log in as an administrator to access this page.", "error")
        return redirect('/login')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Total books
    cursor.execute("SELECT COUNT(*) AS total_books FROM Books")
    total_books = cursor.fetchone()['total_books']

    # Total users
    cursor.execute("SELECT COUNT(*) AS total_users FROM Users")
    total_users = cursor.fetchone()['total_users']

    # Books issued
    cursor.execute("SELECT COUNT(*) AS issued FROM Loans")
    issued = cursor.fetchone()['issued']

    # Books returned
    cursor.execute("SELECT COUNT(*) AS returned FROM Loans WHERE return_date IS NOT NULL")
    returned = cursor.fetchone()['returned']

    # Detailed data
    cursor.execute("""
    SELECT Users.name, Books.title, Loans.issue_date, Loans.due_date
    FROM Loans
    JOIN Users ON Loans.user_id = Users.user_id
    JOIN Books ON Loans.book_id = Books.book_id
    """)
    records = cursor.fetchall()

    conn.close()

    return render_template('admin_dashboard.html',
                           total_books=total_books,
                           total_users=total_users,
                           issued=issued,
                           returned=returned,
                           records=records)

@app.route('/user_dashboard')
def user_dashboard():
    if 'user_id' not in session:
        flash("Please log in to view your dashboard.", "error")
        return redirect('/login')
    
    user_id = session['user_id']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT Books.book_id, Books.title, Loans.issue_date, Loans.due_date, Loans.return_date
    FROM Loans
    JOIN Books ON Loans.book_id = Books.book_id
    WHERE Loans.user_id = %s
    """

    cursor.execute(query, (user_id,))
    data = cursor.fetchall()

    conn.close()

    return render_template('user_dashboard.html', data=data)
@app.route('/books')
def books():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    title = request.args.get('title')
    author = request.args.get('author')
    category = request.args.get('category')

    # 👉 Check if any filter is applied
    if title or author or category:
        query = "SELECT * FROM Books WHERE 1=1"
        values = []

        if title:
            query += " AND title LIKE %s"
            values.append(f"%{title}%")

        if author:
            query += " AND author LIKE %s"
            values.append(f"%{author}%")

        if category:
            query += " AND category LIKE %s"
            values.append(f"%{category}%")

        cursor.execute(query, values)

    else:
        # 👉 No filter → show random books
        cursor.execute("SELECT * FROM Books ORDER BY RAND() LIMIT 10")

    books = cursor.fetchall()
    conn.close()

    return render_template('books.html', books=books)
@app.route('/add_book', methods=['GET', 'POST'])
def add_book():
    if 'user_id' not in session or session.get('role') != 'admin':
        flash("Admin access required.", "error")
        return redirect('/login')

    if request.method == 'POST':
        title = request.form['title']
        author = request.form['author']
        category = request.form['category']
        quantity = request.form['quantity']
        image = request.form['image']

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO Books(title, author, category, quantity, image) VALUES (%s, %s, %s, %s, %s)",
            (title, author, category, quantity, image)
        )

        conn.commit()
        conn.close()

        return redirect('/admin_dashboard')

    return render_template('add_book.html')

@app.route('/borrow/<int:book_id>')
def borrow_book(book_id):
    if 'user_id' not in session:
        flash("Please log in to borrow books.", "error")
        return redirect('/login')
        
    user_id = session['user_id']
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT quantity FROM Books WHERE book_id = %s", (book_id,))
    book = cursor.fetchone()
    
    if book and book['quantity'] > 0:
        issue_date = datetime.date.today()
        due_date = issue_date + datetime.timedelta(days=14)
        
        cursor.execute(
            "INSERT INTO Loans (user_id, book_id, issue_date, due_date) VALUES (%s, %s, %s, %s)",
            (user_id, book_id, issue_date, due_date)
        )
        
        cursor.execute("UPDATE Books SET quantity = quantity - 1 WHERE book_id = %s", (book_id,))
        conn.commit()
        flash("Book borrowed successfully!", "success")
    else:
        flash("Sorry, this book is currently unavailable.", "error")
        
    conn.close()
    return redirect('/user_dashboard')

@app.route('/return/<int:book_id>')
def return_book(book_id):
    if 'user_id' not in session:
        flash("Please log in to return books.", "error")
        return redirect('/login')
        
    user_id = session['user_id']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    return_date = datetime.date.today()
    
    # Update loan
    cursor.execute(
        "UPDATE Loans SET return_date = %s WHERE user_id = %s AND book_id = %s AND return_date IS NULL LIMIT 1",
        (return_date, user_id, book_id)
    )
    
    if cursor.rowcount > 0:
        cursor.execute("UPDATE Books SET quantity = quantity + 1 WHERE book_id = %s", (book_id,))
        conn.commit()
        flash("Book returned successfully!", "success")
    else:
        flash("Could not process return. Was it already returned?", "error")
        
    conn.close()
    return redirect('/user_dashboard')

if __name__ == "__main__":
    app.run(debug=True)