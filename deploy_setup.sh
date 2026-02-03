#!/bin/bash

echo "🚀 Подготовка к развертыванию Telegram бота"
echo "============================================"

# Проверяем наличие git
if ! command -v git &> /dev/null; then
    echo "❌ Git не установлен. Установите Git: https://git-scm.com/"
    exit 1
fi

# Проверяем наличие Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 не установлен. Установите Python: https://python.org/"
    exit 1
fi

echo "✅ Git и Python найдены"

# Инициализируем git репозиторий
if [ ! -d ".git" ]; then
    echo "📁 Инициализация git репозитория..."
    git init
    git add .
    git commit -m "Initial commit: Telegram survey analysis bot"
    echo "✅ Git репозиторий создан"
else
    echo "✅ Git репозиторий уже существует"
fi

echo ""
echo "🎯 СЛЕДУЮЩИЕ ШАГИ:"
echo "1. Создайте репозиторий на GitHub: https://github.com/new"
echo "2. Назовите его: telegram-survey-bot"
echo "3. Сделайте публичным (Public)"
echo "4. НЕ добавляйте README или .gitignore"
echo "5. После создания выполните команды:"
echo ""
echo "   git remote add origin https://github.com/YOUR_USERNAME/telegram-survey-bot.git"
echo "   git branch -M main"
echo "   git push -u origin main"
echo ""
echo "6. Перейдите на railway.app и разверните из GitHub"
echo "7. Добавьте переменную BOT_TOKEN в настройках Railway"
echo ""
echo "📖 Полная инструкция в файле: DEPLOYMENT_GUIDE.md"
echo ""
echo "🤖 Удачного развертывания!"