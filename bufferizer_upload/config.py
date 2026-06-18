import os

class Config:
    """Конфигурация приложения для локального запуска"""
    
    # Секретный ключ для сессий
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    
    # Используем SQLite (не требует отдельной установки MySQL)
    SQLALCHEMY_DATABASE_URI = 'sqlite:///bufferizer.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Настройки загрузки файлов
    UPLOAD_FOLDER = os.path.join('app', 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}