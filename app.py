import json
import time
import requests
import pandas as pd
import streamlit as st
from datetime import datetime
from google import genai
from google.genai import types

# ตั้งค่าหน้าเว็บ
st.set_page_config(
    page_title="ตากผ้าตอนไหนดี 🌧️👕",
    page_icon="👕",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS พื้นหลังท้องฟ้าสีฟ้าสดใส + เมฆนุ่มๆ และตกแต่งกล่องข้อความให้อ่านง่าย
st.markdown("""
<style>
    [data-testid="stAppViewContainer"] {
        background:
            radial-gradient(circle at 18% 20%, rgba(255, 255, 255, 0.85) 0%, rgba(255, 255, 255, 0) 28%),
            radial-gradient(circle at 82% 15%, rgba(255, 255, 255, 0.8) 0%, rgba(255, 255, 255, 0) 32%),
            radial-gradient(circle at 55% 32%, rgba(255, 255, 255, 0.65) 0%, rgba(255, 255, 255, 0) 35%),
            linear-gradient(180deg, #56CCF2 0%, #89D4F5 45%, #D6F0FC 82%, #F4FAFF 100%);
        background-attachment: fixed;
    }

    [data-testid="stSidebar"] {
        background-color: rgba(255, 255, 255, 0.94) !important;
        border-right: 1px solid rgba(30, 58, 138, 0.1);
    }

    [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: rgba(255, 255, 255, 0.92);
        border-radius: 16px !important;
        border: 1px solid rgba(255, 255, 255, 0.8) !important;
        box-shadow: 0 8px 24px rgba(30, 58, 138, 0.08);
        padding: 12px;
    }

    .result-card {
        background: rgba(255, 255, 255, 0.95);
        border-radius: 16px;
        padding: 22px;
        border: 1px solid rgba(255, 255, 255, 0.8);
        box-shadow: 0 8px 24px rgba(30, 58, 138, 0.08);
        margin-bottom: 20px;
        color: #1e293b;
    }

    .rain-stat-box {
        display: flex;
        gap: 16px;
        flex-wrap: wrap;
        margin: 14px 0;
    }

    .rain-badge {
        flex: 1;
        min-width: 180px;
        padding: 14px 18px;
        border-radius: 12px;
        text-align: center;
    }

    .stButton > button {
        background: linear-gradient(135deg, #2563eb, #1d4ed8) !important;
        color: white !important;
        font-weight: bold !important;
        border-radius: 12px !important;
        box-shadow: 0 4px 12px rgba(37, 99, 235, 0.3) !important;
        border: none !important;
        padding: 12px 24px !important;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #1d4ed8, #1e40af) !important;
    }

    h1, h2, h3 {
        color: #1e3a8a !important;
    }
</style>
""", unsafe_allow_html=True)

# เชื่อมต่อ Gemini API ผ่าน Streamlit Secrets
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

# พจนานุกรมข้อความ 5 ภาษา (ไทย / อังกฤษ / จีน / ญี่ปุ่น / สเปน)
TEXTS = {
    "🇹🇭 ไทย": {
        "lang_name": "Thai (ภาษาไทย)",
        "title": "👕 ตากผ้าตอนไหนดี 🌧️",
        "subtitle": "**ผู้ช่วยพยากรณ์ฝนและวางแผนตากผ้าอัจฉริยะด้วย Gemini AI + ข้อมูลอากาศ Real-time**",
        "sidebar_header": "ข้อมูลผู้จัดทำ",
        "sidebar_name": "**ชื่อ-นามสกุล:** นาย PIYAKORN KOTCHASATIT",
        "sidebar_id": "**รหัสนิสิต:** 6841008022",
        "sidebar_course": "**รายวิชา:** Programming for NLP (PA 4)",
        "sidebar_info": "แอปนี้ใช้ Gemini API ในการแกะชื่อพื้นที่ และวิเคราะห์แผนการตากผ้าร่วมกับข้อมูลพยากรณ์อากาศจริง",
        "loc_label": "📍 พิมพ์ชื่อเขต ตำบล อำเภอ หรือหมู่บ้าน (สามารถพิมพ์ภาษาพูดได้ด้วยน้า)",
        "loc_placeholder": "เช่น แถวอนุสาวรีย์ชัยสมรภูมิ, แถวสามย่าน ปทุมวัน, ต.สุเทพ อ.เมือง เชียงใหม่",
        "date_label": "📅 เลือกวันที่ต้องการเช็ก",
        "date_options": [
            "วันนี้",
            "พรุ่งนี้",
            "ล่วงหน้า 2 วัน (มะรืนนี้แค่วันเดียว)",
            "วันนี้ - พรุ่งนี้",
            "พรุ่งนี้ - มะรืนนี้",
            "ล่วงหน้า 3 วัน (วันนี้ - มะรืนนี้)"
        ],
        "time_label": "⏰ ช่วงเวลาที่จะตากผ้า",
        "time_options": [
            "ตลอดทั้งวัน (06:00 - 24:00 น.)",
            "ช่วงกลางคืน (00:00 - 06:00 น.)",
            "ช่วงเช้า (06:00 - 12:00 น.)",
            "ช่วงสายถึงบ่าย (09:00 - 16:00 น.)",
            "ช่วงบ่ายถึงเย็น (12:00 - 18:00 น.)",
            "ช่วงเย็นถึงค่ำ (16:00 - 22:00 น.)",
            "ระบุเวลาเฉพาะเจาะจง..."
        ],
        "slider_label": "เลือกระหว่างชั่วโมง (น.):",
        "tone_label": "🗣️ เลือกสไตล์คนเตือน",
        "tone_options": [
            "เพื่อนสนิทสายเม้าท์ (เป็นกันเอง สนุกเฮฮา สุภาพ)",
            "คุณแม่สายเป็นห่วง (อบอุ่น คอยเตือนด้วยความรัก)",
            "นักพยากรณ์อากาศมืออาชีพ (สุภาพ ทางการ ชัดเจน)"
        ],
        "btn_check": "🔍 เช็กฝนและวางแผนตากผ้า!",
        "warn_no_loc": "กรุณาพิมพ์ชื่อพื้นที่ก่อนนะครับ",
        "spinner": "กำลังแกะชื่อพื้นที่และเช็กเรดาร์ฝนให้จ้า... (อาจใช้เวลาโหลดนานหากมีผู้ใช้โมเดลเยอะ)",
        "err_no_coord": "หาพิกัดพื้นที่นี้ไม่เจอครับ ลองพิมพ์ชื่อเมืองหรือจังหวัดเพิ่มดูนะ",
        "res_area": "พื้นที่",
        "res_date": "วันที่",
        "res_time": "ช่วงเวลา",
        "res_max_rain": "🌧️ โอกาสฝนตกสูงสุด",
        "res_avg_rain": "🌦️ โอกาสฝนตกเฉลี่ย",
        "res_summary": "สรุป",
        "res_best_time": "ช่วงเวลาทองในการตากผ้า",
        "table_title": "📊 ตารางพยากรณ์ฝนและแผนการตากผ้ารายช่วงเวลา",
        "btn_download": "📥 ดาวน์โหลดแผนการตากผ้า (CSV)",
        "err_prefix": "เกิดข้อผิดพลาด",
        "cols": ["ช่วงเวลา", "โอกาสฝนตก (%)", "ความชื้น (%)", "ระดับความเสี่ยง", "คำแนะนำการตากผ้า", "ข้อความเตือน"]
    },
    "🇬🇧 English": {
        "lang_name": "English",
        "title": "👕 When to Dry Clothes? 🌧️",
        "subtitle": "**Smart Rain Forecast & Laundry Planner powered by Gemini AI + Real-time Weather**",
        "sidebar_header": "Creator Info",
        "sidebar_name": "**Name:** Mr. PIYAKORN KOTCHASATIT",
        "sidebar_id": "**Student ID:** 6841008022",
        "sidebar_course": "**Course:** Programming for NLP (PA 4)",
        "sidebar_info": "This app uses Gemini API to understand natural location inputs and analyze real-time weather data for laundry planning.",
        "loc_label": "📍 Enter your neighborhood, district, or city (casual language works too!)",
        "loc_placeholder": "e.g., Brooklyn New York, Camden London, Bondi Sydney",
        "date_label": "📅 Select Date",
        "date_options": [
            "Today",
            "Tomorrow",
            "In 2 Days (Day after tomorrow only)",
            "Today & Tomorrow",
            "Tomorrow & Day after tomorrow",
            "Next 3 Days (Today - Day after tomorrow)"
        ],
        "time_label": "⏰ Drying Time Window",
        "time_options": [
            "All Day (06:00 - 24:00)",
            "Nighttime (00:00 - 06:00)",
            "Morning (06:00 - 12:00)",
            "Late Morning to Afternoon (09:00 - 16:00)",
            "Afternoon to Evening (12:00 - 18:00)",
            "Evening to Night (16:00 - 22:00)",
            "Custom time range..."
        ],
        "slider_label": "Select hour range:",
        "tone_label": "🗣️ Reminder Style",
        "tone_options": [
            "Chatty Best Friend (Friendly, fun, cheerful & polite)",
            "Caring Mom (Warm, gentle & protective)",
            "Professional Meteorologist (Polite, formal & clear)"
        ],
        "btn_check": "🔍 Check Rain & Plan Laundry!",
        "warn_no_loc": "Please enter a location first.",
        "spinner": "Analyzing your location and checking the rain radar... (May take longer if model demand is high)",
        "err_no_coord": "Location not found. Please try adding a city or country name.",
        "res_area": "Area",
        "res_date": "Date",
        "res_time": "Time",
        "res_max_rain": "🌧️ Peak Rain Chance",
        "res_avg_rain": "🌦️ Average Rain Chance",
        "res_summary": "Summary",
        "res_best_time": "Best Time to Dry Clothes",
        "table_title": "📊 Hourly Rain Forecast & Laundry Plan",
        "btn_download": "📥 Download Laundry Plan (CSV)",
        "err_prefix": "Error",
        "cols": ["Time", "Rain Prob (%)", "Humidity (%)", "Risk Level", "Laundry Advice", "Alert Message"]
    },
    "🇨🇳 中文": {
        "lang_name": "Simplified Chinese (简体中文)",
        "title": "👕 什么时候晒衣服好呢？ 🌧️",
        "subtitle": "**由 Gemini AI 与实时天气数据驱动的智能降雨预报与晾衣助手**",
        "sidebar_header": "制作人信息",
        "sidebar_name": "**姓名:** PIYAKORN KOTCHASATIT",
        "sidebar_id": "**学号:** 6841008022",
        "sidebar_course": "**课程:** Programming for NLP (PA 4)",
        "sidebar_info": "本应用使用 Gemini API 识别地点名称，并结合实时天气数据为您提供贴心的晾衣建议。",
        "loc_label": "📍 请输入您所在的城市、区或地名（也可以用口语输入哦）",
        "loc_placeholder": "例如：上海浦东、北京朝阳区、广州天河、成都春熙路",
        "date_label": "📅 选择日期",
        "date_options": [
            "今天",
            "明天",
            "后天（仅后天一天）",
            "今天和明天",
            "明天和后天",
            "未来3天（今天至后天）"
        ],
        "time_label": "⏰ 晾衣时间段",
        "time_options": [
            "全天 (06:00 - 24:00)",
            "夜间 (00:00 - 06:00)",
            "上午 (06:00 - 12:00)",
            "上午至下午 (09:00 - 16:00)",
            "下午至傍晚 (12:00 - 18:00)",
            "傍晚至夜间 (16:00 - 22:00)",
            "自定义时间段..."
        ],
        "slider_label": "选择小时范围:",
        "tone_label": "🗣️ 选择提醒风格",
        "tone_options": [
            "健谈好朋友（亲切、风趣、礼貌）",
            "贴心妈妈（温暖、温柔关怀）",
            "专业气象预报员（礼貌、正式、清晰）"
        ],
        "btn_check": "🔍 查询降雨并规划晾衣！",
        "warn_no_loc": "请先输入地点名称。",
        "spinner": "正在解析地点并查询降雨雷达...（如果当前使用人数较多，加载时间可能会稍长）",
        "err_no_coord": "找不到该地点坐标，请尝试加上城市名称。",
        "res_area": "地点",
        "res_date": "日期",
        "res_time": "时间段",
        "res_max_rain": "🌧️ 最高降雨概率",
        "res_avg_rain": "🌦️ 平均降雨概率",
        "res_summary": "总结",
        "res_best_time": "最佳晾衣时间",
        "table_title": "📊 分时段降雨预报与晾衣计划表",
        "btn_download": "📥 下载晾衣计划表 (CSV)",
        "err_prefix": "发生错误",
        "cols": ["时间", "降雨概率 (%)", "湿度 (%)", "风险等级", "晾衣建议", "提醒消息"]
    },
    "🇯🇵 日本語": {
        "lang_name": "Japanese (日本語)",
        "title": "👕 洗濯物、いつ干す？ 🌧️",
        "subtitle": "**Gemini AI × リアルタイム天気予報で最適な洗濯タイミングを提案**",
        "sidebar_header": "作成者情報",
        "sidebar_name": "**氏名:** PIYAKORN KOTCHASATIT",
        "sidebar_id": "**学籍番号:** 6841008022",
        "sidebar_course": "**科目:** Programming for NLP (PA 4)",
        "sidebar_info": "このアプリは Gemini API を使用して地名を読み取り、リアルタイムの天気データから洗濯プランを分析します。",
        "loc_label": "📍 エリア名・駅名・地名を入力してください（話し言葉でもOKです！）",
        "loc_placeholder": "例：東京 秋葉原、渋谷、大阪 難波、京都 祇園",
        "date_label": "📅 日付を選択",
        "date_options": [
            "今日",
            "明日",
            "明後日（2日後のみ）",
            "今日と明日",
            "明日と明後日",
            "3日間（今日〜明後日）"
        ],
        "time_label": "⏰ 洗濯物を干す時間帯",
        "time_options": [
            "終日 (06:00 - 24:00)",
            "夜間 (00:00 - 06:00)",
            "午前 (06:00 - 12:00)",
            "昼前後 (09:00 - 16:00)",
            "午後 (12:00 - 18:00)",
            "夕方〜夜 (16:00 - 22:00)",
            "時間帯を指定する..."
        ],
        "slider_label": "時間帯を選択:",
        "tone_label": "🗣️ アドバイスの口調",
        "tone_options": [
            "おしゃべりな親友（親しみやすく楽しく丁寧）",
            "優しいお母さん（温かく思いやりのある口調）",
            "プロの気象予報士（丁寧・フォーマル・明快）"
        ],
        "btn_check": "🔍 雨雲チェック＆洗濯プランを作成！",
        "warn_no_loc": "先にエリア名を入力してください。",
        "spinner": "エリアを解析して雨雲レーダーを確認中です...（アクセス集中時は少しお時間がかかる場合があります）",
        "err_no_coord": "場所が見つかりませんでした。都道府県名や都市名を追加してもう一度お試しください。",
        "res_area": "エリア",
        "res_date": "日付",
        "res_time": "時間帯",
        "res_max_rain": "🌧️ 最大降水確率",
        "res_avg_rain": "🌦️ 平均降水確率",
        "res_summary": "まとめ",
        "res_best_time": "おすすめの洗濯時間帯",
        "table_title": "📊 時間帯別の降水確率と洗濯プラン",
        "btn_download": "📥 洗濯プランをダウンロード (CSV)",
        "err_prefix": "エラーが発生しました",
        "cols": ["時間", "降水確率 (%)", "湿度 (%)", "リスクレベル", "洗濯アドバイス", "お知らせメッセージ"]
    },
    "🇪🇸 Español": {
        "lang_name": "Spanish (Español)",
        "title": "👕 ¿Cuándo tender la ropa? 🌧️",
        "subtitle": "**Pronóstico de lluvia inteligente y planificador de lavado con Gemini AI + Clima en tiempo real**",
        "sidebar_header": "Información del Creador",
        "sidebar_name": "**Nombre:** PIYAKORN KOTCHASATIT",
        "sidebar_id": "**ID de Estudiante:** 6841008022",
        "sidebar_course": "**Curso:** Programming for NLP (PA 4)",
        "sidebar_info": "Esta aplicación utiliza Gemini API para interpretar ubicaciones y analizar el clima real para ayudarte a tender la ropa.",
        "loc_label": "📍 Escribe tu barrio, distrito o ciudad (¡también puedes escribir de forma coloquial!)",
        "loc_placeholder": "ej., Salamanca Madrid, Eixample Barcelona, Roma Norte Ciudad de México",
        "date_label": "📅 Selecciona la fecha",
        "date_options": [
            "Hoy",
            "Mañana",
            "Pasado mañana (solo ese día)",
            "Hoy y mañana",
            "Mañana y pasado mañana",
            "Próximos 3 días (Hoy - Pasado mañana)"
        ],
        "time_label": "⏰ Horario para tender la ropa",
        "time_options": [
            "Todo el día (06:00 - 24:00)",
            "Madrugada (00:00 - 06:00)",
            "Mañana (06:00 - 12:00)",
            "Media mañana a tarde (09:00 - 16:00)",
            "Tarde (12:00 - 18:00)",
            "Tarde a noche (16:00 - 22:00)",
            "Horario personalizado..."
        ],
        "slider_label": "Selecciona el rango de horas:",
        "tone_label": "🗣️ Estilo de aviso",
        "tone_options": [
            "Mejor amigo alegre (Amigable, divertido y educado)",
            "Mamá cariñosa (Cálida, atenta y protectora)",
            "Meteorólogo profesional (Educado, formal y claro)"
        ],
        "btn_check": "🔍 ¡Revisar lluvia y planificar!",
        "warn_no_loc": "Por favor, escribe primero una ubicación.",
        "spinner": "Analizando tu ubicación y revisando el radar de lluvia... (Puede tardar un poco más si hay mucha demanda)",
        "err_no_coord": "No encontramos esa ubicación. Intenta agregar la ciudad o el país.",
        "res_area": "Zona",
        "res_date": "Fecha",
        "res_time": "Horario",
        "res_max_rain": "🌧️ Prob. máxima de lluvia",
        "res_avg_rain": "🌦️ Prob. promedio de lluvia",
        "res_summary": "Resumen",
        "res_best_time": "Mejor horario para tender",
        "table_title": "📊 Pronóstico de lluvia y plan por horario",
        "btn_download": "📥 Descargar plan de lavado (CSV)",
        "err_prefix": "Error",
        "cols": ["Hora", "Prob. lluvia (%)", "Humedad (%)", "Nivel de riesgo", "Consejo de lavado", "Mensaje de aviso"]
    }
}


def call_gemini_json(prompt: str, retries: int = 4) -> dict:
    """เรียก Gemini API พร้อมระบบลองซ้ำอัตโนมัติหากเซิร์ฟเวอร์แน่น (Error 503)"""
    for i in range(retries):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            return json.loads(response.text)
        except Exception as e:
            if ("503" in str(e) or "UNAVAILABLE" in str(e)) and i < retries - 1:
                time.sleep(2.5)
            else:
                raise e


def extract_location_with_gemini(user_location_text: str, lang_name: str) -> dict:
    """NLP ขั้นที่ 1: แกะชื่อพื้นที่ทั่วโลกเป็นชื่อภาษาอังกฤษมาตรฐานสำหรับค้นหาพิกัด"""
    prompt = f"""
    The user entered a location anywhere in the world: "{user_location_text}"
    Extract the neighborhood/district/city and the broader city/province/country, and convert them into standard English names for geocoding.
    Also provide a friendly display name in {lang_name}.
    Respond strictly in JSON format:
    {{
        "search_query": "Specific district or city in English, e.g. Akihabara, Brooklyn, Ratchathewi, Pudong",
        "fallback_city": "Broader city or province in English, e.g. Tokyo, New York, Bangkok, Shanghai",
        "display_name": "Friendly location name in {lang_name}"
    }}
    """
    return call_gemini_json(prompt)


def get_coordinates(search_query: str, fallback_city: str):
    """ค้นหาพิกัดละติจูด/ลองจิจูด จาก Open-Meteo Geocoding API (ฟรี)"""
    for query in [search_query, fallback_city]:
        url = "https://geocoding-api.open-meteo.com/v1/search"
        params = {"name": query, "count": 1, "language": "en", "format": "json"}
        res = requests.get(url, params=params, timeout=10).json()
        if "results" in res and len(res["results"]) > 0:
            loc = res["results"][0]
            return loc["latitude"], loc["longitude"], loc.get("name", query)
    return None, None, None


def get_weather_forecast(lat: float, lon: float, days: int = 3) -> list:
    """ดึงข้อมูลพยากรณ์อากาศรายชั่วโมงจริงจาก Open-Meteo ตามเวลาท้องถิ่นของเมืองนั้นๆ (ฟรี)"""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,relative_humidity_2m,precipitation_probability,precipitation",
        "timezone": "auto",
        "forecast_days": days,
    }
    res = requests.get(url, params=params, timeout=10).json()
    hourly = res["hourly"]

    summary = []
    for i in range(0, len(hourly["time"]), 3):
        summary.append({
            "time": hourly["time"][i].replace("T", " "),
            "temp_c": hourly["temperature_2m"][i],
            "humidity_pct": hourly["relative_humidity_2m"][i],
            "rain_prob_pct": hourly["precipitation_probability"][i],
            "rain_mm": hourly["precipitation"][i],
        })
    return summary


