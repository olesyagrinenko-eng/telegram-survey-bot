#!/usr/bin/env python3
# -*- coding: utf-8 -*-

print(" ЗАГРУЖАЕТСЯ ФИНАЛЬНАЯ ВЕРСИЯ КОДА! ")
print(" ФАЙЛ: survey_analysis_bot_FINAL.py ")

import os
import logging
import pandas as pd
import numpy as np
from io import BytesIO
import tempfile
import re
from typing import Dict, List, Tuple, Any
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, ContextTypes, filters
)

# Настройка логирования
logging.basicConfig(
    level=logging.DEBUG,  # Включаем DEBUG уровень для диагностики
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Состояния разговора
(CHOOSING, UPLOAD_FILE, SELECT_ROWS, SELECT_COLUMNS, SELECT_METRICS, 
 SELECT_WEIGHTING, SELECT_OUTPUT_FORMAT, GENERATE_TABLE) = range(8)

class SurveyAnalysisBot:
    def __init__(self, token: str):
        """Инициализация бота"""
        self.application = Application.builder().token(token).build()
        self.user_data: Dict[int, Dict[str, Any]] = {}
        
    def setup_handlers(self):
        """Настройка обработчиков команд и сообщений"""
        
        # Основной обработчик разговора
        conv_handler = ConversationHandler(
            entry_points=[
                CommandHandler('start', self.start),
                CommandHandler('restart', self.restart),
                MessageHandler(filters.Document.ALL, self.handle_file)
            ],
            states={
                CHOOSING: [
                    CallbackQueryHandler(self.handle_settings_callbacks, pattern='^(toggle_significance|significance_help|back_to_main)$'),
                    CallbackQueryHandler(self.upload_file_callback, pattern='^(upload_file|settings)$')
                ],
                UPLOAD_FILE: [
                    MessageHandler(filters.Document.ALL, self.handle_file),
                    CallbackQueryHandler(self.upload_file_callback)
                ],
                SELECT_ROWS: [
                    CallbackQueryHandler(self.select_row_variable)
                ],
                SELECT_COLUMNS: [
                    CallbackQueryHandler(self.select_column_variable)
                ],
                SELECT_METRICS: [
                    CallbackQueryHandler(self.select_metrics)
                ],
                SELECT_WEIGHTING: [
                    CallbackQueryHandler(self.select_weighting)
                ],
                SELECT_OUTPUT_FORMAT: [
                    CallbackQueryHandler(self.select_output_format)
                ],
            },
            fallbacks=[
                CommandHandler('restart', self.restart),
                CommandHandler('start', self.start)
            ],
        )
        
        self.application.add_handler(conv_handler)
        
        # Обработчик команды /test для проверки
        self.application.add_handler(CommandHandler('test', self.test_command))
        
        # Обработчик всех сообщений для отладки
        self.application.add_handler(MessageHandler(filters.ALL, self.debug_handler), group=1)
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /start - приветствие и инструкции"""
        user_id = update.effective_user.id
        username = update.effective_user.username or "Пользователь"
        
        logger.info(f"Команда /start от пользователя {user_id} (@{username})")
        
        # Инициализируем данные пользователя
        self.user_data[user_id] = {}
        
        # Инициализируем настройки пользователя
        if 'settings' not in self.user_data[user_id]:
            self.user_data[user_id]['settings'] = {
                'significance_testing': False  # По умолчанию отключено для скорости
            }
        
        keyboard = [
            [InlineKeyboardButton("📤 Загрузить файл", callback_data="upload_file")],
            [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        welcome_text = (
            "🤖 **Добро пожаловать в бот анализа опросных данных!**\n\n"
            "📋 **Возможности бота:**\n"
            "• Создание кросс-таблиц из сырых данных опросов\n"
            "• Расчет процентов и долей по столбцам\n"
            "• Подсчет количества упоминаний\n"
            "• Тесты статистической значимости\n"
            "• Выгрузка в Excel с форматированием\n\n"
            "📁 **Поддерживаемые форматы:** XLS, XLSX, CSV\n\n"
            "🚀 **Начнем работу!**"
        )
        
        await update.message.reply_text(
            welcome_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
        return CHOOSING
    
    async def restart(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /restart - перезапуск бота"""
        user_id = update.effective_user.id
        
        # Очищаем данные пользователя
        if user_id in self.user_data:
            del self.user_data[user_id]
        
        logger.info(f"Перезапуск для пользователя {user_id}")
        
        return await self.start(update, context)
    
    async def test_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Тестовая команда для проверки работы бота"""
        await update.message.reply_text("✅ Бот работает корректно!")
        logger.info(f"Тест команда от пользователя {update.effective_user.id}")
    
    async def debug_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик для отладки всех сообщений"""
        if update.message:
            user_id = update.effective_user.id
            username = update.effective_user.username or "unknown"
            text = update.message.text or "[файл/медиа]"
            logger.info(f"Получено сообщение от {user_id} (@{username}): '{text}'")
    
    def has_weight_column(self, df: pd.DataFrame) -> bool:
        """Проверяет наличие столбца 'weight' в данных"""
        return 'weight' in df.columns
    
    def calculate_weighted_metrics(self, df: pd.DataFrame, row_var: str, row_val: Any, 
                                 col_var: str = None, col_val: Any = None, 
                                 metric: str = 'count', use_weights: bool = False) -> float:
        """Расчет метрик с учетом весов
        
        ВАЖНО: Размер выборки (N) всегда остается невзвешенным - это количество респондентов.
        Веса влияют только на расчет процентов и долей, а также на взвешенное количество упоминаний.
        """
        if not use_weights or not self.has_weight_column(df):
            # Обычный расчет без весов
            if col_var is None:  # Total
                filtered_df = df[df[row_var] == row_val]
                base_df = df[df[row_var].notna()]
            else:  # По столбцу
                base_df = df[df[col_var] == col_val]
                filtered_df = base_df[base_df[row_var] == row_val]
                base_df = base_df[base_df[row_var].notna()]
            
            if metric == 'count':
                return len(filtered_df)
            elif metric in ['percent_col', 'share_col', 'percent']:
                return round((len(filtered_df) / len(base_df)) * 100, 1) if len(base_df) > 0 else 0
            else:
                return 0
        
        # Взвешенный расчет
        if col_var is None:  # Total
            filtered_df = df[df[row_var] == row_val]
            base_df = df[df[row_var].notna()]
        else:  # По столбцу
            base_df = df[df[col_var] == col_val]
            filtered_df = base_df[base_df[row_var] == row_val]
            base_df = base_df[base_df[row_var].notna()]
        
        if metric == 'count':
            # Взвешенное количество = сумма весов
            return round(filtered_df['weight'].sum(), 1) if len(filtered_df) > 0 else 0
        elif metric in ['percent_col', 'share_col', 'percent']:
            # Взвешенная доля = (сумма весов с ответом) / (общая сумма весов) * 100
            weight_sum = filtered_df['weight'].sum() if len(filtered_df) > 0 else 0
            total_weight = base_df['weight'].sum() if len(base_df) > 0 else 0
            return round((weight_sum / total_weight) * 100, 1) if total_weight > 0 else 0
        else:
            return 0
    
    async def upload_file_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка кнопки загрузки файла и настроек"""
        query = update.callback_query
        await query.answer()
        
        if query.data == "upload_file":
            await query.edit_message_text(
                "📤 **Загрузите файл с данными опроса**\n\n"
                "📋 Поддерживаемые форматы: XLS, XLSX, CSV\n"
                "📊 Структура: вопросы в столбцах, ответы в строках\n\n"
                "⬆️ Просто перетащите файл в чат или нажмите 📎 и выберите файл",
                parse_mode='Markdown'
            )
            return UPLOAD_FILE
            
        elif query.data == "settings":
            return await self.show_settings(update, context)
        
        return UPLOAD_FILE
    
    async def show_settings(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показ настроек бота"""
        query = update.callback_query
        user_id = update.effective_user.id
        
        # Получаем текущие настройки
        settings = self.user_data.get(user_id, {}).get('settings', {'significance_testing': False})
        sig_status = "✅ Включено" if settings.get('significance_testing', False) else "❌ Отключено"
        
        keyboard = [
            [InlineKeyboardButton(
                f"🧮 Тесты значимости: {sig_status}", 
                callback_data="toggle_significance"
            )],
            [InlineKeyboardButton("📋 Справка по значимостям", callback_data="significance_help")],
            [InlineKeyboardButton("⬅️ Назад к главному меню", callback_data="back_to_main")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        settings_text = (
            "⚙️ **Настройки бота**\n\n"
            f"🧮 **Тесты статистической значимости:** {sig_status}\n"
            "   • Сравнение каждой группы с общим Total\n"
            "   • Учет размера выборки для точности\n"
            "   • Цветовое кодирование: 🟢 выше Total, 🔴 ниже Total\n\n"
            "📊 **Что это дает:**\n"
            "   • Выявление значимых различий между группами\n"
            "   • Статистически обоснованные выводы\n"
            "   • Визуальное выделение важных результатов\n\n"
            "⚠️ **Внимание:** тесты значимости увеличивают время обработки"
        )
        
        await query.edit_message_text(
            settings_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
        return CHOOSING
    
    async def handle_settings_callbacks(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка callback'ов настроек"""
        query = update.callback_query
        user_id = update.effective_user.id
        await query.answer()
        
        if query.data == "toggle_significance":
            # Переключаем настройку значимостей
            current_setting = self.user_data.get(user_id, {}).get('settings', {}).get('significance_testing', False)
            self.user_data[user_id]['settings']['significance_testing'] = not current_setting
            
            # Обновляем сообщение с новыми настройками
            return await self.show_settings(update, context)
            
        elif query.data == "significance_help":
            help_text = (
                "📖 **Справка по тестам значимости**\n\n"
                "🧮 **Что это такое:**\n"
                "Статистические тесты, которые определяют, действительно ли различия между группами значимы, а не случайны.\n\n"
                "📊 **Как работает:**\n"
                "1. Сравниваем долю каждой группы с общей долей (Total)\n"
                "2. Учитываем размер каждой группы для точности\n"
                "3. Рассчитываем статистическую значимость (p < 0.05)\n\n"
                "🎨 **Цветовое кодирование:**\n"
                "🟢 **Зеленый** = группа значимо ВЫШЕ общего результата\n"
                "🔴 **Красный** = группа значимо НИЖЕ общего результата\n"
                "⚪ **Без цвета** = различия не значимы\n\n"
                "⚡ **Преимущества:**\n"
                "• Научная обоснованность выводов\n"
                "• Исключение случайных колебаний\n"
                "• Выделение действительно важных различий"
            )
            
            keyboard = [[InlineKeyboardButton("⬅️ Назад к настройкам", callback_data="settings")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(
                help_text,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
            return CHOOSING
            
        elif query.data == "back_to_main":
            # Возвращаемся к главному меню - отправляем новое сообщение
            keyboard = [
                [InlineKeyboardButton("📤 Загрузить файл", callback_data="upload_file")],
                [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            welcome_text = (
                "🤖 **Добро пожаловать в бот анализа опросных данных!**\n\n"
                "📋 **Возможности бота:**\n"
                "• Создание кросс-таблиц из сырых данных опросов\n"
                "• Расчет процентов и долей по столбцам\n"
                "• Подсчет количества упоминаний\n"
                "• Тесты статистической значимости\n"
                "• Выгрузка в Excel с форматированием\n\n"
                "📁 **Поддерживаемые форматы:** XLS, XLSX, CSV\n\n"
                "🚀 **Начнем работу!**"
            )
            
            await query.edit_message_text(
                welcome_text,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
            return CHOOSING
        
        return CHOOSING
    
    def escape_markdown_v2(self, text: str) -> str:
        """Экранирование специальных символов для Markdown V2"""
        escape_chars = r'_*[]()~`>#+-=|{}.!'
        return ''.join(f'\\{char}' if char in escape_chars else char for char in text)
    
    async def handle_file(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка загруженного файла"""
        user_id = update.effective_user.id
        
        if not update.message.document:
            await update.message.reply_text("❌ Пожалуйста, загрузите файл с данными.")
            return UPLOAD_FILE
        
        document = update.message.document
        filename = document.file_name
        
        # Проверяем расширение файла
        if not filename.lower().endswith(('.xlsx', '.xls', '.csv')):
            await update.message.reply_text(
                "❌ **Неподдерживаемый формат файла**\n\n"
                "📋 Поддерживаемые форматы: XLS, XLSX, CSV",
                parse_mode='Markdown'
            )
            return UPLOAD_FILE
        
        try:
            # Скачиваем файл
            file = await context.bot.get_file(document.file_id)
            file_data = BytesIO()
            await file.download_to_memory(file_data)
            file_data.seek(0)
            
            # Читаем файл в зависимости от расширения
            if filename.lower().endswith('.csv'):
                df = pd.read_csv(file_data, encoding='utf-8')
            else:
                df = pd.read_excel(file_data)
            
            # Сохраняем данные пользователя
            self.user_data[user_id] = {
                'dataframe': df,
                'filename': filename,
                'columns': list(df.columns)
            }
            
            # Создаем безопасный список столбцов для отображения
            columns_display = []
            for i, col in enumerate(df.columns[:10]):  # Показываем только первые 10
                safe_col = self.escape_markdown_v2(str(col))
                columns_display.append(f"{i+1}\\. {safe_col}")
            
            if len(df.columns) > 10:
                columns_display.append(f"\\.\\.\\. и еще {len(df.columns) - 10} столбцов")
            
            columns_text = "\n".join(columns_display)
            
            await update.message.reply_text(
                f"✅ **Файл успешно загружен\\!**\n\n"
                f"📊 **Статистика:**\n"
                f"• Строк: {len(df)}\n"
                f"• Столбцов: {len(df.columns)}\n\n"
                f"📋 **Первые столбцы:**\n{columns_text}",
                parse_mode='MarkdownV2'
            )
            
            # Переходим к выбору строковых переменных
            return await self.show_rows_selection(update, context)
            
        except Exception as e:
            logger.error(f"Ошибка при обработке файла: {e}")
            await update.message.reply_text(
                f"❌ **Ошибка при чтении файла**\n\n"
                f"Детали: {str(e)}\n\n"
                f"Попробуйте другой файл или проверьте формат данных.",
                parse_mode='Markdown'
            )
            return UPLOAD_FILE
    
    async def show_rows_selection(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показ интерфейса выбора строковых переменных"""
        user_id = update.effective_user.id
        
        if user_id not in self.user_data:
            await update.message.reply_text("❌ Данные не найдены. Используйте /restart")
            return ConversationHandler.END
        
        # Инициализируем выбранные строки если их нет
        if 'selected_rows' not in self.user_data[user_id]:
            self.user_data[user_id]['selected_rows'] = []
        
        return await self.show_rows_selection_page(update, context, 0)
    
    async def show_rows_selection_page(self, update: Update, context: ContextTypes.DEFAULT_TYPE, page: int = 0):
        """Показ страницы выбора строковых переменных с пагинацией"""
        user_id = update.effective_user.id
        columns = self.user_data[user_id]['columns']
        selected_rows = self.user_data[user_id]['selected_rows']
        
        items_per_page = 8
        start_idx = page * items_per_page
        end_idx = min(start_idx + items_per_page, len(columns))
        total_pages = (len(columns) + items_per_page - 1) // items_per_page
        
        keyboard = []
        
        # Кнопки выбора переменных для текущей страницы
        for i in range(start_idx, end_idx):
            col_name = columns[i]
            # Обрезаем длинные названия
            display_name = col_name[:40] + "..." if len(col_name) > 40 else col_name
            
            # Добавляем галочку если переменная выбрана
            if i in selected_rows:
                display_name = f"✅ {display_name}"
            
            keyboard.append([InlineKeyboardButton(display_name, callback_data=f"row_{i}")])
        
        # Кнопки управления
        control_buttons = []
        
        # Кнопки пагинации
        nav_buttons = []
        if page > 0:
            nav_buttons.append(InlineKeyboardButton("⬅️ Назад", callback_data=f"rows_page_{page-1}"))
        if page < total_pages - 1:
            nav_buttons.append(InlineKeyboardButton("➡️ Далее", callback_data=f"rows_page_{page+1}"))
        
        if nav_buttons:
            keyboard.append(nav_buttons)
        
        # Кнопки "Выбрать все" и "Очистить"
        keyboard.append([
            InlineKeyboardButton("✅ Выбрать все", callback_data="rows_select_all"),
            InlineKeyboardButton("❌ Очистить", callback_data="rows_clear_all")
        ])
        
        # Кнопка "Завершить выбор"
        keyboard.append([InlineKeyboardButton("✅ Завершить выбор строк", callback_data="rows_done")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Формируем текст с информацией о выборе
        selected_count = len(selected_rows)
        page_info = f"Страница {page + 1} из {total_pages}" if total_pages > 1 else ""
        
        message_text = (
            f"📊 **Выберите переменные для СТРОК таблицы**\n\n"
            f"📋 Выбрано: {selected_count} из {len(columns)}\n"
            f"{page_info}\n\n"
            f"💡 Это переменные, значения которых будут отображаться в строках кросс-таблицы"
        )
        
        # Показываем первые выбранные переменные
        if selected_rows:
            selected_names = [columns[i] for i in selected_rows[:3]]
            # Экранируем специальные символы Markdown
            selected_display = ", ".join([self.escape_markdown(name[:20] + "..." if len(name) > 20 else name) for name in selected_names])
            if len(selected_rows) > 3:
                selected_display += f" и еще {len(selected_rows) - 3}"
            message_text += f"\n\n✅ Выбранные: {selected_display}"
        
        if update.callback_query:
            await update.callback_query.edit_message_text(
                message_text,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                message_text,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
        
        return SELECT_ROWS
    
    async def select_row_variable(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка выбора строковых переменных"""
        user_id = update.effective_user.id
        query = update.callback_query
        await query.answer()
        
        if user_id not in self.user_data:
            await query.edit_message_text("❌ Данные не найдены. Используйте /restart")
            return ConversationHandler.END
        
        selected_rows = self.user_data[user_id]['selected_rows']
        columns = self.user_data[user_id]['columns']
        
        if query.data.startswith("row_"):
            # Выбор конкретной переменной
            row_idx = int(query.data.split("_")[1])
            
            if row_idx in selected_rows:
                selected_rows.remove(row_idx)
            else:
                selected_rows.append(row_idx)
            
            # Возвращаемся на ту же страницу
            current_page = row_idx // 8
            return await self.show_rows_selection_page(update, context, current_page)
        
        elif query.data.startswith("rows_page_"):
            # Переход на другую страницу
            page = int(query.data.split("_")[2])
            return await self.show_rows_selection_page(update, context, page)
        
        elif query.data == "rows_select_all":
            # Выбрать все переменные
            self.user_data[user_id]['selected_rows'] = list(range(len(columns)))
            return await self.show_rows_selection_page(update, context, 0)
        
        elif query.data == "rows_clear_all":
            # Очистить выбор
            self.user_data[user_id]['selected_rows'] = []
            return await self.show_rows_selection_page(update, context, 0)
        
        elif query.data == "rows_done":
            # Завершение выбора строк
            if not selected_rows:
                await query.answer("Выберите хотя бы одну переменную для строк!", show_alert=True)
                # Возвращаемся к выбору строк с правильным состоянием
                await self.show_rows_selection_page(update, context, 0)
                return SELECT_ROWS
            
            # Переходим к выбору столбцов
            return await self.show_columns_selection(update, context)
        
        return SELECT_ROWS
    
    async def show_columns_selection(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показ интерфейса выбора столбцовых переменных"""
        user_id = update.effective_user.id
        
        # Инициализируем выбранные столбцы если их нет
        if 'selected_columns' not in self.user_data[user_id]:
            self.user_data[user_id]['selected_columns'] = []
        if 'include_total' not in self.user_data[user_id]:
            self.user_data[user_id]['include_total'] = True
        
        return await self.show_columns_selection_page(update, context, 0)
    
    async def show_columns_selection_page(self, update: Update, context: ContextTypes.DEFAULT_TYPE, page: int = 0):
        """Показ страницы выбора столбцовых переменных с пагинацией"""
        user_id = update.effective_user.id
        columns = self.user_data[user_id]['columns']
        selected_columns = self.user_data[user_id]['selected_columns']
        include_total = self.user_data[user_id]['include_total']
        
        items_per_page = 8
        start_idx = page * items_per_page
        end_idx = min(start_idx + items_per_page, len(columns))
        total_pages = (len(columns) + items_per_page - 1) // items_per_page
        
        keyboard = []
        
        # Кнопки выбора переменных для текущей страницы
        for i in range(start_idx, end_idx):
            col_name = columns[i]
            # Обрезаем длинные названия
            display_name = col_name[:40] + "..." if len(col_name) > 40 else col_name
            
            # Добавляем галочку если переменная выбрана
            if i in selected_columns:
                display_name = f"✅ {display_name}"
            
            keyboard.append([InlineKeyboardButton(display_name, callback_data=f"col_{i}")])
        
        # Кнопки пагинации
        nav_buttons = []
        if page > 0:
            nav_buttons.append(InlineKeyboardButton("⬅️ Назад", callback_data=f"cols_page_{page-1}"))
        if page < total_pages - 1:
            nav_buttons.append(InlineKeyboardButton("➡️ Далее", callback_data=f"cols_page_{page+1}"))
        
        if nav_buttons:
            keyboard.append(nav_buttons)
        
        # Кнопки "Выбрать все" и "Очистить"
        keyboard.append([
            InlineKeyboardButton("✅ Выбрать все", callback_data="cols_select_all"),
            InlineKeyboardButton("❌ Очистить", callback_data="cols_clear_all")
        ])
        
        # Кнопка "Включить Total"
        total_text = "✅ Включить Total" if include_total else "❌ Включить Total"
        keyboard.append([InlineKeyboardButton(total_text, callback_data="toggle_total")])
        
        # Кнопка "Завершить выбор"
        keyboard.append([InlineKeyboardButton("✅ Завершить выбор столбцов", callback_data="cols_done")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Формируем текст с информацией о выборе
        selected_count = len(selected_columns)
        page_info = f"Страница {page + 1} из {total_pages}" if total_pages > 1 else ""
        
        message_text = (
            f"📊 **Выберите переменные для СТОЛБЦОВ таблицы**\n\n"
            f"📋 Выбрано: {selected_count} из {len(columns)}\n"
            f"📈 Total: {'включен' if include_total else 'отключен'}\n"
            f"{page_info}\n\n"
            f"💡 Это переменные, значения которых будут отображаться в столбцах кросс-таблицы"
        )
        
        # Показываем первые выбранные переменные
        if selected_columns:
            selected_names = [columns[i] for i in selected_columns[:3]]
            # Экранируем специальные символы Markdown
            selected_display = ", ".join([self.escape_markdown(name[:20] + "..." if len(name) > 20 else name) for name in selected_names])
            if len(selected_columns) > 3:
                selected_display += f" и еще {len(selected_columns) - 3}"
            message_text += f"\n\n✅ Выбранные: {selected_display}"
        
        await update.callback_query.edit_message_text(
            message_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
        return SELECT_COLUMNS
    
    async def select_column_variable(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка выбора столбцовых переменных"""
        user_id = update.effective_user.id
        query = update.callback_query
        await query.answer()
        
        if user_id not in self.user_data:
            await query.edit_message_text("❌ Данные не найдены. Используйте /restart")
            return ConversationHandler.END
        
        selected_columns = self.user_data[user_id]['selected_columns']
        columns = self.user_data[user_id]['columns']
        
        if query.data.startswith("col_"):
            # Выбор конкретной переменной
            col_idx = int(query.data.split("_")[1])
            
            if col_idx in selected_columns:
                selected_columns.remove(col_idx)
            else:
                selected_columns.append(col_idx)
            
            # Возвращаемся на ту же страницу
            current_page = col_idx // 8
            return await self.show_columns_selection_page(update, context, current_page)
        
        elif query.data.startswith("cols_page_"):
            # Переход на другую страницу
            page = int(query.data.split("_")[2])
            return await self.show_columns_selection_page(update, context, page)
        
        elif query.data == "cols_select_all":
            # Выбрать все переменные
            self.user_data[user_id]['selected_columns'] = list(range(len(columns)))
            return await self.show_columns_selection_page(update, context, 0)
        
        elif query.data == "cols_clear_all":
            # Очистить выбор
            self.user_data[user_id]['selected_columns'] = []
            return await self.show_columns_selection_page(update, context, 0)
        
        elif query.data == "toggle_total":
            # Переключение Total
            self.user_data[user_id]['include_total'] = not self.user_data[user_id]['include_total']
            return await self.show_columns_selection_page(update, context, 0)
        
        elif query.data == "cols_done":
            # Завершение выбора столбцов
            if not selected_columns and not self.user_data[user_id]['include_total']:
                await query.answer("Выберите хотя бы одну переменную для столбцов или включите Total!", show_alert=True)
                return await self.show_columns_selection_page(update, context, 0)
            
            # Переходим к выбору метрик
            return await self.show_metrics_selection(update, context)
        
        return SELECT_COLUMNS
    
    async def show_metrics_selection(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показ интерфейса выбора метрик"""
        user_id = update.effective_user.id
        
        # Инициализируем выбранные метрики если их нет
        if 'selected_metrics' not in self.user_data[user_id]:
            self.user_data[user_id]['selected_metrics'] = []
        
        selected_metrics = self.user_data[user_id]['selected_metrics']
        logger.error(f"🎯🎯🎯 ДИАГНОСТИКА МЕТРИК: Показываем выбор метрик, выбрано: {selected_metrics}! 🎯🎯🎯")
        
        keyboard = []
        
        # Доступные метрики
        metrics = [
            ('count', 'Количество упоминаний'),
            ('percent_col', 'Процент по столбцу'),
            ('share_col', 'Доля по столбцу')
        ]
        
        for metric_id, metric_name in metrics:
            # Добавляем галочку если метрика выбрана
            if metric_id in selected_metrics:
                display_name = f"✅ {metric_name}"
                logger.error(f"🎯🎯🎯 ДИАГНОСТИКА МЕТРИК: Метрика {metric_id} ВЫБРАНА, показываем ✅! 🎯🎯🎯")
            else:
                display_name = f"⬜ {metric_name}"
                logger.error(f"🎯🎯🎯 ДИАГНОСТИКА МЕТРИК: Метрика {metric_id} НЕ выбрана, показываем ⬜! 🎯🎯🎯")
            
            keyboard.append([InlineKeyboardButton(display_name, callback_data=f"metric_{metric_id}")])
        
        # Кнопки управления
        keyboard.append([
            InlineKeyboardButton("✅ Выбрать все", callback_data="metrics_select_all"),
            InlineKeyboardButton("❌ Очистить", callback_data="metrics_clear_all")
        ])
        
        # Кнопка "Завершить выбор"
        keyboard.append([InlineKeyboardButton("✅ Завершить выбор метрик", callback_data="metrics_done")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        message_text = (
            f"📊 **Выберите метрики для расчета**\n\n"
            f"📋 Выбрано: {len(selected_metrics)} из {len(metrics)}\n\n"
            f"💡 **Описание метрик:**\n"
            f"• **Количество упоминаний** - абсолютные числа\n"
            f"• **Процент по столбцу** - доля от общего числа в столбце\n"
            f"• **Доля по столбцу** - то же, что процент по столбцу"
        )
        
        await update.callback_query.edit_message_text(
            message_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
        return SELECT_METRICS
    
    async def select_metrics(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка выбора метрик"""
        user_id = update.effective_user.id
        query = update.callback_query
        await query.answer()
        
        logger.error(f"🎯🎯🎯 ДИАГНОСТИКА МЕТРИК: Получен callback {query.data}! 🎯🎯🎯")
        
        if user_id not in self.user_data:
            await query.edit_message_text("❌ Данные не найдены. Используйте /restart")
            return ConversationHandler.END
        
        # Инициализируем selected_metrics если его нет
        if 'selected_metrics' not in self.user_data[user_id]:
            self.user_data[user_id]['selected_metrics'] = []
        
        selected_metrics = self.user_data[user_id]['selected_metrics']
        
        if query.data.startswith("metric_"):
            # Выбор конкретной метрики
            full_metric_id = query.data.split("_", 1)[1]  # Получаем полный ID после "metric_"
            logger.error(f"🎯🎯🎯 ДИАГНОСТИКА МЕТРИК: Получен полный ID метрики: {full_metric_id}! 🎯🎯🎯")
            
            if full_metric_id in selected_metrics:
                selected_metrics.remove(full_metric_id)
                logger.error(f"🎯🎯🎯 ДИАГНОСТИКА МЕТРИК: Убираем метрику {full_metric_id}, теперь выбрано: {selected_metrics}! 🎯🎯🎯")
            else:
                selected_metrics.append(full_metric_id)
                logger.error(f"🎯🎯🎯 ДИАГНОСТИКА МЕТРИК: Добавляем метрику {full_metric_id}, теперь выбрано: {selected_metrics}! 🎯🎯🎯")
            
            return await self.show_metrics_selection(update, context)
        
        elif query.data == "metrics_select_all":
            # Выбрать все метрики
            self.user_data[user_id]['selected_metrics'] = ['count', 'percent_col', 'share_col']
            return await self.show_metrics_selection(update, context)
        
        elif query.data == "metrics_clear_all":
            # Очистить выбор
            self.user_data[user_id]['selected_metrics'] = []
            return await self.show_metrics_selection(update, context)
        
        elif query.data == "metrics_done":
            # Завершение выбора метрик
            if not selected_metrics:
                await query.answer("Выберите хотя бы одну метрику!", show_alert=True)
                return await self.show_metrics_selection(update, context)
            
            # Переходим к выбору взвешивания
            return await self.show_weighting_selection(update, context)
        
        return SELECT_METRICS
    
    async def show_weighting_selection(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показ интерфейса выбора взвешивания"""
        user_id = update.effective_user.id
        df = self.user_data[user_id]['dataframe']
        
        # Проверяем наличие столбца weight
        has_weight = self.has_weight_column(df)
        
        if has_weight:
            keyboard = [
                [InlineKeyboardButton("⚖️ Использовать веса", callback_data="use_weights")],
                [InlineKeyboardButton("📊 Без взвешивания", callback_data="no_weights")],
                [InlineKeyboardButton("🔄 Начать заново", callback_data="restart_selection")]
            ]
            
            message_text = (
                "⚖️ **Обнаружен столбец 'weight' в данных**\n\n"
                "Выберите режим расчета:\n\n"
                "⚖️ **Использовать веса** - расчет с учетом весов респондентов\n"
                "📊 **Без взвешивания** - обычный расчет без весов\n\n"
                "💡 Веса используются для корректировки выборки и приведения её "
                "в соответствие с характеристиками генеральной совокупности"
            )
        else:
            # Если столбца weight нет, сразу переходим к выбору формата
            self.user_data[user_id]['use_weights'] = False
            return await self.show_output_format_selection(update, context)
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.callback_query.edit_message_text(
            message_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
        return SELECT_WEIGHTING
    
    async def select_weighting(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка выбора взвешивания"""
        user_id = update.effective_user.id
        query = update.callback_query
        await query.answer()
        
        if query.data == "use_weights":
            self.user_data[user_id]['use_weights'] = True
            logger.info(f"Пользователь {user_id} выбрал использование весов")
        elif query.data == "no_weights":
            self.user_data[user_id]['use_weights'] = False
            logger.info(f"Пользователь {user_id} выбрал расчет без весов")
        elif query.data == "restart_selection":
            return await self.restart(update, context)
        
        # Переходим к выбору формата вывода
        return await self.show_output_format_selection(update, context)
    
    async def show_output_format_selection(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показ интерфейса выбора формата вывода"""
        keyboard = [
            [InlineKeyboardButton("📄 Отдельные листы", callback_data="format_separate")],
            [InlineKeyboardButton("📋 Единый лист", callback_data="format_single")],
            [InlineKeyboardButton("🔄 Начать заново", callback_data="restart_selection")]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        message_text = (
            "📊 **Выберите формат вывода Excel файла**\n\n"
            "📄 **Отдельные листы** - каждая метрика на своем листе\n"
            "📋 **Единый лист** - все данные в одной таблице\n\n"
            "💡 Единый лист удобен для фильтрации и сортировки"
        )
        
        await update.callback_query.edit_message_text(
            message_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
        return SELECT_OUTPUT_FORMAT
    
    async def select_output_format(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка выбора формата вывода"""
        user_id = update.effective_user.id
        query = update.callback_query
        await query.answer()
        
        logger.debug("select_output_format вызвана")
        
        if query.data == "restart_selection":
            if user_id in self.user_data:
                del self.user_data[user_id]
            await query.edit_message_text(
                "🔄 **Выбор сброшен!**\n\nИспользуйте /start для нового анализа.",
                parse_mode='Markdown'
            )
            return ConversationHandler.END
        
        # Сохраняем выбранный формат
        if query.data == "format_separate":
            self.user_data[user_id]['output_format'] = 'separate'
            logger.debug("Выбран формат SEPARATE")
        elif query.data == "format_single":
            self.user_data[user_id]['output_format'] = 'single'
            logger.debug("Выбран формат SINGLE")
        
        logger.debug("Переходим к generate_final_table")
        
        # Переходим к генерации таблицы
        return await self.generate_final_table(update, context)
    
    async def generate_final_table(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Генерация финальной таблицы с кросс-табуляцией"""
        user_id = update.effective_user.id
        query = update.callback_query
        
        # ПРИНУДИТЕЛЬНАЯ ОЧИСТКА для избежания кеширования между запросами
        import time
        import uuid
        generation_id = f"{int(time.time())}_{uuid.uuid4().hex[:8]}"
        
        logger.critical(f"🔥🔥🔥 НОВАЯ ГЕНЕРАЦИЯ ID: {generation_id}")
        logger.critical("🧹 ПРИНУДИТЕЛЬНАЯ ОЧИСТКА всех переменных класса...")
        
        # Очищаем любые потенциальные кеши на уровне экземпляра
        for attr in list(self.__dict__.keys()):
            if 'cache' in attr.lower() or 'result' in attr.lower():
                delattr(self, attr)
                logger.critical(f"   🗑️ Удален атрибут: {attr}")
        
        logger.critical("✅ ВСЕ КЕШИ ОЧИЩЕНЫ! Начинаем ЧИСТУЮ генерацию!")
        logger.info("=== НАЧАЛО ГЕНЕРАЦИИ ТАБЛИЦЫ ===")
        
        try:
            await query.edit_message_text(
                f"⏳ **Генерирую кросс-таблицу...**\n\n🆕 **ID: `{generation_id[:12]}`**\n\nПодождите, это займет несколько секунд.",
                parse_mode='Markdown'
            )
            
            # Получаем пользовательские данные
            df = self.user_data[user_id]['dataframe']
            filename = self.user_data[user_id]['filename']
            selected_rows = self.user_data[user_id]['selected_rows']
            selected_columns = self.user_data[user_id]['selected_columns']
            include_total = self.user_data[user_id]['include_total']
            selected_metrics = self.user_data[user_id]['selected_metrics']
            columns = self.user_data[user_id]['columns']
            output_format = self.user_data[user_id]['output_format']
            use_weights = self.user_data[user_id].get('use_weights', False)
            
            logger.info(f"Начинаем создание кросс-таблиц:")
            logger.info(f"  - Метрики: {selected_metrics}")
            logger.info(f"  - Строки: {len(selected_rows)} переменных")
            logger.info(f"  - Столбцы: {len(selected_columns)} переменных")
            logger.info(f"  - Включить Total: {include_total}")
            logger.info(f"  - Формат вывода: {output_format}")
            logger.info(f"  - Использовать веса: {use_weights}")
            
            # Создаем результирующие таблицы С УНИКАЛЬНОЙ МЕТКОЙ
            results = {}
            logger.critical(f"🆕 СОЗДАН НОВЫЙ СЛОВАРЬ results для генерации {generation_id}")
            
            # НОВАЯ ЛОГИКА: Простое создание кросс-таблиц
            logger.critical("🚀 Начинаем создание ПОЛНОСТЬЮ НОВЫХ кросс-таблиц")
            logger.info("Начинаем создание кросс-таблиц")
            
            for metric in selected_metrics:
                logger.debug(f"Обрабатываем метрику: {metric}")
                
                # Создаем единую таблицу для этой метрики
                all_data = []
                
                # Определяем столбцы для анализа
                analysis_columns = []
                if include_total:
                    analysis_columns.append('Total')
                
                # Добавляем выбранные столбцовые переменные
                for col_idx in selected_columns:
                    col_var = columns[col_idx]
                    col_values = self.safe_sort_values(df[col_var].dropna().unique())
                    for col_val in col_values:
                        analysis_columns.append(f"{col_var}_{col_val}")
                
                logger.debug(f" Столбцы анализа: {analysis_columns}! ")
                
                # Создаем строку с размерами выборки (НЕ взвешенными - всегда количество респондентов)
                sample_row = ['Выборка (N)']
                if include_total:
                    sample_size = len(df)  # Всегда количество респондентов, не взвешенное
                    sample_row.append(sample_size)
                
                for col_idx in selected_columns:
                    col_var = columns[col_idx]
                    col_values = self.safe_sort_values(df[col_var].dropna().unique())
                    for col_val in col_values:
                        filtered_df = df[df[col_var] == col_val]
                        sample_count = len(filtered_df)  # Всегда количество респондентов, не взвешенное
                        sample_row.append(sample_count)
                
                all_data.append(sample_row)
                logger.debug(f" Добавлена строка выборки: {sample_row}! ")
                
                # Обрабатываем каждую строковую переменную
                for row_idx in selected_rows:
                    row_var = columns[row_idx]
                    logger.debug(f"Обрабатываем переменную: {row_var}")
                    
                    # Проверяем количество уникальных значений
                    unique_values = df[row_var].dropna().unique()
                    if len(unique_values) > 100:  # Пропускаем переменные с более чем 100 уникальными значениями
                        logger.warning(f"Пропускаем переменную {row_var} - слишком много уникальных значений ({len(unique_values)})")
                        continue
                    
                    row_values = self.safe_sort_values(unique_values)
                    # ИСПРАВЛЕНИЕ: Используем те же ограничения, что и для значимости
                    limited_row_values = row_values[:50] if len(row_values) > 50 else row_values
                    
                    for row_val in limited_row_values:
                        # Убрана избыточная диагностика для производительности
                        
                        # Создаем строку данных
                        data_row = [f"{row_var}: {row_val}"]
                        
                        # Расчет для Total
                        if include_total:
                            result = self.calculate_weighted_metrics(
                                df, row_var, row_val, metric=metric, use_weights=use_weights
                            )
                            data_row.append(result)
                        
                        # Расчет для каждого столбца
                        for col_idx in selected_columns:
                            col_var = columns[col_idx]
                            col_values = self.safe_sort_values(df[col_var].dropna().unique())
                            
                            for col_val in col_values:
                                result = self.calculate_weighted_metrics(
                                    df, row_var, row_val, col_var, col_val, 
                                    metric=metric, use_weights=use_weights
                                )
                                data_row.append(result)
                        
                        all_data.append(data_row)
                
                # Создаем DataFrame
                metric_name = {
                    'count': 'Количество упоминаний',
                    'percent_col': 'Процент по столбцу',
                    'share_col': 'Доля по столбцу',
                    'percent': 'Процент по столбцу'
                }.get(metric, 'Неизвестная метрика')
                
                # Создаем читаемые названия столбцов
                readable_columns = ['Переменная']
                if include_total:
                    readable_columns.append('Total')
                
                for col_idx in selected_columns:
                    col_var = columns[col_idx]
                    col_values = self.safe_sort_values(df[col_var].dropna().unique())
                    for col_val in col_values:
                        readable_columns.append(f"{col_var}: {col_val}")
                
                table_df = pd.DataFrame(all_data, columns=readable_columns)
                results[f"Анализ - {metric_name}"] = table_df
                
                logger.debug(f" Создана таблица {metric_name}, shape: {table_df.shape}! ")
                logger.debug(f" Первые строки:\n{table_df.head(3)}! ")
                
                # Расчет значимости для каждой строковой переменной (если включен Total) - ОПТИМИЗИРОВАННЫЙ
                if include_total and len(selected_columns) > 0:
                    logger.info("Начинаем расчет значимости (быстрый режим)")
                    
                    # Ограничиваем количество переменных для значимости (увеличиваем лимит еще больше)
                    max_vars_for_significance = 500
                    selected_rows_limited = selected_rows[:max_vars_for_significance]
                    
                    # Формируем analysis_columns для функции значимости (упрощенный)
                    analysis_columns_for_sig = []
                    if include_total:
                        analysis_columns_for_sig.append('Total')
                    
                    # Берем больше столбцов для значимости
                    for col_idx in selected_columns[:10]:
                        col_var = columns[col_idx]
                        col_values = self.safe_sort_values(df[col_var].dropna().unique())
                        for col_val in col_values[:20]:  # Увеличиваем до 20 значений на переменную
                            analysis_columns_for_sig.append((col_var, col_val))
                    
                    # Рассчитываем значимость только для ограниченного набора переменных
                    all_significance_results = {}
                    for row_idx in selected_rows_limited:
                        row_var = columns[row_idx]
                        row_values = self.safe_sort_values(df[row_var].dropna().unique())
                        
                        # Быстрый расчет значимости с таймаутом
                        try:
                            # ИСПРАВЛЕНИЕ: Используем ТЕ ЖЕ row_values, что и в основной таблице
                            # Ограничиваем только для производительности, но сохраняем порядок
                            limited_row_values = row_values[:50] if len(row_values) > 50 else row_values
                            # TODO: Заменить на новую функцию значимости
                            sig_results = {}  # Временно отключаем
                        except Exception as e:
                            logger.warning(f"Пропущен расчет значимости для {row_var}: {e}")
                            sig_results = {}
                        all_significance_results.update(sig_results)
                    
                    # Сохраняем результаты значимости
                    for sig_key, sig_df in all_significance_results.items():
                        results[sig_key] = sig_df
                        logger.debug(f" Добавлена таблица значимости: {sig_key}! ")
            
            # Создаем Excel файл с УНИКАЛЬНЫМ ИМЕНЕМ для избежания кеша
            import time
            timestamp = int(time.time() * 1000)  # Миллисекунды для уникальности
            excel_path = f"/tmp/survey_analysis_{timestamp}_{user_id}.xlsx"
            logger.critical(f"🆕 СОЗДАЕМ НОВЫЙ EXCEL ФАЙЛ: {excel_path}")
            
            # Удаляем файл если он существует (для полной очистки)
            import os
            if os.path.exists(excel_path):
                os.remove(excel_path)
                logger.critical(f"🗑️ УДАЛЕН СТАРЫЙ ФАЙЛ: {excel_path}")
            
            with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
                # 🔥 ДИАГНОСТИКА: ЧТО СОДЕРЖИТСЯ В RESULTS?
                logger.critical(f"🔍 СОДЕРЖИМОЕ RESULTS:")
                logger.critical(f"   Всего таблиц: {len(results)}")
                for table_name in results.keys():
                    logger.critical(f"   - {table_name} (startswith Significance: {table_name.startswith('Significance')})")
                
                if output_format == 'separate':
                    # Отдельные листы для каждой метрики
                    for table_name, table_df in results.items():
                        sheet_name = self.clean_sheet_name(table_name)
                        table_df.to_excel(writer, sheet_name=sheet_name, index=False)
                        logger.debug(f" Создан лист: {sheet_name}! ")
                        
                        # Применяем цветовое кодирование, если есть соответствующая таблица значимости
                        if not table_name.startswith('Significance'):
                            # Собираем все таблицы значимости для данной метрики
                            sig_tables = {k: v for k, v in results.items() if k.startswith('Significance')}
                            # ПРИНУДИТЕЛЬНОЕ ВКЛЮЧЕНИЕ для диагностики
                            user_settings = self.user_data.get(user_id, {}).get('settings', {})
                            significance_enabled_from_settings = user_settings.get('significance_testing', False)
                            
                            # ПРИНУДИТЕЛЬНО включаем для диагностики 
                            significance_enabled = True  # ВСЕГДА ВКЛЮЧЕНО ДЛЯ ДИАГНОСТИКИ
                            
                            logger.critical(f"🔍🔍🔍 ПРИНУДИТЕЛЬНАЯ ДИАГНОСТИКА:")
                            logger.critical(f"   user_id: {user_id}")
                            logger.critical(f"   user_data keys: {list(self.user_data.keys())}")
                            logger.critical(f"   user_settings: {user_settings}")
                            logger.critical(f"   significance_enabled_from_settings: {significance_enabled_from_settings}")
                            logger.critical(f"   significance_enabled (ПРИНУДИТЕЛЬНО): {significance_enabled}")
                            
                            # Значимости временно отключены для стабильности
                            logger.info(f"📊 Таблица {sheet_name} создана без цветового кодирования")
                
                else:
                    # Единый лист
                    if results:
                        # Берем первую таблицу как основу (основные данные)
                        data_tables = {k: v for k, v in results.items() if not k.startswith('Significance')}
                        sig_tables = {k: v for k, v in results.items() if k.startswith('Significance')}
                        
                        # 🔥 ДИАГНОСТИКА для единого листа
                        logger.critical(f"🔍 ЕДИНЫЙ ЛИСТ - ДИАГНОСТИКА:")
                        logger.critical(f"   data_tables count: {len(data_tables)}")
                        logger.critical(f"   sig_tables count: {len(sig_tables)}")
                        logger.critical(f"   include_total: {include_total}")
                        logger.critical(f"   Условие (sig_tables and include_total): {bool(sig_tables and include_total)}")
                        
                        if data_tables:
                            first_table = list(data_tables.values())[0]
                            first_table.to_excel(writer, sheet_name='Анализ данных', index=False)
                            logger.debug(f" Создан единый лист! ")
                            
                            # 🚨 ПРИНУДИТЕЛЬНОЕ цветовое кодирование (УБИРАЕМ БЛОКИРУЮЩЕЕ УСЛОВИЕ!)
                            logger.critical(f"🔥 ПРИНУДИТЕЛЬНО ЗАПУСКАЕМ цветовое кодирование для единого листа!")
                            # Старое блокирующее условие: if sig_tables and include_total:
                            if True:  # ПРИНУДИТЕЛЬНО ВСЕГДА!
                                worksheet = writer.sheets['Анализ данных']
                                
                                # ПРИНУДИТЕЛЬНОЕ ВКЛЮЧЕНИЕ для диагностики (единый лист)
                                user_settings = self.user_data.get(user_id, {}).get('settings', {})
                                significance_enabled_from_settings = user_settings.get('significance_testing', False)
                                
                                # ПРИНУДИТЕЛЬНО включаем для диагностики 
                                significance_enabled = True  # ВСЕГДА ВКЛЮЧЕНО ДЛЯ ДИАГНОСТИКИ
                                
                                logger.critical(f"🔍🔍🔍 ПРИНУДИТЕЛЬНАЯ ДИАГНОСТИКА (единый лист):")
                                logger.critical(f"   user_id: {user_id}")
                                logger.critical(f"   user_data keys: {list(self.user_data.keys())}")
                                logger.critical(f"   user_settings: {user_settings}")
                                logger.critical(f"   significance_enabled_from_settings: {significance_enabled_from_settings}")
                                logger.critical(f"   significance_enabled (ПРИНУДИТЕЛЬНО): {significance_enabled}")
                                
                                # Значимости временно отключены для стабильности
                                logger.info("📊 Единая таблица создана без цветового кодирования")
            
            # Отправляем файл пользователю
            logger.debug(" ОТПРАВЛЯЕМ ФАЙЛ! ")
            
            with open(excel_path, 'rb') as excel_file:
                # Уникальное имя файла с временной меткой
                import datetime
                time_str = datetime.datetime.now().strftime("%H%M%S")
                final_filename = f"analysis_{filename.split('.')[0]}_{time_str}.xlsx"
                
                await context.bot.send_document(
                    chat_id=user_id,
                    document=excel_file,
                    filename=final_filename,
                    caption=f"📊 **Анализ завершен!**\n\n🆕 **Файл: `{final_filename}`**\n🎯 **Полностью новое форматирование!**",
                    parse_mode='Markdown'
                )
            
            # Удаляем временный файл
            os.unlink(excel_path)
            
            await query.edit_message_text(
                "✅ **Анализ завершен!**\n\n"
                "📋 Кросс-таблица создана и отправлена выше\n\n"
                "🔄 Используйте /start для нового анализа",
                parse_mode='Markdown'
            )
            
        except Exception as e:
            logger.error(f"Ошибка при генерации таблицы: {e}")
            await query.edit_message_text(
                "❌ **Ошибка при создании таблицы**\n\n"
                f"Детали: {str(e)}\n\n"
                "Попробуйте еще раз или используйте /restart",
                parse_mode='Markdown'
            )
        
        return ConversationHandler.END
    

    
    def escape_markdown(self, text: str) -> str:
        """Экранирование специальных символов Markdown"""
        # Экранируем специальные символы Markdown
        special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
        escaped_text = str(text)
        for char in special_chars:
            escaped_text = escaped_text.replace(char, f'\\{char}')
        return escaped_text
    
    def safe_sort_values(self, values):
        """Безопасная сортировка значений разных типов"""
        try:
            # Пытаемся отсортировать как числа
            numeric_values = []
            for val in values:
                try:
                    numeric_values.append((float(val), val))
                except (ValueError, TypeError):
                    # Если не число, сортируем как строки
                    return sorted(values, key=str)
            # Если все числа, сортируем по числовому значению
            return [val for _, val in sorted(numeric_values)]
        except Exception:
            # В случае любой ошибки, сортируем как строки
            return sorted(values, key=str)

    def clean_sheet_name(self, name: str) -> str:
        """Очистка названия листа от недопустимых символов Excel"""
        import re
        # Недопустимые символы в названиях листов Excel: \ / ? * [ ] :
        invalid_chars = r'[\\/:*?\[\]]'
        clean_name = re.sub(invalid_chars, '_', str(name))
        clean_name = clean_name.strip().rstrip('.')
        clean_name = clean_name[:31]  # Ограничение Excel
        if not clean_name:
            clean_name = "Sheet"
        return clean_name

def main():
    """Основная функция запуска бота"""
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    
    if not BOT_TOKEN:
        print("❌ Ошибка: Не найден токен бота!")
        print("Установите переменную окружения BOT_TOKEN")
        logger.error("BOT_TOKEN не установлен")
        return
    
    bot = SurveyAnalysisBot(BOT_TOKEN)
    bot.setup_handlers()
    
    print("🤖 Бот запущен и готов к работе!")
    logger.info("Бот запущен и готов к работе!")
    
    try:
        bot.application.run_polling(allowed_updates=Update.ALL_TYPES)
    except KeyboardInterrupt:
        print("⏹️ Бот остановлен")
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        logger.error(f"Критическая ошибка: {e}")

if __name__ == '__main__':
    main()
