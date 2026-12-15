import os
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

from games import MAX_BET, STARTING_BALANCE, play_dice, play_slots


ROOT = Path(__file__).parent
if os.environ.get("VERCEL"):
    DATABASE = "/tmp/bbcasino.sqlite3"
else:
    DATABASE = os.environ.get("DATABASE_PATH", str(ROOT / "instance" / "bbcasino.sqlite3"))

app = Flask(__name__)
secret_key = os.environ.get("SECRET_KEY")
if os.environ.get("VERCEL") and not secret_key:
    raise RuntimeError("Set a stable SECRET_KEY environment variable in Vercel.")
app.config["SECRET_KEY"] = secret_key or secrets.token_hex(32)
app.config["DATABASE"] = DATABASE
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
CSRFProtect(app)

TRANSLATIONS = {
    "ru": {
        "language_label": "Язык", "games": "Игры", "history": "История", "profile": "Профиль",
        "login": "Войти", "logout": "Выйти", "register": "Создать аккаунт",
        "welcome": "Добро пожаловать в BBCasino", "motto": "Удача любит смелых.",
        "virtual_currency": "Виртуальная валюта",
        "about_title": "О проекте",
        "about_text": "BBCasino — учебный симулятор казино. Изучайте игровые механики, используя только виртуальные ₸.",
        "process_title": "Как это работает",
        "process_note": "Три простых шага — и можно начать игру.",
        "process_account": "Создайте аккаунт и получите стартовый баланс.",
        "process_play": "Выберите слоты или кубик и сделайте виртуальную ставку.",
        "process_result": "Смотрите новый баланс и историю операций.",
        "projects_note": "В симуляторе доступны два игровых режима.",
        "safety_title": "Безопасная учебная игра",
        "casino_team": "Команда",
        "team_title": "Вымышленная команда казино",
        "team_description": "Три ИИ-персонажа созданы для атмосферы BBCasino и не являются реальными владельцами или сотрудниками.",
        "team_role_one": "Стратег",
        "team_text_one": "Любит ясные правила и продуманные решения.",
        "team_role_two": "Хранитель атмосферы",
        "team_text_two": "Создаёт настроение вечернего игрового зала.",
        "team_role_three": "Знаток игр",
        "team_text_three": "Знает правила слотов и игры с кубиком.",
        "fictional_character_alt": "Вымышленный персонаж BBCasino",
        "real_money": "Реальные деньги",
        "tagline": "Классика казино, золотой свет и только виртуальные ₸.",
        "hero_pitch": "Выбери игру, проверь стратегию и наслаждайся атмосферой — без реальных ставок.",
        "hero_image_alt": "Модель в элегантном вечернем образе",
        "age_rating": "18+",
        "age_notice": "18+ · Учебный симулятор: только виртуальные ₸, без реальных ставок и денежных призов.",
        "no_real_money": "Без реальных денег, платежей и вывода средств.",
        "create_account": "Создать аккаунт", "starting_balance": "Стартовый баланс",
        "disclaimer": "Виртуальные ₸ не имеют денежной стоимости и не обмениваются на товары или услуги.",
        "login_title": "Вход в аккаунт", "register_title": "Регистрация",
        "username_label": "Имя пользователя", "password_label": "Пароль",
        "repeat_password": "Повторите пароль", "need_account": "Нет аккаунта?",
        "have_account": "Уже есть аккаунт?", "games_title": "Игровой зал",
        "birth_date_label": "Дата рождения", "age_confirmation": "Подтверждаю, что мне исполнилось 18 лет.",
        "age_confirm_required": "Подтвердите, что вам исполнилось 18 лет.",
        "age_restricted": "Регистрация и вход доступны только лицам от 18 лет.",
        "age_verification_prompt": "Для этого аккаунта подтвердите возраст, указав дату рождения.",
        "greeting": "Добро пожаловать", "balance": "Ваш баланс",
        "daily_reward_title": "Бонус за серию игр",
        "daily_reward_description": "Играй в наше казино 7 дней подряд и получи 10 000 виртуальных ₸.",
        "daily_reward_progress": "Текущая серия: {days} из 7 дней.",
        "daily_reward_unlocked": "Условие выполнено! Забери разовый бонус 10 000 ₸.",
        "daily_reward_button": "Получить 10 000 ₸",
        "daily_reward_claimed_message": "Разовый бонус 10 000 ₸ уже получен.",
        "daily_reward_not_ready": "Чтобы получить бонус, сыграй хотя бы в один раунд 7 дней подряд.",
        "daily_reward_success": "Начислен разовый бонус за 7 дней: 10 000 виртуальных ₸.",
        "daily_reward_credit": "Бонус за 7 дней",
        "rules": "Правила", "slots": "Золотые слоты",
        "slots_description": "Три барабана. Соберите одинаковые символы, чтобы выиграть.",
        "slots_rules": "Два совпадения: ×1. Три: ×4. Три ⭐: ×5.",
        "dice": "Высокий / низкий", "dice_description": "Угадайте диапазон числа на кубике.",
        "dice_rules": "Низкий: 1–3. Высокий: 4–6. Верный ответ: ×2.",
        "wager": "Ставка, виртуальные ₸", "spin": "Крутить барабаны",
        "roll_low": "Низкий · 1–3", "roll_high": "Высокий · 4–6", "play": "Играть",
        "disclaimer_title": "Только учебная игра", "history_title": "История операций",
        "history_empty": "Операций пока нет.", "date": "Дата и время",
        "operation": "Операция", "change": "Изменение", "balance_after": "Баланс после",
        "starting_credit": "Стартовый баланс", "refill_credit": "Демо-пополнение",
        "game_round": "Игровой раунд", "stake_label": "Ставка",
        "profile_title": "Личный кабинет", "rounds_played": "Раундов сыграно",
        "rounds_won": "Раундов с выигрышем", "net_result": "Общий результат",
        "account_name": "Имя пользователя", "registered": "Дата регистрации",
        "data_notice": "Данные аккаунта хранятся в SQLite.", "footer": "Учебный симулятор · Только виртуальные ₸",
        "username_error": "Имя должно содержать 3–20 букв, цифр или знаков _ -.",
        "password_error": "Пароль должен содержать не менее 8 символов.",
        "password_mismatch": "Пароли не совпадают.", "username_taken": "Это имя уже занято.",
        "invalid_login": "Неверное имя пользователя или пароль.",
        "registered_message": "Аккаунт создан. Начислено 10 000 виртуальных ₸.",
        "login_message": "Вы вошли в аккаунт.", "logout_message": "Вы вышли из аккаунта.",
        "wager_error": "Ставка должна быть целым числом от 1 до {maximum}.",
        "balance_error": "На балансе недостаточно виртуальных ₸.",
        "choice_error": "Выберите низкий или высокий результат.",
        "round_win": "Вы выиграли", "round_near": "Есть совпадение",
        "round_loss": "Нет совпадений", "dice_win": "Вы угадали",
        "dice_loss": "Не угадали", "slots_result": "Слоты: {symbols}",
        "dice_result": "На кубике выпало {roll}",
        "result_message": "{outcome}. Возврат: {payout} ₸. Баланс изменился на {net} ₸.",
    },
    "kk": {
        "language_label": "Тіл", "games": "Ойындар", "history": "Тарих", "profile": "Профиль",
        "login": "Кіру", "logout": "Шығу", "register": "Тіркелу",
        "welcome": "BBCasino-ға қош келдіңіз", "motto": "Сәттілік батылдарды жақсы көреді.",
        "virtual_currency": "Виртуалды валюта",
        "about_title": "Жоба туралы",
        "about_text": "BBCasino — оқу казино симуляторы. Ойын механикасын тек виртуалды ₸ қолданып үйреніңіз.",
        "process_title": "Бұл қалай жұмыс істейді",
        "process_note": "Үш қарапайым қадам — ойынды бастауға дайынсыз.",
        "process_account": "Аккаунт ашып, бастапқы баланс алыңыз.",
        "process_play": "Слотты немесе сүйекті таңдап, виртуалды ставка жасаңыз.",
        "process_result": "Жаңа баланс пен операциялар тарихын көріңіз.",
        "projects_note": "Симуляторда екі ойын режимі бар.",
        "safety_title": "Қауіпсіз оқу ойыны",
        "casino_team": "Команда",
        "team_title": "Казиноның ойдан шығарылған командасы",
        "team_description": "Үш ИИ кейіпкері BBCasino атмосферасы үшін жасалған және нақты иелері немесе қызметкерлері емес.",
        "team_role_one": "Стратег",
        "team_text_one": "Нақты ережелер мен ойластырылған шешімдерді ұнатады.",
        "team_role_two": "Атмосфера шебері",
        "team_text_two": "Кешкі ойын залының көңіл күйін қалыптастырады.",
        "team_role_three": "Ойын білгірі",
        "team_text_three": "Слоттар мен сүйек ойынының ережелерін біледі.",
        "fictional_character_alt": "BBCasino ойдан шығарылған кейіпкері",
        "real_money": "Нақты ақша",
        "tagline": "Казино классикасы, алтын сәуле және тек виртуалды ₸.",
        "hero_pitch": "Ойынды таңда, стратегияңды сына және атмосферадан ләззат ал — нақты ставкасыз.",
        "hero_image_alt": "Кешкі сәнді киімдегі модель",
        "age_rating": "18+",
        "age_notice": "18+ · Оқу симуляторы: тек виртуалды ₸, нақты ставкалар мен ақшалай сыйлықтар жоқ.",
        "no_real_money": "Нақты ақша, төлемдер және қаражатты шығару жоқ.",
        "create_account": "Аккаунт ашу", "starting_balance": "Бастапқы баланс",
        "disclaimer": "Виртуалды ₸ ақша құнына ие емес және тауарға айырбасталмайды.",
        "login_title": "Аккаунтқа кіру", "register_title": "Тіркелу",
        "username_label": "Пайдаланушы аты", "password_label": "Құпиясөз",
        "repeat_password": "Құпиясөзді қайталаңыз", "need_account": "Аккаунтыңыз жоқ па?",
        "have_account": "Аккаунтыңыз бар ма?", "games_title": "Ойын залы",
        "birth_date_label": "Туған күні", "age_confirmation": "18 жасқа толғанымды растаймын.",
        "age_confirm_required": "18 жасқа толғаныңызды растаңыз.",
        "age_restricted": "Тіркелу және кіру тек 18 жастан бастап рұқсат етіледі.",
        "age_verification_prompt": "Бұл аккаунт үшін туған күніңізді көрсетіп, жасыңызды растаңыз.",
        "greeting": "Қош келдіңіз", "balance": "Балансыңыз",
        "daily_reward_title": "Ойын сериясының бонусы",
        "daily_reward_description": "Казинода 7 күн қатарынан ойнап, 10 000 виртуалды ₸ ал.",
        "daily_reward_progress": "Қазіргі серия: 7 күннің {days} күні.",
        "daily_reward_unlocked": "Шарт орындалды! Бір реттік 10 000 ₸ бонусын ал.",
        "daily_reward_button": "10 000 ₸ алу",
        "daily_reward_claimed_message": "Бір реттік 10 000 ₸ бонусы алынды.",
        "daily_reward_not_ready": "Бонус алу үшін 7 күн қатарынан кемінде бір раунд ойна.",
        "daily_reward_success": "7 күндік серия үшін бір реттік 10 000 виртуалды ₸ бонусы қосылды.",
        "daily_reward_credit": "7 күндік бонус",
        "rules": "Ережелер", "slots": "Алтын слоттар",
        "slots_description": "Үш барабан. Ұту үшін бірдей таңбаларды жинаңыз.",
        "slots_rules": "Екі сәйкестік: ×1. Үшеуі: ×4. Үш ⭐: ×5.",
        "dice": "Жоғары / төмен", "dice_description": "Сүйектегі сан аралығын табыңыз.",
        "dice_rules": "Төмен: 1–3. Жоғары: 4–6. Дұрыс жауап: ×2.",
        "wager": "Ставка, виртуалды ₸", "spin": "Барабандарды айналдыру",
        "roll_low": "Төмен · 1–3", "roll_high": "Жоғары · 4–6", "play": "Ойнау",
        "disclaimer_title": "Тек оқу ойыны", "history_title": "Операциялар тарихы",
        "history_empty": "Әзірше операциялар жоқ.", "date": "Күні мен уақыты",
        "operation": "Операция", "change": "Өзгеріс", "balance_after": "Операциядан кейінгі баланс",
        "starting_credit": "Бастапқы баланс", "refill_credit": "Демо толықтыру",
        "game_round": "Ойын раунды", "stake_label": "Ставка",
        "profile_title": "Жеке кабинет", "rounds_played": "Ойналған раундтар",
        "rounds_won": "Ұтысты раундтар", "net_result": "Жалпы нәтиже",
        "account_name": "Пайдаланушы аты", "registered": "Тіркелген күні",
        "data_notice": "Аккаунт деректері SQLite-та сақталады.", "footer": "Оқу симуляторы · Тек виртуалды ₸",
        "username_error": "Аты 3–20 әріптен, саннан немесе _ - таңбасынан тұруы керек.",
        "password_error": "Құпиясөз кемінде 8 таңбадан тұруы керек.",
        "password_mismatch": "Құпиясөздер сәйкес емес.", "username_taken": "Бұл ат бос емес.",
        "invalid_login": "Пайдаланушы аты немесе құпиясөз қате.",
        "registered_message": "Аккаунт ашылды. 10 000 виртуалды ₸ қосылды.",
        "login_message": "Аккаунтқа кірдіңіз.", "logout_message": "Аккаунттан шықтыңыз.",
        "wager_error": "Ставка 1 мен {maximum} аралығындағы бүтін сан болуы керек.",
        "balance_error": "Баланста виртуалды ₸ жеткіліксіз.",
        "choice_error": "Төмен немесе жоғары нәтижені таңдаңыз.",
        "round_win": "Ұттыңыз", "round_near": "Сәйкестік бар",
        "round_loss": "Сәйкестік жоқ", "dice_win": "Дұрыс таптыңыз",
        "dice_loss": "Таба алмадыңыз", "slots_result": "Слоттар: {symbols}",
        "dice_result": "Сүйекте {roll} саны түсті",
        "result_message": "{outcome}. Қайтарым: {payout} ₸. Баланс {net} ₸ өзгерді.",
    },
    "en": {
        "language_label": "Language", "games": "Games", "history": "History", "profile": "Profile",
        "login": "Sign in", "logout": "Sign out", "register": "Create account",
        "welcome": "Welcome to BBCasino", "motto": "Fortune favors the bold.",
        "virtual_currency": "Virtual currency",
        "about_title": "About the project",
        "about_text": "BBCasino is an educational casino simulator. Explore game mechanics using virtual ₸ only.",
        "process_title": "How it works",
        "process_note": "Three simple steps to start playing.",
        "process_account": "Create an account and receive a starting balance.",
        "process_play": "Choose slots or dice and place a virtual wager.",
        "process_result": "View your new balance and transaction history.",
        "projects_note": "The simulator includes two game modes.",
        "safety_title": "Safe educational game",
        "casino_team": "The team",
        "team_title": "Fictional casino team",
        "team_description": "These three AI-generated characters were created for BBCasino's atmosphere; they are not real owners or employees.",
        "team_role_one": "The Strategist",
        "team_text_one": "Values clear rules and thoughtful decisions.",
        "team_role_two": "The Host",
        "team_text_two": "Sets the mood for the evening game room.",
        "team_role_three": "The Game Expert",
        "team_text_three": "Knows the slots and dice rules.",
        "fictional_character_alt": "Fictional BBCasino character",
        "real_money": "Real money",
        "tagline": "Casino classics, golden light, and virtual ₸ only.",
        "hero_pitch": "Choose a game, test your strategy, and enjoy the atmosphere—without real-money bets.",
        "hero_image_alt": "Model wearing an elegant evening outfit",
        "age_rating": "18+",
        "age_notice": "18+ · Educational simulator: virtual ₸ only, with no real-money bets or cash prizes.",
        "no_real_money": "No real money, payments, or withdrawals.",
        "create_account": "Create account", "starting_balance": "Starting balance",
        "disclaimer": "Virtual ₸ have no monetary value and cannot be exchanged for goods or services.",
        "login_title": "Sign in", "register_title": "Create an account",
        "username_label": "Username", "password_label": "Password",
        "repeat_password": "Repeat password", "need_account": "New here?",
        "have_account": "Already have an account?", "games_title": "Game room",
        "birth_date_label": "Date of birth", "age_confirmation": "I confirm that I am at least 18 years old.",
        "age_confirm_required": "Confirm that you are at least 18 years old.",
        "age_restricted": "Registration and sign-in are for people aged 18 and over only.",
        "age_verification_prompt": "Confirm your age for this account by entering your date of birth.",
        "greeting": "Welcome", "balance": "Your balance",
        "daily_reward_title": "7-day streak bonus",
        "daily_reward_description": "Play our casino for 7 days in a row and receive 10,000 virtual ₸.",
        "daily_reward_progress": "Current streak: {days} of 7 days.",
        "daily_reward_unlocked": "You did it! Claim your one-time 10,000 ₸ bonus.",
        "daily_reward_button": "Claim 10,000 ₸",
        "daily_reward_claimed_message": "Your one-time 10,000 ₸ bonus has already been claimed.",
        "daily_reward_not_ready": "Play at least one round for 7 consecutive days to unlock the bonus.",
        "daily_reward_success": "One-time 10,000 virtual ₸ bonus for your 7-day streak credited.",
        "daily_reward_credit": "7-day streak bonus",
        "rules": "Rules", "slots": "Golden Slots",
        "slots_description": "Three reels. Match symbols to win.",
        "slots_rules": "Two matches: ×1. Three: ×4. Three ⭐: ×5.",
        "dice": "High / Low", "dice_description": "Guess the dice range.",
        "dice_rules": "Low: 1–3. High: 4–6. Correct guess: ×2.",
        "wager": "Stake, virtual ₸", "spin": "Spin the reels",
        "roll_low": "Low · 1–3", "roll_high": "High · 4–6", "play": "Play",
        "disclaimer_title": "For learning only", "history_title": "Transaction history",
        "history_empty": "No transactions yet.", "date": "Date and time",
        "operation": "Operation", "change": "Change", "balance_after": "Balance after",
        "starting_credit": "Starting balance", "refill_credit": "Demo top-up",
        "game_round": "Game round", "stake_label": "Stake",
        "profile_title": "Your profile", "rounds_played": "Rounds played",
        "rounds_won": "Winning rounds", "net_result": "Net result",
        "account_name": "Username", "registered": "Registration date",
        "data_notice": "Account data is saved in SQLite.", "footer": "Educational simulator · Virtual ₸ only",
        "username_error": "Use 3–20 letters, digits, underscores, or hyphens.",
        "password_error": "Password must contain at least 8 characters.",
        "password_mismatch": "Passwords do not match.", "username_taken": "That username is taken.",
        "invalid_login": "Incorrect username or password.",
        "registered_message": "Account created. 10,000 virtual ₸ credited.",
        "login_message": "You are signed in.", "logout_message": "You are signed out.",
        "wager_error": "Stake must be a whole number from 1 to {maximum}.",
        "balance_error": "Not enough virtual ₸ in your balance.",
        "choice_error": "Choose Low or High.",
        "round_win": "You won", "round_near": "A match",
        "round_loss": "No matches", "dice_win": "Correct guess",
        "dice_loss": "Wrong guess", "slots_result": "Slots: {symbols}",
        "dice_result": "The die landed on {roll}",
        "result_message": "{outcome}. Payout: {payout} ₸. Balance change: {net} ₸.",
    },
}