def analyze_laundry_plan(location_name: str, weather_data: list, target_date_desc: str, target_time_desc: str, tone: str, lang_name: str, cols: list) -> dict:
    """NLP ขั้นที่ 2: ให้ Gemini วิเคราะห์ข้อมูลอากาศ + วันเวลา + โทนการเตือน ในภาษาที่เลือก"""
    prompt = f"""
    You are a helpful AI assistant from the app "ตากผ้าตอนไหนดี" (When to Dry Clothes?).
    Output Language: {lang_name} (Write ALL text values strictly in {lang_name}).
    Location: {location_name}
    Target Date: {target_date_desc}
    Target Time Window: {target_time_desc}
    Tone/Persona: {tone}

    STRICT SAFETY & POLITENESS RULE (VERY IMPORTANT):
    - In EVERY language (Thai, English, Chinese, Japanese, Spanish), you MUST ALWAYS use 100% polite, respectful, warm, and positive words.
    - NEVER use profanity, swear words, slang insults, derogatory terms, mocking, or harsh/negative language.
    - You can be fun, cheerful, witty, and lively, while remaining completely polite and kind at all times.

    Real weather forecast data (every 3 hours, local time):
    {json.dumps(weather_data, ensure_ascii=False)}

    Your tasks:
    1. Write a short, engaging summary telling the user whether they should dry clothes on "{target_date_desc}" during "{target_time_desc}", when rain might fall, and when to bring clothes in (matching the tone "{tone}").
    2. Analyze each time slot from the data above and create a schedule list using these EXACT JSON keys:
       - "{cols[0]}" (YYYY-MM-DD HH:MM)
       - "{cols[1]}" (integer)
       - "{cols[2]}" (integer)
       - "{cols[3]}" (e.g. Safe ☀️ / Watch out ⛅ / Bring in now! ⛈️ translated to {lang_name})
       - "{cols[4]}" (laundry advice based on rain prob, humidity, temp)
       - "{cols[5]}" (polite & fun alert message in the selected tone)

    Respond strictly in JSON format:
    {{
        "headline": "Short catchy headline in {lang_name}",
        "overall_summary": "2-3 sentences overview in {lang_name}",
        "best_time_to_dry": "Best drying window in {lang_name}",
        "schedule": [
            {{
                "{cols[0]}": "YYYY-MM-DD HH:MM",
                "{cols[1]}": 0,
                "{cols[2]}": 60,
                "{cols[3]}": "...",
                "{cols[4]}": "...",
                "{cols[5]}": "..."
            }}
        ]
    }}
    """
    return call_gemini_json(prompt)


