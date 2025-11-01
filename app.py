from flask import Flask, render_template, request, redirect, url_for, session, flash
from models import db, Violation, Admin
import qrcode, io, base64

app = Flask(__name__)
app.secret_key = 'supersecretkey'  # Change this for production
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

with app.app_context():
    db.create_all()
    # Create default admin if not exists
    if not Admin.query.first():
        admin = Admin(username='admin')
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()

# ---------------------- LOGIN SYSTEM -----------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        admin = Admin.query.filter_by(username=username).first()
        if admin and admin.check_password(password):
            session['admin'] = username
            flash("Login successful!", "success")
            return redirect(url_for('view_violations'))
        else:
            flash("Invalid username or password", "danger")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('admin', None)
    flash("Logged out successfully", "info")
    return redirect(url_for('login'))

# ---------------------- ROUTES ------------------------------
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/add', methods=['GET', 'POST'])
def add_violation():
    if 'admin' not in session:
        flash("Login required!", "warning")
        return redirect(url_for('login'))

    if request.method == 'POST':
        # Fetch form data
        vehicle_number = request.form['vehicle_number']
        violation_types = request.form.getlist('violation_type[]')
        fine_amounts = request.form.getlist('fine_amount[]')
        location = request.form['location']
        date = request.form['date']

        # Save each violation for same vehicle
        for i in range(len(violation_types)):
            v = Violation(vehicle_number=vehicle_number,
                          violation_type=violation_types[i],
                          location=location,
                          date=date,
                          fine_amount=fine_amounts[i])
            db.session.add(v)
            db.session.commit()

            # Generate QR for each record
            url = request.host_url + 'status/' + str(v.id)
            qr_img = qrcode.make(url)
            buffer = io.BytesIO()
            qr_img.save(buffer, format="PNG")
            qr_code_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
            v.qr_code = qr_code_b64
            db.session.commit()

        flash("Violations added successfully for " + vehicle_number, "success")
        return redirect(url_for('view_violations'))

    return render_template('add_violation.html')

@app.route('/view')
def view_violations():
    if 'admin' not in session:
        flash("Login required!", "warning")
        return redirect(url_for('login'))
    data = Violation.query.all()
    return render_template('view_violations.html', data=data)

@app.route('/update/<int:id>')
def update_status(id):
    if 'admin' not in session:
        flash("Login required!", "warning")
        return redirect(url_for('login'))
    record = Violation.query.get(id)
    record.status = "Paid"
    db.session.commit()
    flash("Status updated to Paid!", "info")
    return redirect(url_for('view_violations'))

@app.route('/delete/<int:id>', methods=['POST'])
def delete_violation(id):
    if 'admin' not in session:
        flash("Please login first!", "warning")
        return redirect(url_for('login'))

    violation = Violation.query.get(id)
    if not violation:
        flash("Violation not found.", "danger")
        return redirect(url_for('view_violations'))

    db.session.delete(violation)
    db.session.commit()
    flash(f"Violation ID {id} deleted successfully.", "success")
    return redirect(url_for('view_violations'))

@app.route('/status/<int:id>')
def status(id):
    record = Violation.query.get_or_404(id)
    return render_template('status.html', record=record)

if __name__ == '__main__':
    app.run(debug=True)
