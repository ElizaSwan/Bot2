

# Импортируем все необходимые библиотеки
import os
import asyncio
import random
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler
import sqlite3
import json
from datetime import datetime

# --- КОНФИГУРАЦИЯ ---
TOKEN = os.environ['TELEGRAM_BOT_TOKEN']

DB_NAME = "reviews.db"
GENDER, SERVICE, LIKES, COMMENT, RECOMMENDATION, FINAL_CONFIRMATION = range(6)

# Клавиатуры для интерактивных меню
KEYBOARDS = {
    'gender': ReplyKeyboardMarkup([
        ['👩 Женский', '👨 Мужской']
    ], resize_keyboard=True, one_time_keyboard=True),

    'service': ReplyKeyboardMarkup([
        ['Сдача квартиры в аренду'],
        ['Съём квартиры'], 
        ['Покупка квартиры'],
        ['Покупка дома'],
        ['Продажа квартиры'],
        ['Продажа дома'],
        ['Флиппинг'],
        ['Хоумстейджинг'],
        ['Финансовые услуги']
    ], resize_keyboard=True, one_time_keyboard=True),

    'likes': ReplyKeyboardMarkup([
        ['Скорость', 'Вежливость менеджера'],
        ['Прозрачность договора', 'Цена'],
        ['Стиль работы', '✅ Завершить выбор']
    ], resize_keyboard=True),

    'recommendation': ReplyKeyboardMarkup([
        ['✅ Да', '❌ Нет']
    ], resize_keyboard=True, one_time_keyboard=True),

    'confirmation': ReplyKeyboardMarkup([
        ['✅ Да, все верно', '❌ Нет, исправить']
    ], resize_keyboard=True, one_time_keyboard=True),

    'skip': ReplyKeyboardMarkup([
        ['Пропустить']
    ], resize_keyboard=True, one_time_keyboard=True)
}

# Inline-кнопки для площадок
PLATFORM_BUTTONS = InlineKeyboardMarkup([
    [InlineKeyboardButton("🏢 Cian", url="https://spb.cian.ru/agents/74067131/#new")],
    [InlineKeyboardButton("🏠 Domclick", url="https://agencies.domclick.ru/agent/8752?region_id=44eeae98-63fd-4b9d-9ba2-c7806d6b8d6e?utm_content=offers.agent")]
])

# --- БАЗА ДАННЫХ ---
def init_database():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reviews'")
    table_exists = cursor.fetchone()

    if table_exists:
        cursor.execute("PRAGMA table_info(reviews)")
        columns = [column[1] for column in cursor.fetchall()]
        if 'gender' not in columns:
            cursor.execute('ALTER TABLE reviews ADD COLUMN gender TEXT')
        if 'service' not in columns:
            cursor.execute('ALTER TABLE reviews ADD COLUMN service TEXT')
        if 'likes' not in columns:
            cursor.execute('ALTER TABLE reviews ADD COLUMN likes TEXT')
        if 'recommendation' not in columns:
            cursor.execute('ALTER TABLE reviews ADD COLUMN recommendation TEXT')
    else:
        cursor.execute('''
            CREATE TABLE reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                user_name TEXT,
                gender TEXT,
                service TEXT,
                likes TEXT,
                recommendation TEXT,
                answers TEXT,
                generated_review TEXT,
                status TEXT DEFAULT 'draft',
                date_created DATETIME
            )
        ''')

    conn.commit()
    conn.close()
    print("База данных готова!")

