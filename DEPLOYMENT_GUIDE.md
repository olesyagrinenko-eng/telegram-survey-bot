# 🚀 Инструкция по размещению Telegram бота в сети БЕСПЛАТНО

## 📋 Обзор вариантов бесплатного хостинга

### 1. 🥇 Railway.app (РЕКОМЕНДУЕТСЯ)
- **Бесплатно:** $5 в месяц кредитов (хватает на 24/7 работу простого бота)
- **Простота:** Самый легкий в настройке
- **Автодеплой:** Автоматически обновляется при изменении кода

### 2. 🥈 Render.com
- **Бесплатно:** 750 часов в месяц (достаточно для большинства ботов)
- **Ограничения:** Засыпает через 15 минут бездействия
- **Плюсы:** Хорошая документация

### 3. 🥉 Fly.io
- **Бесплатно:** Ограниченные ресурсы
- **Сложность:** Требует больше настроек

---

## 🛠️ МЕТОД 1: Railway.app (САМЫЙ ПРОСТОЙ)

### Шаг 1: Подготовка файлов
✅ **Уже готово!** Все необходимые файлы созданы:
- `survey_analysis_bot_FINAL.py` - основной код бота
- `requirements.txt` - зависимости Python
- `Procfile` - конфигурация запуска
- `runtime.txt` - версия Python
- `.gitignore` - исключения для git

### Шаг 2: Регистрация на Railway
1. Перейдите на [railway.app](https://railway.app)
2. Нажмите **"Start a New Project"**
3. Войдите через GitHub (создайте GitHub аккаунт если нет)

### Шаг 3: Загрузка кода на GitHub
1. Создайте репозиторий на [github.com](https://github.com):
   - Нажмите **"New repository"**
   - Назовите его `telegram-survey-bot`
   - Сделайте **публичным** (Public)
   - **НЕ** добавляйте README, .gitignore (они уже есть)

2. В терминале на вашем компьютере выполните:
```bash
# Перейдите в папку с ботом
cd /Users/starolesya/Documents/Cursor

# Инициализируйте git
git init

# Добавьте все файлы
git add .

# Сделайте первый коммит
git commit -m "Initial bot deployment"

# Добавьте удаленный репозиторий (замените YOUR_USERNAME)
git remote add origin https://github.com/YOUR_USERNAME/telegram-survey-bot.git

# Загрузите код
git push -u origin main
```

### Шаг 4: Деплой на Railway
1. В Railway нажмите **"Deploy from GitHub repo"**
2. Выберите свой репозиторий `telegram-survey-bot`
3. Railway автоматически определит Python проект

### Шаг 5: Настройка переменных окружения
1. В Railway проекте перейдите в **Variables**
2. Добавьте переменную:
   - **Name:** `BOT_TOKEN`
   - **Value:** `7264527887:AAFQLtPlWmTQCwHIvRNMgCaz2xEnTkbVXSg`

### Шаг 6: Деплой и запуск
1. Railway автоматически начнет сборку
2. Через 2-3 минуты бот будет запущен
3. Проверьте логи в разделе **Deployments**

### 🎉 ГОТОВО! Ваш бот работает 24/7!

---

## 🛠️ МЕТОД 2: Render.com (АЛЬТЕРНАТИВА)

### Шаг 1: Регистрация
1. Перейдите на [render.com](https://render.com)
2. Войдите через GitHub

### Шаг 2: Создание сервиса
1. Нажмите **"New +"** → **"Background Worker"**
2. Подключите GitHub репозиторий
3. Настройки:
   - **Name:** `telegram-survey-bot`
   - **Environment:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python survey_analysis_bot_FINAL.py`

### Шаг 3: Переменные окружения
Добавьте в **Environment Variables**:
- **BOT_TOKEN:** `7264527887:AAFQLtPlWmTQCwHIvRNMgCaz2xEnTkbVXSg`

### Шаг 4: Деплой
Render автоматически запустит бота.

---

## 🔧 Дополнительные настройки

### Мониторинг бота
Для проверки что бот работает, создайте простой веб-сервер:

```python
# Добавьте в конец survey_analysis_bot_FINAL.py
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'Bot is running!')

def start_health_server():
    server = HTTPServer(('0.0.0.0', 8000), HealthHandler)
    server.serve_forever()

# В функции main() добавьте:
# threading.Thread(target=start_health_server, daemon=True).start()
```

### Автоперезапуск (для Render)
Если бот на Render засыпает, можете использовать cron-job:
1. Зарегистрируйтесь на [cron-job.org](https://cron-job.org)
2. Создайте задание пинговать ваш бот каждые 14 минут

---

## 🆘 Решение проблем

### Бот не запускается
1. Проверьте логи деплоя
2. Убедитесь что `BOT_TOKEN` корректный
3. Проверьте что все файлы загружены в git

### Бот работает локально, но не в cloud
1. Проверьте переменные окружения
2. Убедитесь что порты не заблокированы
3. Проверьте requirements.txt

### Превышен лимит Railway
- Используйте Render.com или Fly.io
- Оптимизируйте код для меньшего потребления ресурсов

---

## 📞 Поддержка

Если что-то не получается:
1. Проверьте логи на платформе
2. Убедитесь что токен бота правильный
3. Попробуйте пересоздать деплой

**Ваш бот будет работать 24/7 абсолютно БЕСПЛАТНО!** 🎉