# ---------------- ส่วนหน้าตาเว็บ (UI) ----------------
# แถวบนสุด: ชื่อเว็บด้านซ้าย + ตัวเลือก 5 ภาษาด้านขวาบน
top_left, top_right = st.columns([4, 1.2])
with top_right:
    selected_lang = st.selectbox(
        "🌐 Language",
        options=["🇹🇭 ไทย", "🇬🇧 English", "🇨🇳 中文", "🇯🇵 日本語", "🇪🇸 Español"],
        index=0,
        label_visibility="collapsed"
    )

T = TEXTS[selected_lang]

with top_left:
    st.title(T["title"])
    st.markdown(T["subtitle"])

# แถบด้านข้าง (Sidebar)
with st.sidebar:
    st.header(T["sidebar_header"])
    st.markdown(T["sidebar_name"])
    st.markdown(T["sidebar_id"])
    st.markdown(T["sidebar_course"])
    st.divider()
    st.info(T["sidebar_info"])

# กล่องฟอร์มกรอกข้อมูล
with st.container(border=True):
    user_location = st.text_input(
        T["loc_label"],
        placeholder=T["loc_placeholder"],
    )

    col1, col2, col3 = st.columns([1.1, 1.2, 1.1])
    with col1:
        date_idx = st.selectbox(
            T["date_label"],
            options=range(len(T["date_options"])),
            format_func=lambda i: T["date_options"][i],
            index=0
        )
        date_option_text = T["date_options"][date_idx]

    with col2:
        time_idx = st.selectbox(
            T["time_label"],
            options=range(len(T["time_options"])),
            format_func=lambda i: T["time_options"][i],
            index=0
        )
        time_option_text = T["time_options"][time_idx]

        start_hour, end_hour = 6, 24
        if time_idx == 6:  # ระบุเวลาเฉพาะเจาะจง
            time_range = st.slider(
                T["slider_label"],
                min_value=0, max_value=24, value=(8, 17), step=1,
                format="%02d:00"
            )
            start_hour, end_hour = time_range

    with col3:
        # index=0 คือ "เพื่อนสนิทสายเม้าท์" เป็นค่าเริ่มต้น
        tone = st.selectbox(
            T["tone_label"],
            options=T["tone_options"],
            index=0
        )

