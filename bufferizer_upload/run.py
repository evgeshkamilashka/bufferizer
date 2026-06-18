from app import create_app, db
from app.models import User

app = create_app()

if __name__ == '__main__':
    with app.app_context():
        try:
            print("🔍 Проверка подключения к БД...")
            db.engine.connect()
            print("✅ Подключение успешно!")
            
            print("📦 Создание таблиц...")
            db.create_all()
            print("✅ Таблицы созданы!")
            
            admin = User.query.filter_by(username='admin').first()
            if not admin:
                admin = User(
                    username='admin', 
                    role='admin', 
                    full_name='Администратор'
                )
                admin.set_password('admin123')
                db.session.add(admin)
                db.session.commit()
                print('✅ Пользователь admin создан (пароль: admin123)')
            else:
                print('ℹ️ Пользователь admin уже существует')
                
        except Exception as e:
            print(f"\n❌ Ошибка: {e}")
            import sys
            sys.exit(1)
    
    print("\n🚀 Запуск сервера...")
    print("📍 Открой в браузере: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)