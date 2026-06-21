import requests
from config import TOKEN
from datetime import time
from zoneinfo import ZoneInfo
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (Application, CommandHandler, MessageHandler, ContextTypes, filters)


user_states = {}
user_cities = {}
weather_subscribers = set()
user_reminders = {}
def main_keyboard():
    return ReplyKeyboardMarkup(
        [
            ["Напоминание", "Погода"],
            ["Мои напоминания"],
            ["Удалить напоминание"],
            ["Отмена"]
        ],
        resize_keyboard=True
    )

def weather_keyboard():
    return ReplyKeyboardMarkup(
        [
            ["Показать прогноз"],
            ["Изменить город"],
            ["Подписаться на уведомления о погоде"],
            ["Отписаться"],
            ["Главное меню"]
        ],
        resize_keyboard=True
    )

def get_week_weather(city):

    try:

        geo_url = (
            "https://geocoding-api.open-meteo.com/v1/search"
            f"?name={city}"
            "&count=1"
            "&language=ru"
            "&format=json"
        )

        geo_data = requests.get(
            geo_url,
            timeout=10
        ).json()

        if "results" not in geo_data:
            return "❌ Город не найден."

        lat = geo_data["results"][0]["latitude"]
        lon = geo_data["results"][0]["longitude"]

        weather_url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={lat}"
            f"&longitude={lon}"
            "&daily=temperature_2m_max,"
            "temperature_2m_min,"
            "weather_code"
            "&forecast_days=7"
            "&timezone=auto"
        )

        weather = requests.get(
            weather_url,
            timeout=10
        ).json()

        daily = weather["daily"]

        weather_codes = {
            0: "☀ Ясно",
            1: "🌤 Преимущественно ясно",
            2: "⛅ Переменная облачность",
            3: "☁ Пасмурно",
            45: "🌫 Туман",
            48: "🌫 Изморозь",
            51: "🌦 Морось",
            53: "🌦 Морось",
            55: "🌦 Сильная морось",
            61: "🌧 Дождь",
            63: "🌧 Дождь",
            65: "🌧 Сильный дождь",
            71: "❄ Снег",
            73: "❄ Снег",
            75: "❄ Сильный снег",
            80: "🌦 Ливень",
            81: "🌦 Ливень",
            82: "⛈ Сильный ливень",
            95: "⛈ Гроза"
        }

        result = f"🌦 Прогноз на неделю\n📍 {city}\n\n"

        for i in range(7):

            result += (
                f"📅 {daily['time'][i]}\n"
                f"🌡 Днем: {daily['temperature_2m_max'][i]:.0f}°C\n"
                f"🌙 Ночью: {daily['temperature_2m_min'][i]:.0f}°C\n"
                f"{weather_codes.get(daily['weather_code'][i], 'Неизвестно')}\n\n"
            )

        return result

    except Exception as e:
        return f"Ошибка: {e}"

async def reminder_callback(
        context: ContextTypes.DEFAULT_TYPE
):
    job = context.job

    await context.bot.send_message(
        chat_id=job.data["chat_id"],
        text=f"⏰ Напоминание\n\n{job.data['text']}"
    )

    user_id = job.data["chat_id"]

    if user_id in user_reminders:
        user_reminders[user_id] = [
            r for r in user_reminders[user_id]
            if r["job"] != job
        ]
async def weekly_weather(
        context: ContextTypes.DEFAULT_TYPE
):

    for user_id in weather_subscribers:

        city = user_cities.get(user_id)

        if not city:
            continue

        try:

            weather = get_week_weather(city)

            await context.bot.send_message(
                chat_id=user_id,
                text=weather
            )

        except Exception as e:
            print(e)


async def start(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE
):

    await update.message.reply_text(
        "Добро пожаловать! Я помогу облегчить тебе твой день😊.",
        reply_markup=main_keyboard()
    )