def save_to_db(user_id, user_name, gender, service, likes, recommendation, answers, generated_review):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    answers_json = json.dumps(answers, ensure_ascii=False)
    likes_json = json.dumps(likes, ensure_ascii=False)

    cursor.execute('''
        INSERT INTO reviews (user_id, user_name, gender, service, likes, recommendation, answers, generated_review, status, date_created)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, user_name, gender, service, likes_json, recommendation, answers_json, generated_review, 'draft', current_time))

    conn.commit()
    conn.close()
    print("Отзыв сохранен в базу!")

# --- ГЕНЕРАЦИЯ ОТЗЫВОВ ИЗ КИРПИЧИКОВ ---
def generate_review(gender, service, likes, recommendation, answers):
    """Генерация отзыва из кирпичиков в зависимости от выбора"""

    # 1. Первое предложение - в зависимости от услуги и пола
    service_phrases = {
        'Сдача квартиры в аренду': {
            '👩 Женский': [
                "Сдала квартиру через Demyanov realty.",
                "Для сдачи своей квартиры я выбрала агентство недвижимости Demyanov realty.",
                "С помощью компании Demyanov realty я успешно сдала свою квартиру.",
                "Мне помогли сдать квартиру в агентстве Demyanov realty.",
                "Я воспользовалась услугами риелторов из Demyanov realty для сдачи жилья.",
                "Успешная сдача моей квартиры — это результат работы агентства Demyanov realty.",
                "Доверила квартиру этому риелтору для сдачи.",
                "Сдала квартиру через этого риелтора.",
                "С компанией Demyanov realty мы закрыли сделку по сдаче моей квартиры в аренду."
            ],
            '👨 Мужской': [
                "Сдал квартиру через Demyanov realty.",
                "Для сдачи своей квартиры я выбрал агентство недвижимости Demyanov realty.",
                "С помощью компании Demyanov realty я успешно сдал свою квартиру.",
                "Мне помогли сдать квартиру в агентстве Demyanov realty.",
                "Я воспользовался услугами риелторов из Demyanov realty для сдачи жилья.",
                "Успешная сдача моей квартиры — это результат работы агентства Demyanov realty.",
                "Доверил квартиру этому риелтору для сдачи.",
                "Сдал квартиру через этого риелтора.",
                "С компанией Demyanov realty мы закрыли сделку по сдаче моей квартиры в аренду."
            ]
        },
        'Съём квартиры': {
            '👩 Женский': [
                "Сняла квартиру через Demyanov realty.",
                "Для поиска аренды я выбрала агентство Demyanov realty.",
                "С помощью Demyanov realty я нашла отличную квартиру для аренды.",
                "Мне помогли найти квартиру для съёма в Demyanov realty.",
                "Я воспользовалась услугами по поиску аренды от Demyanov realty.",
                "Успешный поиск аренды — это результат работы Demyanov realty.",
                "Доверила поиск аренды этой компании.",
                "Сняла квартиру через этого риелтора.",
                "С Demyanov realty мы нашли идеальную квартиру для аренды."
            ],
            '👨 Мужской': [
                "Снял квартиру через Demyanov realty.",
                "Для поиска аренды я выбрал агентство Demyanov realty.",
                "С помощью Demyanov realty я нашёл отличную квартиру для аренды.",
                "Мне помогли найти квартиру для съёма в Demyanov realty.",
                "Я воспользовался услугами по поиску аренды от Demyanov realty.",
                "Успешный поиск аренды — это результат работы Demyanov realty.",
                "Доверил поиск аренды этой компании.",
                "Снял квартиру через этого риелтора.",
                "С Demyanov realty мы нашли идеальную квартуру для аренды."
            ]
        },
        'Покупка квартиры': {
            '👩 Женский': [
                "Купила квартиру через Demyanov realty.",
                "Для покупки квартиры я выбрала агентство Demyanov realty.",
                "С помощью Demyanov realty я приобрела отличную квартиру.",
                "Мне помогли купить квартиру в Demyanov realty.",
                "Я воспользовалась услугами по покупке недвижимости от Demyanov realty.",
                "Успешная покупка квартиры — это результат работы Demyanov realty.",
                "Доверила покупку жилья этой компании.",
                "Приобрела квартиру через этого риелтора.",
                "С Demyanov realty мы нашли и купили идеальную квартиру."
            ],
            '👨 Мужской': [
                "Купил квартиру через Demyanov realty.",
                "Для покупки квартиры я выбрал агентство Demyanov realty.",
                "С помощью Demyanov realty я приобрёл отличную квартиру.",
                "Мне помогли купить квартиру в Demyanov realty.",
                "Я воспользовался услугами по покупке недвижимости от Demyanov realty.",
                "Успешная покупка квартиры — это результат работы Demyanov realty.",
                "Доверил покупку жилья этой компании.",
                "Приобрёл квартиру через этого риелтора.",
                "С Demyanov realty мы нашли и купили идеальную квартиру."
            ]
        },
        'Финансовые услуги': {
            '👩 Женский': [
                "Получила финансовые услуги через Demyanov realty.",
                "Для решения финансовых вопросов я выбрала компанию Demyanov realty.",
                "С помощью Demyanov realty я получила необходимые финансовые услуги.",
                "Мне помогли с финансами в Demyanov realty.",
                "Я воспользовалась финансовыми услугами от Demyanov realty.",
                "Решение моих финансовых вопросов — это результат работы Demyanov realty.",
                "Обратилась за финансами к этому специалисту.",
                "С компанией Demyanov realty мы нашли оптимальное финансовое решение."
            ],
            '👨 Мужской': [
                "Получил финансовые услуги через Demyanov realty.",
                "Для решения финансовых вопросов я выбрал компанию Demyanov realty.",
                "С помощью Demyanov realty я получил необходимые финансовые услуги.",
                "Мне помогли с финансами в Demyanov realty.",
                "Я воспользовался финансовыми услугами от Demyanov realty.",
                "Решение моих финансовых вопросов — это результат работы Demyanov realty.",
                "Обратился за финансами к этому специалисту.",
                "С компанией Demyanov realty мы нашли оптимальное финансовое решение."
            ]
        },
        'Флиппинг': {
            '👩 Женский': [
                "Заказала услугу флиппинга в Demyanov realty.",
                "Для перепродажи недвижимости с прибылью я выбрала компанию Demyanov realty.",
                "С помощью Demyanov realty я успешно инвестировала в недвижимость для флиппинга.",
                "Мне помогли с флиппингом в Demyanov realty.",
                "Я воспользовалась услугами флиппинга от Demyanov realty.",
                "Успешный flip-проект — это результат работы Demyanov realty.",
                "Доверила перепродажу своей недвижимости этой компании.",
                "С компанией Demyanov realty мы реализовали проект по флиппингу."
            ],
            '👨 Мужской': [
                "Заказал услугу флиппинга в Demyanov realty.",
                "Для перепродажи недвижимости с прибылью я выбрал компанию Demyanov realty.",
                "С помощью Demyanov realty я успешно инвестировал в недвижимость для флиппинга.",
                "Мне помогли с флиппингом в Demyanov realty.",
                "Я воспользовался услугами флиппинга от Demyanov realty.",
                "Успешный flip-проект — это результат работы Demyanov realty.",
                "Доверил перепродажу своей недвижимости этой компании.",
                "С компанией Demyanov realty мы реализовали проект по флиппингу."
            ]
        },
        'Хоумстейджинг': {
            '👩 Женский': [
                "Заказала хоумстейджинг в Demyanov realty.",
                "Для подготовки жилья к продаже я выбрала компанию Demyanov realty.",
                "С помощью Demyanov realty я профессионально подготовила свой дом к показу.",
                "Мне помогли с хоумстейджингом в Demyanov realty.",
                "Я воспользовалась услугами хоумстейджинга от Demyanov realty.",
                "Быстрая продажа благодаря идеальной подготовке — это результат работы Demyanov realty.",
                "Доверила оформление своего дома для продажи этой компании.",
                "С компанией Demyanov realty мы подготовили недвижимость к продаже."
            ],
            '👨 Мужской': [
                "Заказал хоумстейджинг в Demyanov realty.",
                "Для подготовки жилья к продаже я выбрал компанию Demyanov realty.",
                "С помощью Demyanov realty я профессионально подготовил свой дом к показу.",
                "Мне помогли с хоумстейджингом в Demyanov realty.",
                "Я воспользовался услугами хоумстейджинга от Demyanov realty.",
                "Быстрая продажа благодаря идеальной подготовке — это результат работы Demyanov realty.",
                "Доверил оформление своего дома для продажи этой компании.",
                "С компанией Demyanov realty мы подготовили недвижимость к продаже."
            ]
        }
    }

    # Для остальных услуг используем общие фразы
    default_phrases = {
        '👩 Женский': [
            "Воспользовалась услугами Demyanov realty.",
            "Обратилась в агентство Demyanov realty.",
            "Выбрала компанию Demyanov realty для решения своего вопроса.",
            "Доверила свой вопрос специалистам Demyanov realty.",
            "Работала с Demyanov realty над своим проектом."
        ],
        '👨 Мужской': [
            "Воспользовался услугами Demyanov realty.",
            "Обратился в агентство Demyanov realty.",
            "Выбрал компанию Demyanov realty для решения своего вопроса.",
            "Доверил свой вопрос специалистам Demyanov realty.",
            "Работал с Demyanov realty над своим проектом."
        ]
    }

    # Выбираем первое предложение
    if service in service_phrases:
        first_sentence = random.choice(service_phrases[service][gender])
    else:
        first_sentence = random.choice(default_phrases[gender])

    # 2. Добавляем предложения за выбранные преимущества
    advantage_phrases = {
        'Скорость': [
            "Получилось быстро!",
            "Порадовала скорость.",
            "Скорость порадовала.",
            "Всё решилось очень быстро.",
            "Оперативность на высоте!"
        ],
        'Вежливость менеджера': [
            "Менеджер был очень вежлив.",
            "Очень позитивно пообщались с менеджером.",
            "Менеджер очень интеллигентный.",
            "Общение с менеджером очень понравилось."
        ],
        'Стиль работы': [
            "Сразу стало ясно, что партнёры надёжные.",
            "Надёжные, уверенные ребята.",
            "Умеют хорошо разъяснять юридические тонкости.",
            "Очень обстоятельные менеджеры, внушили доверие."
        ],
        'Прозрачность договора': [
            "Всё было понятно, прозрачно, без \"подводных камней\".",
            "Никаких сюрпризов с юридической стороны не возникло.",
            "Никаких мелких шрифтов в договорах нет, всё чётко."
        ],
        'Цена': [
            "Дешевле рынка.",
            "Очень выгодно!",
            "Порадовали цены.",
            "Взяли за услуги совсем не много."
        ]
    }

    advantage_sentences = []
    for like in likes:
        if like in advantage_phrases:
            advantage_sentences.append(random.choice(advantage_phrases[like]))

    # 3. Завершающее предложение
    closing_phrases = [
        "Спасибо!",
        "Очень круто!",
        "Большое спасибо!",
        "Все бы так работали!",
        "Благодарю!"
    ]

    closing_sentence = random.choice(closing_phrases)

    # 4. Добавляем рекомендацию если нужно
    if recommendation == "✅ Да":
        recommendation_phrases = [
            " Обязательно буду рекомендовать ваше агентство!",
            " С удовольствием порекомендую ваши услуги!",
            " Буду советовать вас всем знакомым!",
            " Рекомендую ваше агентство как лучшего партнера!",
            " Обязательно обращусь еще и буду рекомендовать!"
        ]
        closing_sentence += random.choice(recommendation_phrases)

    # Собираем весь отзыв
    all_sentences = [first_sentence] + advantage_sentences + [closing_sentence]
    review = " ".join(all_sentences)

    return review

# --- КОМАНДЫ БОТА ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "Добро пожаловать в сервис отзывов!\n\n"
        "Спасибо, что нашли время оставить отзыв о нашей работе. "
        "Это займет всего 2 минуты.\n\n"
        "Если захотите прервать опрос, просто напишите /cancel",
        reply_markup=ReplyKeyboardRemove()
    )

    await update.message.reply_text(
        "Какого вы пола?",
        reply_markup=KEYBOARDS['gender']
    )
    return GENDER

async def handle_gender(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_data = context.user_data
    user_answer = update.message.text

    # Исправляем проверку - оба варианта должны работать
    valid_genders = ['👩 Женский', '👨 Мужской', 'Женский', 'Мужской']

    if user_answer not in valid_genders:
        await update.message.reply_text(
            "Пожалуйста, выберите пол с помощью кнопок 👇",
            reply_markup=KEYBOARDS['gender']
        )
        return GENDER

    # Нормализуем ответ (добавляем эмоджи если их нет)
    if user_answer == 'Женский':
        user_data['gender'] = '👩 Женский'
    elif user_answer == 'Мужской':
        user_data['gender'] = '👨 Мужской'
    else:
        user_data['gender'] = user_answer

    await update.message.reply_text(
        "Какую услугу вы получили?",
        reply_markup=KEYBOARDS['service']
    )
    return SERVICE

async def handle_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_data = context.user_data
    user_answer = update.message.text

    valid_services = ['Сдача квартиры в аренду', 'Съём квартиры', 'Покупка квартиры', 
                     'Покупка дома', 'Продажа квартиры', 'Продажа дома', 
                     'Флиппинг', 'Хоумстейджинг', 'Финансовые услуги']

    if user_answer not in valid_services:
        await update.message.reply_text(
            "Пожалуйста, выберите услугу с помощью кнопок 👇",
            reply_markup=KEYBOARDS['service']
        )
        return SERVICE

    user_data['service'] = user_answer
    user_data['likes'] = []

    await update.message.reply_text(
        "Что вам понравилось в работе с нашим агентством?\n\n"
        "Можно выбрать несколько вариантов. Нажмите '✅ Завершить выбор' когда закончите.",
        reply_markup=KEYBOARDS['likes']
    )
    return LIKES

async def handle_likes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_data = context.user_data
    user_answer = update.message.text

    valid_likes = ['Скорость', 'Вежливость менеджера', 'Прозрачность договора', 
                  'Цена', 'Стиль работы', '✅ Завершить выбор']

    if user_answer not in valid_likes:
        await update.message.reply_text(
            "Пожалуйста, используйте кнопки для выбора 👇",
            reply_markup=KEYBOARDS['likes']
        )
        return LIKES

    if user_answer == '✅ Завершить выбор':
        if not user_data['likes']:
            await update.message.reply_text(
                "Пожалуйста, выберите хотя бы один вариант перед завершением 👇",
                reply_markup=KEYBOARDS['likes']
            )
            return LIKES

        await update.message.reply_text(
            "Хотите добавить комментарий или уточнение к отзыву?\n\n"
            "Напишите ваш комментарий или нажмите 'Пропустить'",
            reply_markup=KEYBOARDS['skip']
        )
        user_data['answers'] = []
        return COMMENT

    if user_answer in user_data['likes']:
        user_data['likes'].remove(user_answer)
        action = "убрано"
    else:
        user_data['likes'].append(user_answer)
        action = "добавлено"

    selected_text = ", ".join(user_data['likes']) if user_data['likes'] else "пока ничего не выбрано"

    await update.message.reply_text(
        f"{user_answer} {action}\n\n"
        f"Выбрано: {selected_text}\n\n"
        "Продолжайте выбирать или нажмите '✅ Завершить выбор'",
        reply_markup=KEYBOARDS['likes']
    )
    return LIKES

async def handle_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_data = context.user_data
    user_answer = update.message.text

    if user_answer == 'Пропустить':
        user_data['answers'].append("")
    else:
        user_data['answers'].append(user_answer)

    await update.message.reply_text(
        "Посоветуете своим знакомым наше агентство?",
        reply_markup=KEYBOARDS['recommendation']
    )
    return RECOMMENDATION

async def handle_recommendation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_data = context.user_data
    user_answer = update.message.text

    if user_answer not in ['✅ Да', '❌ Нет']:
        await update.message.reply_text(
            "Пожалуйста, используйте кнопки для ответа 👇",
            reply_markup=KEYBOARDS['recommendation']
        )
        return RECOMMENDATION

    user_data['recommendation'] = user_answer

    # Показываем сводку
    summary_text = "Проверьте ваши ответы:\n\n"
    summary_text += f"Пол: {user_data['gender']}\n"
    summary_text += f"Услуга: {user_data['service']}\n"
    summary_text += f"Понравилось: {', '.join(user_data['likes'])}\n"
    if user_data['answers'] and user_data['answers'][0]:
        summary_text += f"Комментарий: {user_data['answers'][0]}\n"
    summary_text += f"Рекомендация: {user_data['recommendation']}\n\n"
    summary_text += "Всё верно?"

    await update.message.reply_text(
        summary_text,
        reply_markup=KEYBOARDS['confirmation']
    )
    return FINAL_CONFIRMATION

async def handle_final_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_data = context.user_data
    user_answer = update.message.text

    if user_answer not in ['✅ Да, все верно', '❌ Нет, исправить']:
        await update.message.reply_text(
            "Пожалуйста, используйте кнопки для ответа 👇",
            reply_markup=KEYBOARDS['confirmation']
        )
        return FINAL_CONFIRMATION

    if user_answer == '✅ Да, все верно':
        await update.message.reply_text(
            "✨ Генерируем ваш отзыв...\n\nЭто займет несколько секунд.",
            reply_markup=ReplyKeyboardRemove()
        )

        # Генерируем отзыв
        generated_review = generate_review(
            user_data['gender'], 
            user_data['service'], 
            user_data['likes'],
            user_data['recommendation'],
            user_data['answers']
        )

        # Сохраняем в базу
        user_id = update.message.from_user.id
        user_name = update.message.from_user.username or update.message.from_user.first_name
        save_to_db(
            user_id, user_name, user_data['gender'], 
            user_data['service'], user_data['likes'],
            user_data['recommendation'], user_data['answers'], 
            generated_review
        )

        # Формируем единое сообщение с отзывом и инструкциями
        final_message = (
            f"🎉 Готово! Вот ваш отзыв:\n\n"
            f"`{generated_review}`\n\n"
            f"💖 Большое спасибо! Ваше мнение очень важно для нас.\n\n"
            f"🚀 *А теперь отзыв нужно непременно опубликовать!* 😊\n\n"
            f"📋 *Как это сделать:*\n\n"
            f"1. 🏢 Выберите площадку, на которой состоялась сделка\n"
            f"2. 🔍 Найдите на странице кнопку \"Написать отзыв\"\n"  
            f"3. 🔐 Войдите в аккаунт, если требуется\n"
            f"4. 📋 Скопируйте получившийся текст, вставьте в соответствующее окошко и опубликуйте отзыв\n\n"
            f"⭐ *Ещё раз благодарим вас!* 🙏"
        )

        await update.message.reply_text(
            final_message,
            parse_mode='Markdown',
            reply_markup=PLATFORM_BUTTONS
        )

        await update.message.reply_text(
            "Хотите оставить еще один отзыв? Напишите /start"
        )

    else:
        await update.message.reply_text(
            "Хорошо, давайте начнем заново.",
            reply_markup=ReplyKeyboardRemove()
        )
        await update.message.reply_text("Напишите /start")

    user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "❌ Опрос прерван. Если у вас есть время оставить отзыв позже, просто напишите /start",
        reply_markup=ReplyKeyboardRemove()
    )
    context.user_data.clear()
    return ConversationHandler.END

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print(f"Произошла ошибка: {context.error}")
    if update and update.message:
        await update.message.reply_text(
            "⚠️ Произошла непредвиденная ошибка. Давайте начнем заново. Напишите /start",
            reply_markup=ReplyKeyboardRemove()
        )

def main():
    print("Запускаю бота с новой генерацией отзывов...")
    init_database()

    application = Application.builder().token(TOKEN).build()
    application.add_error_handler(error_handler)

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            GENDER: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_gender)],
            SERVICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_service)],
            LIKES: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_likes)],
            COMMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_comment)],
            RECOMMENDATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_recommendation)],
            FINAL_CONFIRMATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_final_confirmation)]
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )

    application.add_handler(conv_handler)

    print("Бот с новой генерацией отзывов запущен! Проверьте Telegram.")
    application.run_polling()

if __name__ == '__main__':
    main()

