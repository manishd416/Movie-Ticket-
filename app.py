from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from pymongo import MongoClient
import uuid
import os

app = Flask(__name__)

# Security & Config
app.secret_key = 'moviemagic_secret_key'

# MongoDB Configuration
MONGO_URI = "mongodb+srv://manishdms06_db_user:manish@cluster0.ltfhcnw.mongodb.net/MovieMagic?retryWrites=true&w=majority"
DB_NAME = "MovieMagic"

# MongoDB Connection
try:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    client.admin.command('ping')
    db = client[DB_NAME]
    print("✓ Connected to MongoDB Atlas successfully")
except Exception as e:
    print(f"✗ MongoDB Connection Error: {e}")
    db = None

# Collections
users_collection = db['users'] if db is not None else None
bookings_collection = db['bookings'] if db is not None else None
movies_collection = db['movies'] if db is not None else None


def send_email(booking):
    try:
        msg = f"Hello {booking['user_name']},\n\nYour booking for {booking['movie_name']} is confirmed!\nBooking ID: {booking['booking_id']}\nSeats: {booking['seats']}\nAmount Paid: Rs. {booking['amount_paid']}\n\nEnjoy the show!"
        print(f"Email would be sent to {booking['booked_by']}: {msg}")
        return True
    except Exception as e:
        print(f"Email Error: {e}")
        return False


# --- ROUTES ---

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form['email']
        password = generate_password_hash(request.form['password'])
        name = request.form['name']

        try:
            if users_collection.find_one({'email': email}):
                flash('Email already registered', 'danger')
                return redirect(url_for('signup'))

            users_collection.insert_one({
                'id': str(uuid.uuid4()),
                'name': name,
                'email': email,
                'password': password,
                'theme': 'dark'
            })

            flash('Account created! Please login.', 'success')
            return redirect(url_for('login'))

        except Exception:
            flash('Error creating account', 'danger')

    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        # Admin login
        if email == "admin@moviemagic.com" and password == "admin123":
            session['user'] = {
                'name': 'Administrator',
                'email': email,
                'is_admin': True,
                'theme': 'dark'
            }
            return redirect(url_for('admin_dashboard'))

        try:
            user = users_collection.find_one({'email': email})

            if user and check_password_hash(user['password'], password):
                session['user'] = {
                    'name': user['name'],
                    'email': user['email'],
                    'theme': user.get('theme', 'dark')
                }
                return redirect(url_for('dashboard'))

            flash('Invalid credentials', 'danger')

        except Exception:
            flash('Login error', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('index'))


# --- DASHBOARD ---

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))

    try:
        movies = list(movies_collection.find())
    except Exception:
        movies = []

    return render_template('dashboard.html', movies=movies)


@app.route('/movie/<movie_id>')
def movie_details(movie_id):
    if 'user' not in session:
        return redirect(url_for('login'))

    try:
        movie = movies_collection.find_one({'movie_id': movie_id})

        if not movie:
            flash('Movie not found', 'danger')
            return redirect(url_for('dashboard'))

        return render_template('movie_details.html', movie=movie)

    except Exception:
        flash('Error loading movie', 'danger')
        return redirect(url_for('dashboard'))


# --- BOOKING ---

@app.route('/booking')
def booking():
    if 'user' not in session:
        return redirect(url_for('login'))

    return render_template(
        'booking.html',
        movie=request.args.get('movie'),
        theater=request.args.get('theater'),
        address=request.args.get('address'),
        price=request.args.get('price')
    )


@app.route('/payment', methods=['POST'])
def payment():
    if 'user' not in session:
        return redirect(url_for('login'))

    return render_template('payment.html', booking_details=request.form)


@app.route('/confirm_booking', methods=['POST'])
def confirm_booking():
    if 'user' not in session:
        return redirect(url_for('login'))

    data = request.form

    try:
        booking_id = f"MM-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}"
        fake_payment_id = f"PAY-{str(uuid.uuid4())[:12].upper()}"

        booking_item = {
            'booking_id': booking_id,
            'movie_name': data.get('movie'),
            'theater': data.get('theater'),
            'date': data.get('date'),
            'time': data.get('time'),
            'seats': data.get('seats'),
            'amount_paid': data.get('amount'),
            'address': data.get('address'),
            'booked_by': session['user']['email'],
            'user_name': session['user']['name'],
            'payment_id': fake_payment_id,
            'booking_time': datetime.now().isoformat()
        }

        bookings_collection.insert_one(booking_item)
        send_email(booking_item)

        return render_template('confirmation.html', booking=booking_item)

    except Exception as e:
        print(e)
        flash('Booking failed.', 'danger')
        return redirect(url_for('dashboard'))


