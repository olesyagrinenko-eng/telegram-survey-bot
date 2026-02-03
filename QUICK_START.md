# 🚀 БЫСТРЫЙ СТАРТ - Развертывание бота в сети

## ⚡ За 10 минут ваш бот будет работать 24/7 БЕСПЛАТНО!

### 🎯 ЧТО ВАМ НУЖНО:
- Аккаунт GitHub (бесплатный)
- 10 минут времени

---

## 📋 ПОШАГОВАЯ ИНСТРУКЦИЯ:

### 1️⃣ **Создайте GitHub репозиторий**
- Перейдите: [github.com/new](https://github.com/new)
- Название: `telegram-survey-bot` 
- Тип: **Public** (публичный)
- ❌ НЕ добавляйте README, .gitignore

### 2️⃣ **Загрузите код на GitHub**
Откройте терминал и выполните:

```bash
# Перейдите в папку с ботом
cd /Users/starolesya/Documents/Cursor

# Выполните автоматическую подготовку
./deploy_setup.sh

# Подключите к вашему GitHub (замените YOUR_USERNAME на ваш логин)
git remote add origin https://github.com/YOUR_USERNAME/telegram-survey-bot.git
git branch -M main
git push -u origin main
```

### 3️⃣ **Разверните на Railway**
- Перейдите: [railway.app](https://railway.app)
- Войдите через GitHub
- **New Project** → **Deploy from GitHub repo**
- Выберите `telegram-survey-bot`

### 4️⃣ **Добавьте токен бота**
- В Railway: **Variables** → **New Variable**
- Name: `BOT_TOKEN`
- Value: `7264527887:AAFQLtPlWmTQCwHIvRNMgCaz2xEnTkbVXSg`

### 5️⃣ **Готово!** 🎉
Через 2-3 минуты бот запустится и будет работать 24/7!

---

## 🔍 ПРОВЕРКА РАБОТЫ:

1. Откройте логи в Railway (**Deployments**)
2. Найдите сообщение: `🤖 Бот запущен и готов к работе!`
3. Проверьте бота в Telegram: `/start`

---

## 🆘 ЕСЛИ ЧТО-ТО НЕ РАБОТАЕТ:

1. **Бот не запускается?** → Проверьте логи в Railway
2. **Ошибка с токеном?** → Убедитесь что `BOT_TOKEN` правильный  
3. **GitHub проблемы?** → Проверьте что репозиторий публичный
4. **Нужна помощь?** → Полная инструкция в `DEPLOYMENT_GUIDE.md`

---

## 💡 АЛЬТЕРНАТИВЫ:

Если Railway не подходит:
- **Render.com** - 750 часов бесплатно
- **Fly.io** - базовый бесплатный план

**Удачи! Ваш бот скоро будет работать в облаке!** 🚀