# 💻 Инструкция по установке и запуску

## 🎯 Локальная установка (для разработки и тестирования)

### Шаг 1: Предварительные требования
```bash
# Убедитесь что у вас установлен Python 3.9 или выше
python3 --version

# Убедитесь что у вас есть pip
pip --version
```

### Шаг 2: Установка зависимостей
```bash
# Переходим в папку проекта
cd telegram-survey-bot-distribution

# Устанавливаем зависимости
pip install -r requirements.txt
```

### Шаг 3: Настройка токена бота
```bash
# Создаем файл конфигурации
cp .env.example .env

# Редактируем файл .env (любой текстовый редактор)
nano .env
```

В файле `.env` замените `YOUR_BOT_TOKEN_HERE` на ваш реальный токен:
```env
BOT_TOKEN=1234567890:ABCDEFghijklmnopqrstuvwxyz123456789
```

### Шаг 4: Запуск бота
```bash
python survey_analysis_bot_FINAL.py
```

Если все прошло успешно, вы увидите:
```
🤖 Бот запущен и готов к работе!
```

### Шаг 5: Тестирование
1. Откройте Telegram
2. Найдите вашего бота по имени
3. Отправьте команду `/start`
4. Загрузите файл `example_survey_data.csv` для тестирования

---

## 🔒 Переменные окружения

| Переменная | Обязательная | Описание | Пример |
|------------|-------------|----------|---------|
| `BOT_TOKEN` | ✅ | Токен Telegram бота | `1234567890:ABC...` |

---

## 🔧 Альтернативные способы установки

### С использованием виртуального окружения (рекомендуется):
```bash
# Создание виртуального окружения
python3 -m venv bot_env

# Активация (Linux/Mac)
source bot_env/bin/activate

# Активация (Windows)
bot_env\Scripts\activate

# Установка зависимостей
pip install -r requirements.txt

# Запуск
python survey_analysis_bot_FINAL.py
```

### Через Docker:
```bash
# Создание Docker образа
docker build -t telegram-survey-bot .

# Запуск контейнера
docker run -e BOT_TOKEN=your_token_here telegram-survey-bot
```

---

## 🚀 Развертывание в облаке

Для постоянной работы бота 24/7 см.:
- **`QUICK_START.md`** - быстрый деплой за 10 минут
- **`DEPLOYMENT_GUIDE.md`** - подробные инструкции

---

## 🆘 Решение проблем

### Ошибка: "No module named 'telegram'"
```bash
pip install python-telegram-bot==20.7
```

### Ошибка: "BOT_TOKEN не установлен"
- Проверьте файл `.env`
- Убедитесь что токен правильный
- Файл `.env` должен быть в той же папке что и скрипт

### Ошибка: "Permission denied"
```bash
chmod +x deploy_setup.sh
```

### Проблемы с кодировкой CSV:
- Сохраните CSV в UTF-8
- Или используйте Excel формат

---

## 📊 Тестовые данные

В папке есть файл `example_survey_data.csv` с примерами данных для тестирования всех функций бота.

**Удачной установки!** 🎉