#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小图钉 · 托管班助手 - 网页版 (Flask + SQLite)
部署到 Render.com 等平台即可公网访问
"""

import os
import sqlite3
import datetime
import secrets
import json

from flask import Flask, render_template, request, jsonify, session, redirect, url_for, g
from werkzeug.security import generate_password_hash, check_password_hash

# ===================== 初始化 =====================
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads', 'homework')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tuoding.db')


# ===================== 数据库层 =====================
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    cur = db.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'teacher',
        student_id INTEGER,
        created_at TEXT DEFAULT (datetime('now', 'localtime'))
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        grade TEXT,
        parent_wechat TEXT,
        notes TEXT,
        created_at TEXT DEFAULT (datetime('now', 'localtime'))
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT DEFAULT (datetime('now', 'localtime')),
        UNIQUE(student_id, date)
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS homework (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        notes TEXT,
        feedback_text TEXT,
        photo_urls TEXT,
        created_at TEXT DEFAULT (datetime('now', 'localtime'))
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS activities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        theme TEXT,
        style TEXT,
        caption_text TEXT,
        photo_urls TEXT,
        created_at TEXT DEFAULT (datetime('now', 'localtime'))
    )""")

    # 数据库迁移
    cur.execute("PRAGMA table_info(homework)")
    columns = [row[1] for row in cur.fetchall()]
    if 'photo_urls' not in columns:
        cur.execute("ALTER TABLE homework ADD COLUMN photo_urls TEXT")

    try:
        cur.execute(
            'INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
            ('admin', generate_password_hash('admin123', method='pbkdf2:sha256'), 'admin')
        )
        db.commit()
    except sqlite3.IntegrityError:
        pass
    db.commit()


with app.app_context():
    init_db()


# ===================== 认证装饰器 =====================
def login_required(roles=None):
    def decorator(f):
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                return jsonify({'error': '请先登录'}), 401
            if roles:
                db = get_db()
                cur = db.cursor()
                cur.execute('SELECT role FROM users WHERE id=?', (session['user_id'],))
                user = cur.fetchone()
                if not user or user['role'] not in roles:
                    return jsonify({'error': '权限不足'}), 403
            return f(*args, **kwargs)
        wrapper.__name__ = f.__name__
        return wrapper
    return decorator


# ===================== 路由 =====================
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    return render_template('index.html')


@app.route('/login')
def login_page():
    if 'user_id' in session:
        return redirect(url_for('index'))
    return render_template('login.html')


@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json(force=True)
    username = data.get('username', '').strip()
    password = data.get('password', '')
    db = get_db()
    cur = db.cursor()
    cur.execute('SELECT * FROM users WHERE username=?', (username,))
    user = cur.fetchone()
    if not user or not check_password_hash(user['password_hash'], password):
        return jsonify({'error': '用户名或密码错误'}), 401
    session['user_id'] = user['id']
    session['username'] = user['username']
    session['role'] = user['role']
    return jsonify({'ok': True, 'role': user['role']})


@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({'ok': True})


@app.route('/api/me')
def api_me():
    if 'user_id' not in session:
        return jsonify({'logged_in': False})
    return jsonify({
        'logged_in': True,
        'user_id': session['user_id'],
        'username': session['username'],
        'role': session['role']
    })


# ===================== API: 学生管理 =====================
@app.route('/api/students', methods=['GET'])
@login_required()
def api_get_students():
    db = get_db()
    cur = db.cursor()
    if session['role'] == 'parent':
        cur.execute('SELECT student_id FROM users WHERE id=?', (session['user_id'],))
        user = cur.fetchone()
        if not user or not user['student_id']:
            return jsonify([])
        cur.execute('SELECT * FROM students WHERE id=?', (user['student_id'],))
    else:
        cur.execute('SELECT * FROM students ORDER BY name')
    return jsonify([dict(r) for r in cur.fetchall()])


@app.route('/api/students', methods=['POST'])
@login_required(roles=['admin', 'teacher'])
def api_add_student():
    data = request.get_json(force=True)
    name = data.get('name', '').strip()
    if not name:
        return jsonify({'error': '姓名不能为空'}), 400
    db = get_db()
    cur = db.cursor()
    cur.execute(
        'INSERT INTO students (name, grade, parent_wechat, notes) VALUES (?, ?, ?, ?)',
        (name, data.get('grade', ''), data.get('parent_wechat', ''), data.get('notes', ''))
    )
    db.commit()
    return jsonify({'ok': True, 'id': cur.lastrowid})


