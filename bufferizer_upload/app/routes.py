import os
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, current_app
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime

from app import db, login_manager
from app.models import User, Task, Order, TaskLog

api = Blueprint('api', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    """Проверка расширения файла"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@login_manager.user_loader
def load_user(user_id):
    """Загрузка пользователя по ID для Flask-Login"""
    return User.query.get(int(user_id))

@api.route('/')
def index():
    """Перенаправление на dashboard или login"""
    if current_user.is_authenticated:
        return redirect(url_for('api.dashboard'))
    return redirect(url_for('api.login'))

@api.route('/login', methods=['GET', 'POST'])
def login():
    """Авторизация пользователя"""
    if request.method == 'GET':
        return render_template('login.html')
    
    data = request.json if request.is_json else request.form
    user = User.query.filter_by(username=data.get('username')).first()
    
    if user and user.check_password(data.get('password')):
        login_user(user)
        # Для AJAX запросов возвращаем JSON
        if request.is_json:
            return jsonify({'success': True})
        return redirect(url_for('api.dashboard'))
    else:
        # Для AJAX запросов возвращаем ошибку
        if request.is_json:
            return jsonify({'success': False, 'error': 'Неверный логин или пароль'}), 401
        return redirect(url_for('api.login'))

@api.route('/logout')
@login_required
def logout():
    """Выход из системы"""
    logout_user()
    return redirect(url_for('api.login'))

@api.route('/dashboard')
@login_required
def dashboard():
    """Панель управления задачами"""
    return render_template('dashboard.html')

@api.route('/api/user-info')
@login_required
def user_info():
    """Информация о текущем пользователе"""
    return jsonify({
        'username': current_user.username,
        'full_name': current_user.full_name,
        'role': current_user.role,
        'id': current_user.id
    })

@api.route('/api/tasks', methods=['GET'])
@login_required
def get_tasks():
    """Получение списка задач"""
    tasks = Task.query.order_by(Task.created_at.desc()).all()
    return jsonify([{
        'id': t.id,
        'order_number': t.order.order_number,
        'order_type': t.order.order_type,  # ← ДОБАВЛЕНО
        'location': f"Ряд {t.location_alley}, Отдел {t.location_department}",
        'status': t.status,
        'buffer_address': t.buffer_address,
        'executor': t.executor.full_name if t.executor else None,
        'photo_url': t.photo_url if t.photo_url else None,
        'pallet_type': t.pallet_type
    } for t in tasks])

@api.route('/api/tasks/create', methods=['POST'])
@login_required
def create_task():
    """Создание новой задачи с фотографией"""
    if 'photo' not in request.files:
        return jsonify({'error': 'Нет файла фото'}), 400
    
    file = request.files['photo']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'Недопустимый формат файла'}), 400
    
    # Сохранение фотографии
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    unique_filename = f"task_{timestamp}_{secure_filename(file.filename)}"
    upload_folder = os.path.join(current_app.root_path, 'static', 'uploads')
    os.makedirs(upload_folder, exist_ok=True)
    file.save(os.path.join(upload_folder, unique_filename))
    photo_url = f"/static/uploads/{unique_filename}"
    
    # Создание или поиск заказа
    order = Order.query.filter_by(order_number=request.form.get('order_number')).first()
    if not order:
        order = Order(
            order_number=request.form.get('order_number'),
            order_type=request.form.get('order_type', 'delivery')
        )
        db.session.add(order)
        db.session.flush()
    
    # Создание задачи
    task = Task(
        order_id=order.id,
        creator_id=current_user.id,
        location_department=request.form.get('department'),
        location_alley=request.form.get('alley'),
        pallet_type=request.form.get('pallet_type'),
        photo_url=photo_url
    )
    db.session.add(task)
    db.session.commit()
    
    return jsonify({'success': True, 'task_id': task.id})

@api.route('/api/tasks/<int:task_id>/assign', methods=['POST'])
@login_required
def assign_task(task_id):
    """Назначение задачи исполнителю"""
    task = Task.query.get_or_404(task_id)
    task.executor_id = current_user.id
    task.status = 'assigned'
    db.session.commit()
    return jsonify({'success': True})

@api.route('/api/tasks/<int:task_id>/complete', methods=['POST'])
@login_required
def complete_task(task_id):
    """Завершение задачи с адресом хранения"""
    task = Task.query.get_or_404(task_id)
    task.status = 'done'
    task.buffer_address = request.json['buffer_address']
    db.session.commit()
    return jsonify({'success': True})

# ============================================================================
# АДМИНИСТРАТОР - Управление задачами
# ============================================================================

@api.route('/api/tasks/<int:task_id>/edit', methods=['POST'])
@login_required
def edit_task(task_id):
    """Редактировать задачу (только админ)"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Доступ запрещён'}), 403
    
    task = Task.query.get_or_404(task_id)
    data = request.form if request.form else request.json
    
    # Обновление основных полей
    if 'order_number' in data and data['order_number']:
        order = Order.query.filter_by(order_number=data['order_number']).first()
        if not order:
            order = Order(order_number=data['order_number'], order_type=data.get('order_type', 'delivery'))
            db.session.add(order)
            db.session.flush()
        task.order_id = order.id
    
    if 'order_type' in data and data['order_type']:
        task.order.order_type = data['order_type']
    
    if 'location_alley' in data and data['location_alley']:
        task.location_alley = data['location_alley']
    
    if 'location_department' in data and data['location_department']:
        task.location_department = data['location_department']
    
    if 'pallet_type' in data and data['pallet_type']:
        task.pallet_type = data['pallet_type']
    
    if 'status' in data and data['status']:
        task.status = data['status']
    
    if 'buffer_address' in data:
        task.buffer_address = data['buffer_address'] if data['buffer_address'] else None
    
    # Обработка нового фото (если загружено)
    if 'photo' in request.files:
        file = request.files['photo']
        if file and file.filename != '' and allowed_file(file.filename):
            # Удаляем старое фото
            if task.photo_url and os.path.exists(os.path.join(current_app.root_path, 'static', 'uploads', os.path.basename(task.photo_url))):
                os.remove(os.path.join(current_app.root_path, 'static', 'uploads', os.path.basename(task.photo_url)))
            
            # Сохраняем новое фото
            timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            unique_filename = f"task_{timestamp}_{secure_filename(file.filename)}"
            upload_folder = os.path.join(current_app.root_path, 'static', 'uploads')
            os.makedirs(upload_folder, exist_ok=True)
            file.save(os.path.join(upload_folder, unique_filename))
            task.photo_url = f"/static/uploads/{unique_filename}"
    
    db.session.commit()
    return jsonify({'success': True})

@api.route('/api/tasks/<int:task_id>/delete', methods=['POST'])
@login_required
def delete_task(task_id):
    """Удалить задачу (только админ)"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Доступ запрещён'}), 403
    
    task = Task.query.get_or_404(task_id)
    db.session.delete(task)
    db.session.commit()
    
    return jsonify({'success': True})

# ============================================================================
# АДМИНИСТРАТОР - Управление пользователями
# ============================================================================

@api.route('/api/users', methods=['GET'])
@login_required
def get_users():
    """Получить список всех пользователей (только админ)"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Доступ запрещён'}), 403
    
    users = User.query.all()
    return jsonify([{
        'id': u.id,
        'username': u.username,
        'full_name': u.full_name,
        'role': u.role
    } for u in users])

@api.route('/api/users/create', methods=['POST'])
@login_required
def create_user():
    """Создать нового пользователя (только админ)"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Доступ запрещён'}), 403
    
    data = request.json
    username = data.get('username')
    password = data.get('password')
    role = data.get('role')
    full_name = data.get('full_name')
    
    if not all([username, password, role, full_name]):
        return jsonify({'error': 'Заполните все поля'}), 400
    
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Пользователь уже существует'}), 400
    
    user = User(username=username, role=role, full_name=full_name)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'success': True})

@api.route('/api/users/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    """Удалить пользователя (только админ)"""
    if current_user.role != 'admin':
        return jsonify({'error': 'Доступ запрещён'}), 403
    
    user = User.query.get_or_404(user_id)
    
    if user.id == current_user.id:
        return jsonify({'error': 'Нельзя удалить самого себя'}), 400
    
    db.session.delete(user)
    db.session.commit()
    
    return jsonify({'success': True})