def translate(key, language=None, **values):
    language = language or session.get("language", "ru")
    text = TRANSLATIONS.get(language, TRANSLATIONS["ru"]).get(key, key)
    return text.format(**values) if values else text


@app.context_processor
def add_template_values():
    language = session.get("language", "ru")
    values = TRANSLATIONS[language].copy()
    values["current_language"] = language
    values["translations"] = TRANSLATIONS[language]
    return values


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def initialize_database():
    database = app.config["DATABASE"]
    Path(database).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database)
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            balance INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            age_verified INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            kind TEXT NOT NULL,
            game_code TEXT,
            result_code TEXT,
            result_detail TEXT,
            stake INTEGER NOT NULL DEFAULT 0,
            amount INTEGER NOT NULL,
            balance_after INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS daily_activity (
            user_id INTEGER NOT NULL REFERENCES users(id),
            activity_date TEXT NOT NULL,
            PRIMARY KEY (user_id, activity_date)
        );
        CREATE TABLE IF NOT EXISTS daily_reward_claims (
            user_id INTEGER PRIMARY KEY REFERENCES users(id),
            claimed_at TEXT NOT NULL
        );
        """
    )
    user_columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
    if "age_verified" not in user_columns:
        connection.execute(
            "ALTER TABLE users ADD COLUMN age_verified INTEGER NOT NULL DEFAULT 0"
        )
    connection.commit()
    connection.close()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def current_date():
    return datetime.now(timezone.utc).date()


def is_at_least_18(birth_date_value, today=None):
    try:
        birth_date = date.fromisoformat(birth_date_value)
    except (TypeError, ValueError):
        return False

    today = today or current_date()
    if birth_date > today:
        return False

    age = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        age -= 1
    return age >= 18


def daily_activity_status(user_id, today=None):
    today = today or current_date()
    rows = get_db().execute(
        "SELECT activity_date FROM daily_activity WHERE user_id = ? ORDER BY activity_date DESC",
        (user_id,),
    ).fetchall()
    played_dates = [date.fromisoformat(row["activity_date"]) for row in rows]
    if not played_dates:
        return 0, False

    current_streak = 0
    if 0 <= (today - played_dates[0]).days <= 1:
        expected_date = played_dates[0]
        for played_date in played_dates:
            if played_date != expected_date:
                break
            current_streak += 1
            expected_date -= timedelta(days=1)

    longest_streak = 0
    streak = 0
    previous_date = None
    for played_date in reversed(played_dates):
        if previous_date is None or played_date - previous_date == timedelta(days=1):
            streak += 1
        else:
            longest_streak = max(longest_streak, streak)
            streak = 1
        previous_date = played_date
    longest_streak = max(longest_streak, streak)
    return current_streak, longest_streak >= 7


def login_required(view):
    @wraps(view)
    def check_login(*args, **kwargs):
        if not g.user:
            flash(translate("invalid_login"), "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return check_login


@app.before_request
def load_user():
    user_id = session.get("user_id")
    g.user = None
    if user_id:
        user = get_db().execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if user and user["age_verified"]:
            g.user = user
        else:
            session.pop("user_id", None)


@app.teardown_appcontext
def close_database(_error=None):
    connection = g.pop("db", None)
    if connection:
        connection.close()


@app.get("/")
def index():
    if g.user:
        return redirect(url_for("games_page"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    username = request.form.get("username", "").strip()
    if request.method == "POST":
        password = request.form.get("password", "")
        repeated_password = request.form.get("repeat_password", "")

        if request.form.get("age_confirmed") != "yes":
            flash(translate("age_confirm_required"), "error")
        elif not is_at_least_18(request.form.get("birth_date")):
            flash(translate("age_restricted"), "error")
        elif not re.fullmatch(r"[\w-]{3,20}", username):
            flash(translate("username_error"), "error")
        elif len(password) < 8:
            flash(translate("password_error"), "error")
        elif password != repeated_password:
            flash(translate("password_mismatch"), "error")
        else:
            created_at = now()
            try:
                cursor = get_db().execute(
                    """INSERT INTO users
                       (username, password_hash, balance, created_at, age_verified)
                       VALUES (?, ?, ?, ?, 1)""",
                    (username, generate_password_hash(password), STARTING_BALANCE, created_at),
                )
                user_id = cursor.lastrowid
                get_db().execute(
                    """INSERT INTO transactions
                       (user_id, kind, amount, balance_after, created_at)
                       VALUES (?, 'starting', ?, ?, ?)""",
                    (user_id, STARTING_BALANCE, STARTING_BALANCE, created_at),
                )
                get_db().commit()
            except sqlite3.IntegrityError:
                get_db().rollback()
                flash(translate("username_taken"), "error")
            else:
                session.clear()
                session["user_id"] = user_id
                flash(translate("registered_message"), "success")
                return redirect(url_for("games_page"))

    return render_template("auth.html", mode="register", username=username)


@app.route("/login", methods=["GET", "POST"])
def login():
    username = request.form.get("username", "").strip()
    age_check_required = False
    if request.method == "POST":
        user = get_db().execute(
            "SELECT id, password_hash, age_verified FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        password = request.form.get("password", "")

        if not user or not check_password_hash(user["password_hash"], password):
            flash(translate("invalid_login"), "error")
        elif not user["age_verified"]:
            age_check_required = True
            if request.form.get("age_confirmed") != "yes":
                flash(translate("age_verification_prompt"), "error")
            elif not is_at_least_18(request.form.get("birth_date")):
                flash(translate("age_restricted"), "error")
            else:
                get_db().execute(
                    "UPDATE users SET age_verified = 1 WHERE id = ?", (user["id"],)
                )
                get_db().commit()
                session.clear()
                session["user_id"] = user["id"]
                flash(translate("login_message"), "success")
                return redirect(url_for("games_page"))
        else:
            session.clear()
            session["user_id"] = user["id"]
            flash(translate("login_message"), "success")
            return redirect(url_for("games_page"))

    return render_template(
        "auth.html",
        mode="login",
        username=username,
        age_check_required=age_check_required,
    )


@app.post("/logout")
@login_required
def logout():
    language = session.get("language", "ru")
    session.clear()
    flash(translate("logout_message", language), "success")
    return redirect(url_for("index"))


@app.post("/language")
def change_language():
    language = request.form.get("language")
    if language not in TRANSLATIONS:
        abort(400)
    session["language"] = language

    next_page = request.form.get("next", "/")
    if not next_page.startswith("/") or next_page.startswith("//"):
        next_page = "/"
    return redirect(next_page)


@app.get("/games")
@login_required
def games_page():
    db = get_db()
    daily_streak, daily_reward_achieved = daily_activity_status(g.user["id"])
    daily_reward_claimed = db.execute(
        "SELECT 1 FROM daily_reward_claims WHERE user_id = ?", (g.user["id"],)
    ).fetchone() is not None
    return render_template(
        "games.html",
        daily_streak_message=translate("daily_reward_progress", days=daily_streak),
        daily_reward_achieved=daily_reward_achieved,
        daily_reward_claimed=daily_reward_claimed,
    )


@app.post("/daily-reward")
@login_required
def claim_daily_reward():
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    already_claimed = db.execute(
        "SELECT 1 FROM daily_reward_claims WHERE user_id = ?", (g.user["id"],)
    ).fetchone()
    if already_claimed:
        db.rollback()
        flash(translate("daily_reward_claimed_message"), "error")
        return redirect(url_for("games_page"))

    _, reward_achieved = daily_activity_status(g.user["id"])
    if not reward_achieved:
        db.rollback()
        flash(translate("daily_reward_not_ready"), "error")
        return redirect(url_for("games_page"))

    db.execute("UPDATE users SET balance = balance + 10000 WHERE id = ?", (g.user["id"],))
    balance = db.execute(
        "SELECT balance FROM users WHERE id = ?", (g.user["id"],)
    ).fetchone()["balance"]
    claimed_at = now()
    db.execute(
        "INSERT INTO daily_reward_claims (user_id, claimed_at) VALUES (?, ?)",
        (g.user["id"], claimed_at),
    )
    db.execute(
        """INSERT INTO transactions
           (user_id, kind, amount, balance_after, created_at)
           VALUES (?, 'daily_reward', 10000, ?, ?)""",
        (g.user["id"], balance, claimed_at),
    )
    db.commit()
    flash(translate("daily_reward_success"), "success")
    return redirect(url_for("games_page"))


@app.post("/game/<game_code>")
@login_required
def play_game(game_code):
    if game_code not in {"slots", "dice"}:
        abort(404)

    raw_stake = request.form.get("stake", "")
    if not raw_stake.isdecimal() or not 1 <= int(raw_stake) <= MAX_BET:
        flash(translate("wager_error", maximum=MAX_BET), "error")
        return redirect(url_for("games_page"))
    stake = int(raw_stake)

    try:
        if game_code == "slots":
            result = play_slots()
            detail = translate("slots_result", symbols=result["detail"])
        else:
            result = play_dice(request.form.get("choice", ""))
            detail = translate("dice_result", roll=result["detail"])
    except ValueError:
        flash(translate("choice_error"), "error")
        return redirect(url_for("games_page"))

    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    balance = db.execute(
        "SELECT balance FROM users WHERE id = ?", (g.user["id"],)
    ).fetchone()["balance"]
    if stake > balance:
        db.rollback()
        flash(translate("balance_error"), "error")
        return redirect(url_for("games_page"))

    db.execute(
        "INSERT OR IGNORE INTO daily_activity (user_id, activity_date) VALUES (?, ?)",
        (g.user["id"], current_date().isoformat()),
    )
    payout = stake * result["multiplier"]
    change = payout - stake
    balance += change
    db.execute("UPDATE users SET balance = ? WHERE id = ?", (balance, g.user["id"]))
    db.execute(
        """INSERT INTO transactions
           (user_id, kind, game_code, result_code, result_detail, stake,
            amount, balance_after, created_at)
           VALUES (?, 'game', ?, ?, ?, ?, ?, ?, ?)""",
        (
            g.user["id"], game_code, result["result_code"], result["detail"],
            stake, change, balance, now(),
        ),
    )
    db.commit()

    outcome = translate(result["result_code"])
    message = translate(
        "result_message",
        outcome=f"{detail} — {outcome}",
        payout=f"{payout:,}".replace(",", " "),
        net=f"{change:+,}".replace(",", " "),
    )
    flash(message, "success" if change >= 0 else "error")
    return redirect(url_for("games_page"))


@app.get("/history")
@login_required
def history():
    transactions = get_db().execute(
        "SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC LIMIT 100",
        (g.user["id"],),
    ).fetchall()
    return render_template("history.html", transactions=transactions)


@app.get("/profile")
@login_required
def profile():
    stats = get_db().execute(
        """SELECT COUNT(*) AS played,
                  COALESCE(SUM(amount > 0), 0) AS won,
                  COALESCE(SUM(amount), 0) AS net
           FROM transactions WHERE user_id = ? AND kind = 'game'""",
        (g.user["id"],),
    ).fetchone()
    return render_template("profile.html", stats=stats)


initialize_database()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
