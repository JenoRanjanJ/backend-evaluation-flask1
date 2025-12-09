from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, DateField, SubmitField
from wtforms.validators import DataRequired, Email, Length
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, Student, Admin
from config import Config
import os

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
mail = Mail(app)

class RegistrationForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    phone = StringField('Phone Number', validators=[DataRequired(), Length(min=10, max=20)])
    address = TextAreaField('Address', validators=[DataRequired()])
    date_of_birth = DateField('Date of Birth', validators=[DataRequired()])
    qualification = StringField('Highest Qualification', validators=[DataRequired(), Length(min=2, max=100)])
    submit = SubmitField('Submit Application')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        # Check if email already exists
        existing_student = Student.query.filter_by(email=form.email.data).first()
        if existing_student:
            flash('An application with this email already exists. Please use a different email address.', 'error')
            return render_template('register.html', form=form)

        student = Student(
            name=form.name.data,
            email=form.email.data,
            phone=form.phone.data,
            address=form.address.data,
            date_of_birth=form.date_of_birth.data,
            qualification=form.qualification.data
        )
        try:
            db.session.add(student)
            db.session.commit()

            # Send email notification
            try:
                msg = Message('Application Submitted', recipients=[student.email])
                msg.body = f'Dear {student.name},\n\nYour application has been submitted successfully. We will review it and get back to you soon.\n\nBest regards,\nAdmission Team'
                mail.send(msg)
            except Exception as e:
                print(f"Email sending failed: {e}")
                # Continue without crashing - email is optional

            flash('Application submitted successfully! Check your email for confirmation.', 'success')
            return redirect(url_for('index'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred while submitting your application. Please try again.', 'error')
            print(f"Database error: {e}")
    return render_template('register.html', form=form)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password_hash, password):
            session['admin_id'] = admin.id
            return redirect(url_for('admin_panel'))
        flash('Invalid credentials', 'error')
    return render_template('admin_login.html')

@app.route('/admin/panel')
def admin_panel():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    students = Student.query.all()
    return render_template('admin_panel.html', students=students)

@app.route('/admin/approve/<int:student_id>')
def approve_student(student_id):
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    student = Student.query.get_or_404(student_id)
    student.status = 'approved'
    try:
        db.session.commit()

        # Send approval email
        try:
            msg = Message('Application Approved', recipients=[student.email])
            msg.body = f'Dear {student.name},\n\nCongratulations! Your application has been approved. Welcome to our institution!\n\nBest regards,\nAdmission Team'
            mail.send(msg)
        except Exception as e:
            print(f"Email sending failed: {e}")
            # Continue without crashing - email is optional

        flash(f'Application for {student.name} approved.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while approving the application.', 'error')
        print(f"Database error: {e}")
    return redirect(url_for('admin_panel'))

@app.route('/admin/reject/<int:student_id>')
def reject_student(student_id):
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    student = Student.query.get_or_404(student_id)
    student.status = 'rejected'
    db.session.commit()

    # Send rejection email
    try:
        msg = Message('Application Status', recipients=[student.email])
        msg.body = f'Dear {student.name},\n\nWe regret to inform you that your application has been rejected.\n\nBest regards,\nAdmission Team'
        mail.send(msg)
    except Exception as e:
        print(f"Email sending failed: {e}")
        # Continue without crashing

    flash(f'Application for {student.name} rejected.', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    return redirect(url_for('index'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Create default admin if not exists
        if not Admin.query.filter_by(username=Config.ADMIN_USERNAME).first():
            admin = Admin(username=Config.ADMIN_USERNAME, password_hash=generate_password_hash(Config.ADMIN_PASSWORD))
            db.session.add(admin)
            db.session.commit()
    app.run(debug=True)