async def handle_message(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE
):

    user_id = update.effective_user.id
    text = update.message.text.strip()


    if text == "Отмена":

        user_states.pop(user_id, None)

        await update.message.reply_text(
            "❌ Действие отменено.",
            reply_markup=main_keyboard()
        )
        return


    if text == "Главное меню":

        await update.message.reply_text(
            "Главное меню",
            reply_markup=main_keyboard()
        )
        return

    if text == "Погода":

        await update.message.reply_text(
            "Меню погоды",
            reply_markup=weather_keyboard()
        )
        return

    if text == "Показать прогноз":

        city = user_cities.get(user_id)

        if not city:

            await update.message.reply_text(
                "Сначала выберите город."
            )
            return

        await update.message.reply_text(
            get_week_weather(city)
        )
        return

    if text == "Изменить город":

        user_states[user_id] = {
            "step": "waiting_city"
        }

        await update.message.reply_text(
            "Введите название города:"
        )
        return

    if text == "Подписаться на уведомления о погоде":

        if user_id not in user_cities:

            await update.message.reply_text(
                "Сначала выберите город."
            )
            return

        weather_subscribers.add(user_id)

        await update.message.reply_text(
            "✅ Подписка оформлена."
        )
        return

    if text == "Отписаться":

        weather_subscribers.discard(user_id)

        await update.message.reply_text(
            "❌ Подписка отключена."
        )
        return

    if text == "Напоминание":

        user_states[user_id] = {
            "step": "waiting_text"
        }

        await update.message.reply_text(
            "Введите текст напоминания:"
        )
        return

    if text == "Мои напоминания":

        reminders = user_reminders.get(user_id, [])

        if not reminders:
            await update.message.reply_text(
                "📭 У вас нет активных напоминаний."
            )
            return

        msg = "📋 Ваши напоминания:\n\n"

        for i, reminder in enumerate(reminders, start=1):
            msg += f"{i}. {reminder['text']}\n"

        await update.message.reply_text(msg)
        return

    if text == "Удалить напоминание":

        reminders = user_reminders.get(user_id, [])

        if not reminders:
            await update.message.reply_text(
                "📭 Нет активных напоминаний."
            )
            return

        msg = "Введите номер напоминания:\n\n"

        for i, reminder in enumerate(reminders, start=1):
            msg += f"{i}. {reminder['text']}\n"

        user_states[user_id] = {
            "step": "delete_reminder"
        }

        await update.message.reply_text(msg)
        return


    if user_id in user_states:

        state = user_states[user_id]


        if state["step"] == "delete_reminder":

            if not text.isdigit():
                await update.message.reply_text(
                    "Введите номер."
                )
                return

            reminders = user_reminders.get(user_id, [])

            index = int(text) - 1

            if index < 0 or index >= len(reminders):
                await update.message.reply_text(
                    "Неверный номер."
                )
                return

            reminder = reminders.pop(index)

            reminder["job"].schedule_removal()

            del user_states[user_id]

            await update.message.reply_text(
                "✅ Напоминание удалено.",
                reply_markup=main_keyboard()
            )
            return

        if state["step"] == "waiting_city":

            city = text

            geo_url = (
                "https://geocoding-api.open-meteo.com/v1/search"
                f"?name={city}"
                "&count=1"
            )

            geo = requests.get(
                geo_url,
                timeout=10
            ).json()

            if "results" not in geo:

                await update.message.reply_text(
                    "❌ Город не найден."
                )
                return

            user_cities[user_id] = city

            del user_states[user_id]

            await update.message.reply_text(
                f"✅ Город сохранён: {city}"
            )
            return

        if state["step"] == "waiting_text":

            state["text"] = text
            state["step"] = "waiting_unit"

            await update.message.reply_text(
                "Выберите единицу времени:",
                reply_markup=ReplyKeyboardMarkup(
                    [
                        ["Минуты"],
                        ["Часы"],
                        ["Дни"],
                        ["Отмена"]
                    ],
                    resize_keyboard=True
                )
            )
            return

        if state["step"] == "waiting_unit":

            if text == "Минуты":
                state["unit"] = 60
                state["unit_name"] = "минут"

            elif text == "Часы":
                state["unit"] = 3600
                state["unit_name"] = "часов"

            elif text == "Дни":
                state["unit"] = 86400
                state["unit_name"] = "дней"

            else:

                await update.message.reply_text(
                    "Выберите кнопку."
                )
                return

            state["step"] = "waiting_value"

            await update.message.reply_text(
                "Введите количество:"
            )
            return

        if state["step"] == "waiting_value":

            if not text.isdigit():

                await update.message.reply_text(
                    "Введите число."
                )
                return

            value = int(text)

            if value <= 0:

                await update.message.reply_text(
                    "Введите число больше 0."
                )
                return

            seconds = value * state["unit"]

            job = context.job_queue.run_once(
                reminder_callback,
                when=seconds,
                data={
                    "chat_id": user_id,
                    "text": state["text"]
                }
            )

            if user_id not in user_reminders:
                user_reminders[user_id] = []

            user_reminders[user_id].append({
                "job": job,
                "text": state["text"]
            })

            del user_states[user_id]

            await update.message.reply_text(
                f"✅ Напоминание создано через {value} {state['unit_name']}",
                reply_markup=main_keyboard()
            )

            return

    await update.message.reply_text(
        "Используйте кнопки меню."
    )
def main():
    app = (
        Application.builder()
        .token(TOKEN)
        .build()
    )

    app.add_handler(
        CommandHandler(
            "start",
            start
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        )
    )

    app.job_queue.run_daily(
        weekly_weather,
        time=time(
            7,
            30,
            tzinfo=ZoneInfo("Europe/Stockholm")
        ),
        days=(6,)
    )
    app.run_polling()
if __name__ == "__main__":
    main()