@app.route('/api/students/<int:sid>', methods=['PUT'])
@login_required(roles=['admin', 'teacher'])
def api_update_student(sid):
    data = request.get_json(force=True)
    db = get_db()
    cur = db.cursor()
    cur.execute(
        'UPDATE students SET name=?, grade=?, parent_wechat=?, notes=? WHERE id=?',
        (data.get('name', ''), data.get('grade', ''), data.get('parent_wechat', ''), data.get('notes', ''), sid)
    )
    db.commit()
    return jsonify({'ok': True})


@app.route('/api/students/<int:sid>', methods=['DELETE'])
@login_required(roles=['admin', 'teacher'])
def api_delete_student(sid):
    db = get_db()
    cur = db.cursor()
    cur.execute('DELETE FROM students WHERE id=?', (sid,))
    cur.execute('DELETE FROM attendance WHERE student_id=?', (sid,))
    cur.execute('DELETE FROM homework WHERE student_id=?', (sid,))
    db.commit()
    return jsonify({'ok': True})


# ===================== API: 考勤 =====================
@app.route('/api/attendance', methods=['GET'])
@login_required()
def api_get_attendance():
    date = request.args.get('date', datetime.date.today().isoformat())
    db = get_db()
    cur = db.cursor()
    if session['role'] == 'parent':
        cur.execute('SELECT student_id FROM users WHERE id=?', (session['user_id'],))
        user = cur.fetchone()
        if not user or not user['student_id']:
            return jsonify([])
        cur.execute('SELECT * FROM attendance WHERE date=? AND student_id=?', (date, user['student_id']))
    else:
        cur.execute('SELECT * FROM attendance WHERE date=?', (date,))
    return jsonify([dict(r) for r in cur.fetchall()])


@app.route('/api/attendance', methods=['POST'])
@login_required(roles=['admin', 'teacher'])
def api_set_attendance():
    data = request.get_json(force=True)
    student_id = data.get('student_id')
    date = data.get('date', datetime.date.today().isoformat())
    status = data.get('status', '')
    db = get_db()
    cur = db.cursor()
    cur.execute('SELECT id FROM attendance WHERE student_id=? AND date=?', (student_id, date))
    existing = cur.fetchone()
    if existing:
        cur.execute('UPDATE attendance SET status=? WHERE id=?', (status, existing['id']))
    else:
        cur.execute(
            'INSERT INTO attendance (student_id, date, status) VALUES (?, ?, ?)',
            (student_id, date, status)
        )
    db.commit()
    return jsonify({'ok': True})


# ===================== API: 作业反馈 =====================
@app.route('/api/homework', methods=['GET'])
@login_required()
def api_get_homework():
    date = request.args.get('date', '')
    db = get_db()
    cur = db.cursor()
    if session['role'] == 'parent':
        cur.execute('SELECT student_id FROM users WHERE id=?', (session['user_id'],))
        user = cur.fetchone()
        if not user or not user['student_id']:
            return jsonify([])
        cur.execute('''SELECT h.*, s.name as student_name FROM homework h
                     LEFT JOIN students s ON h.student_id=s.id
                     WHERE h.student_id=? ORDER BY h.id DESC LIMIT 20''', (user['student_id'],))
    else:
        if date:
            cur.execute('''SELECT h.*, s.name as student_name FROM homework h
                         LEFT JOIN students s ON h.student_id=s.id
                         WHERE h.date=? ORDER BY h.id DESC''', (date,))
        else:
            cur.execute('''SELECT h.*, s.name as student_name FROM homework h
                         LEFT JOIN students s ON h.student_id=s.id
                         ORDER BY h.id DESC LIMIT 50''')
    return jsonify([dict(r) for r in cur.fetchall()])