if st.button(T["btn_check"], type="primary", use_container_width=True):
    if not user_location.strip():
        st.warning(T["warn_no_loc"])
    else:
        with st.spinner(T["spinner"]):
            try:
                # 1. แกะชื่อพื้นที่
                loc_info = extract_location_with_gemini(user_location, T["lang_name"])
                lat, lon, matched_name = get_coordinates(
                    loc_info["search_query"], loc_info["fallback_city"]
                )

                if lat is None:
                    st.error(T["err_no_coord"])
                else:
                    # 2. ดึงพยากรณ์อากาศ 3 วันตามเวลาท้องถิ่นของเมืองนั้นๆ
                    weather_data = get_weather_forecast(lat, lon, days=3)

                    # ดึงวันที่ที่มีจริงจากข้อมูลพยากรณ์ (รองรับทุก Timezone ทั่วโลก)
                    unique_dates = sorted(list({e["time"].split(" ")[0] for e in weather_data}))
                    today_str = unique_dates[0] if len(unique_dates) > 0 else ""
                    tomorrow_str = unique_dates[1] if len(unique_dates) > 1 else today_str
                    day2_str = unique_dates[2] if len(unique_dates) > 2 else tomorrow_str

                    # กรองตามวัน
                    if date_idx == 0:        # วันนี้
                        target_dates = [today_str]
                    elif date_idx == 1:      # พรุ่งนี้
                        target_dates = [tomorrow_str]
                    elif date_idx == 2:      # ล่วงหน้า 2 วัน (มะรืนนี้แค่วันเดียว)
                        target_dates = [day2_str]
                    elif date_idx == 3:      # วันนี้ - พรุ่งนี้
                        target_dates = [today_str, tomorrow_str]
                    elif date_idx == 4:      # พรุ่งนี้ - มะรืนนี้
                        target_dates = [tomorrow_str, day2_str]
                    else:                    # ล่วงหน้า 3 วัน
                        target_dates = [today_str, tomorrow_str, day2_str]

                    # กรองตามช่วงเวลา
                    if time_idx == 0:        # ตลอดทั้งวัน (06:00 - 24:00)
                        start_h, end_h = 6, 24
                    elif time_idx == 1:      # ช่วงกลางคืน (00:00 - 06:00)
                        start_h, end_h = 0, 6
                    elif time_idx == 2:      # ช่วงเช้า (06:00 - 12:00)
                        start_h, end_h = 6, 12
                    elif time_idx == 3:      # ช่วงสายถึงบ่าย (09:00 - 16:00)
                        start_h, end_h = 9, 16
                    elif time_idx == 4:      # ช่วงบ่ายถึงเย็น (12:00 - 18:00)
                        start_h, end_h = 12, 18
                    elif time_idx == 5:      # ช่วงเย็นถึงค่ำ (16:00 - 22:00)
                        start_h, end_h = 16, 22
                    else:                    # ระบุเวลาเฉพาะเจาะจง
                        start_h, end_h = start_hour, end_hour

                    filtered_weather = []
                    for entry in weather_data:
                        entry_dt = datetime.strptime(entry["time"], "%Y-%m-%d %H:%M")
                        entry_date = entry_dt.strftime("%Y-%m-%d")
                        entry_hour = entry_dt.hour
                        if entry_date in target_dates and (start_h <= entry_hour <= end_h):
                            filtered_weather.append(entry)

                    if not filtered_weather:
                        filtered_weather = weather_data[:8]

                    # คำนวณ % ฝนตกสูงสุด และ ค่าเฉลี่ย จากข้อมูลจริง
                    rain_probs = [e["rain_prob_pct"] for e in filtered_weather if e["rain_prob_pct"] is not None]
                    max_rain = max(rain_probs) if rain_probs else 0
                    avg_rain = round(sum(rain_probs) / len(rain_probs)) if rain_probs else 0

                    # เลือกสีกล่องตามความเสี่ยงฝนตก
                    if max_rain >= 60:
                        max_bg, max_border, max_color = "#fef2f2", "#ef4444", "#b91c1c"
                    elif max_rain >= 30:
                        max_bg, max_border, max_color = "#fffbeb", "#f59e0b", "#b45309"
                    else:
                        max_bg, max_border, max_color = "#ecfdf5", "#10b981", "#047857"

                    time_desc = f"{start_h:02d}:00 - {end_h:02d}:00" if time_idx == 6 else time_option_text

                    # 3. ให้ Gemini วิเคราะห์แผนตากผ้า
                    result = analyze_laundry_plan(
                        loc_info["display_name"],
                        filtered_weather,
                        date_option_text,
                        time_desc,
                        tone,
                        T["lang_name"],
                        T["cols"]
                    )

                    # แสดงผลสรุปในการ์ดสีขาว + ตัวเลข % ฝนตกตัวใหญ่ๆ อ่านง่าย
                    st.markdown(f"""
                    <div class="result-card">
                        <h2 style="color: #1e3a8a; margin-top: 0;">📢 {result['headline']}</h2>
                        <p style="font-size: 1.05rem; color: #334155;">
                            📍 <strong>{T['res_area']}:</strong> {loc_info['display_name']} &nbsp;|&nbsp;
                            📅 <strong>{T['res_date']}:</strong> {date_option_text} &nbsp;|&nbsp;
                            ⏰ <strong>{T['res_time']}:</strong> {time_desc}
                        </p>
                        <div class="rain-stat-box">
                            <div class="rain-badge" style="background: {max_bg}; border: 2px solid {max_border};">
                                <div style="font-size: 0.95rem; font-weight: 600; color: {max_color};">{T['res_max_rain']}</div>
                                <div style="font-size: 2.2rem; font-weight: 800; color: {max_color}; line-height: 1.2;">{max_rain}%</div>
                            </div>
                            <div class="rain-badge" style="background: #f0f9ff; border: 2px solid #38bdf8;">
                                <div style="font-size: 0.95rem; font-weight: 600; color: #0369a1;">{T['res_avg_rain']}</div>
                                <div style="font-size: 2.2rem; font-weight: 800; color: #0369a1; line-height: 1.2;">{avg_rain}%</div>
                            </div>
                        </div>
                        <hr style="border: 0; border-top: 1px solid #e2e8f0; margin: 14px 0;">
                        <p style="font-size: 1.1rem; color: #0f172a; background: #ecfdf5; padding: 14px; border-radius: 10px; border-left: 5px solid #10b981;">
                            ✅ <strong>{T['res_summary']}:</strong> {result['overall_summary']}
                        </p>
                        <p style="font-size: 1.1rem; color: #1e3a8a; background: #eff6ff; padding: 14px; border-radius: 10px; border-left: 5px solid #3b82f6; margin-top: 10px; margin-bottom: 0;">
                            ✨ <strong>{T['res_best_time']}:</strong> {result['best_time_to_dry']}
                        </p>
                    </div>
                    """, unsafe_allow_html=True)

                    # แสดงผลตารางและปุ่มดาวน์โหลด
                    with st.container(border=True):
                        df = pd.DataFrame(result["schedule"])
                        st.subheader(T["table_title"])
                        st.dataframe(df, use_container_width=True, hide_index=True)

                        csv_data = df.to_csv(index=False).encode("utf-8-sig")
                        st.download_button(
                            label=T["btn_download"],
                            data=csv_data,
                            file_name=f"laundry_plan_{matched_name}.csv",
                            mime="text/csv",
                        )

            except Exception as e:
                st.error(f"{T['err_prefix']}: {e}")