# --- PROFILE ---

@app.route('/profile')
def profile():
    if 'user' not in session:
        return redirect(url_for('login'))

    user_email = session['user']['email']
    user_bookings = []
    user_info = {}

    try:
        user_info = users_collection.find_one({'email': user_email})

        if not user_info:
            user_info = session['user']

        user_bookings = list(bookings_collection.find({'booked_by': user_email}))

    except Exception:
        pass

    return render_template('profile.html', user=user_info, bookings=user_bookings)


@app.route('/update_profile', methods=['POST'])
def update_profile():
    if 'user' not in session:
        return redirect(url_for('login'))

    user_email = session['user']['email']

    try:
        # Gather all form data
        update_data = {
            'mobile': request.form.get('mobile', ''),
            'first_name': request.form.get('first_name', ''),
            'last_name': request.form.get('last_name', ''),
            'birthday': request.form.get('birthday', ''),
            'theme': request.form.get('theme', 'dark'),
            'gender': request.form.get('gender', ''),
            'married': request.form.get('married', '')
        }

        # Update user in database
        result = users_collection.update_one(
            {'email': user_email},
            {'$set': update_data}
        )

        # Update session with new theme
        session['user']['theme'] = update_data['theme']
        session['user']['name'] = f"{update_data['first_name']} {update_data['last_name']}".strip() or session['user']['name']
        session.modified = True

        if result.modified_count > 0 or result.matched_count > 0:
            flash('Profile updated successfully!', 'success')
        else:
            flash('No changes made to profile', 'info')

    except Exception as e:
        print(f"Error updating profile: {e}")
        flash('Error updating profile', 'danger')

    return redirect(url_for('profile'))


# --- ADMIN ---

@app.route('/admin')
def admin_dashboard():
    if 'user' not in session or not session.get('user', {}).get('is_admin'):
        return redirect(url_for('login'))

    try:
        movies = list(movies_collection.find())

        # Convert ObjectId to string
        for movie in movies:
            movie['_id'] = str(movie['_id'])

    except Exception:
        movies = []

    return render_template('admin.html', movies=movies)


@app.route('/add_movie', methods=['POST'])
def add_movie():
    if 'user' not in session or not session.get('user', {}).get('is_admin'):
        return redirect(url_for('login'))

    try:
        movie_item = {
            'movie_id': str(uuid.uuid4()),
            'title': request.form['title'],
            'genre': request.form['genre'],
            'language': request.form['language'],
            'duration': request.form['duration'],
            'image': request.form['image'],
            'trailer': request.form['trailer'],
            'price': float(request.form.get('price', 0)),
            'rating': float(request.form.get('rating', 0)),
            'theater': request.form['theater'],
            'address': request.form['address'],
            'description': request.form['description']
        }

        movies_collection.insert_one(movie_item)
        flash('Movie added successfully!', 'success')

    except Exception as e:
        print(e)
        flash('Error adding movie', 'danger')

    return redirect(url_for('admin_dashboard'))


@app.route('/delete_movie/<movie_id>')
def delete_movie(movie_id):
    if 'user' not in session or not session.get('user', {}).get('is_admin'):
        return redirect(url_for('login'))

    try:
        movies_collection.delete_one({'movie_id': movie_id})
        flash('Movie deleted', 'success')

    except Exception:
        flash('Error deleting movie', 'danger')

    return redirect(url_for('admin_dashboard'))


@app.route('/edit_movie/<movie_id>', methods=['POST'])
def edit_movie(movie_id):
    if 'user' not in session or not session.get('user', {}).get('is_admin'):
        return redirect(url_for('login'))

    try:
        # Update the movie with new data
        update_data = {
            'title': request.form['title'],
            'genre': request.form['genre'],
            'language': request.form['language'],
            'duration': request.form['duration'],
            'image': request.form['image'],
            'trailer': request.form['trailer'],
            'price': float(request.form.get('price', 0)),
            'rating': float(request.form.get('rating', 0)),
            'theater': request.form['theater'],
            'address': request.form['address'],
            'description': request.form['description']
        }

        result = movies_collection.update_one(
            {'movie_id': movie_id},
            {'$set': update_data}
        )

        if result.modified_count > 0:
            flash('Movie updated successfully!', 'success')
        else:
            flash('No changes made to movie', 'info')

    except Exception as e:
        print(f"Error updating movie: {e}")
        flash('Error updating movie', 'danger')

    return redirect(url_for('admin_dashboard'))


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)