@app.route('/api/homework', methods=['POST'])
@login_required(roles=['admin', 'teacher'])
def api_add_homework():
    student_id = request.form.get('student_id')
    date = request.form.get('date', datetime.date.today().isoformat())
    notes = request.form.get('notes', '')
    feedback_text = request.form.get('feedback_text', '')

    photo_urls = []
    if 'photos' in request.files:
        photos = request.files.getlist('photos')
        for photo in photos:
            if photo and photo.filename:
                ext = os.path.splitext(photo.filename)[1]
                filename = f"{student_id}_{date}_{secrets.token_hex(8)}{ext}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                photo.save(filepath)
                photo_urls.append(f"/static/uploads/homework/{filename}")

    db = get_db()
    cur = db.cursor()
    cur.execute(
        'INSERT INTO homework (student_id, date, notes, feedback_text, photo_urls) VALUES (?, ?, ?, ?, ?)',
        (student_id, date, notes, feedback_text, json.dumps(photo_urls))
    )
    db.commit()
    return jsonify({'ok': True, 'id': cur.lastrowid})


# ===================== API: 活动记录 =====================
@app.route('/api/activities', methods=['GET'])
@login_required()
def api_get_activities():
    db = get_db()
    cur = db.cursor()
    cur.execute('SELECT * FROM activities ORDER BY id DESC LIMIT 20')
    rows = cur.fetchall()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d['photo_urls'] = json.loads(d['photo_urls']) if d['photo_urls'] else []
        except Exception:
            d['photo_urls'] = []
        result.append(d)
    return jsonify(result)


@app.route('/api/activities', methods=['POST'])
@login_required(roles=['admin', 'teacher'])
def api_add_activity():
    data = request.get_json(force=True)
    db = get_db()
    cur = db.cursor()
    cur.execute(
        'INSERT INTO activities (date, theme, style, caption_text, photo_urls) VALUES (?, ?, ?, ?, ?)',
        (
            data.get('date', datetime.date.today().isoformat()),
            data.get('theme', ''),
            data.get('style', ''),
            data.get('caption_text', ''),
            json.dumps(data.get('photo_urls', []))
        )
    )
    db.commit()
    return jsonify({'ok': True, 'id': cur.lastrowid})


# ===================== API: 用户管理 =====================
@app.route('/api/users', methods=['GET'])
@login_required(roles=['admin'])
def api_get_users():
    db = get_db()
    cur = db.cursor()
    cur.execute('''SELECT u.id, u.username, u.role, u.student_id, s.name as student_name
                 FROM users u LEFT JOIN students s ON u.student_id = s.id
                 ORDER BY u.id''')
    return jsonify([dict(r) for r in cur.fetchall()])


@app.route('/api/users', methods=['POST'])
@login_required(roles=['admin'])
def api_add_user():
    data = request.get_json(force=True)
    username = data.get('username', '').strip()
    password = data.get('password', '')
    role = data.get('role', 'teacher')
    student_id = data.get('student_id')
    if not username or not password:
        return jsonify({'error': '用户名和密码不能为空'}), 400
    db = get_db()
    cur = db.cursor()
    try:
        cur.execute(
            'INSERT INTO users (username, password_hash, role, student_id) VALUES (?, ?, ?, ?)',
            (username, generate_password_hash(password, method='pbkdf2:sha256'), role,
             int(student_id) if student_id else None)
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({'error': '用户名已存在'}), 400
    return jsonify({'ok': True})


@app.route('/api/users/<int:uid>', methods=['DELETE'])
@login_required(roles=['admin'])
def api_delete_user(uid):
    db = get_db()
    cur = db.cursor()
    cur.execute('DELETE FROM users WHERE id=?', (uid,))
    db.commit()
    return jsonify({'ok': True})


# ===================== 统计 =====================
@app.route('/api/stats')
@login_required()
def api_stats():
    date = request.args.get('date', datetime.date.today().isoformat())
    db = get_db()
    cur = db.cursor()
    cur.execute('SELECT COUNT(*) as c FROM students')
    total = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) as c FROM attendance WHERE date=? AND status='present'", (date,))
    present = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) as c FROM attendance WHERE date=? AND status='absent'", (date,))
    absent = cur.fetchone()['c']
    return jsonify({'total': total, 'present': present, 'absent': absent})


# ===================== 主入口 =====================
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug_mode = os.environ.get('FLASK_ENV', 'development') == 'development'
    app.run(host='0.0.0.0', port=port, debug=debug_mode)
