import json
import re
import time
import requests
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import folium
from streamlit_folium import st_folium
from streamlit_geolocation import streamlit_geolocation
from datetime import datetime, date, timedelta
from google import genai
from google.genai import types

# ตั้งค่าหน้าเว็บ
st.set_page_config(
    page_title="ซักผ้าตอนไหนดี 🌧️👕",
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

    .raining-now-alert {
        background: linear-gradient(135deg, #fee2e2, #fecaca);
        border: 2px solid #ef4444;
        border-radius: 14px;
        padding: 16px 20px;
        margin-bottom: 18px;
        color: #991b1b;
        font-size: 1.15rem;
        font-weight: 700;
        box-shadow: 0 4px 14px rgba(239, 68, 68, 0.2);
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
        "lang_code": "th",
        "title": "👕 ซักผ้าตอนไหนดี 🌧️",
        "subtitle": "**ผู้ช่วยพยากรณ์ฝนและวางแผนซักผ้าอัจฉริยะด้วย Gemini AI + ข้อมูลอากาศ Real-time**",
        "lang_label": "🌐 เลือกภาษา",
        "disclaimer": "⚠️ หมายเหตุ: ข้อมูลบนเว็บไซต์นี้เป็นการพยากรณ์อากาศล่วงหน้า อาจมีความคลาดเคลื่อนจากสภาพอากาศจริงได้",
        "sidebar_header": "ข้อมูลผู้จัดทำ",
        "sidebar_name": "**ชื่อ-นามสกุล:** นาย PIYAKORN KOTCHASATIT",
        "sidebar_id": "**รหัสนิสิต:** 6841008022",
        "sidebar_course": "**รายวิชา:** Programming for NLP (PA 4)",
        "sidebar_info": "แอปนี้ใช้ Gemini API ร่วมกับแผนที่และข้อมูลพยากรณ์อากาศจริง เพื่อช่วยวางแผนซักผ้าอย่างแม่นยำ",
        "mode_label": "🧭 เลือกวิธีระบุสถานที่",
        "mode_options": [
            "🔍 พิมพ์ค้นหาสถานที่ (เขต/อำเภอ/ม./ห้าง)",
            "🗺️ เลือกจากแผนที่ Google Maps / GPS ปัจจุบัน"
        ],
        "loc_label": "📍 พิมพ์ชื่อสถานที่ เขต ตำบล อำเภอ หรือแลนด์มาร์ก (กด Enter เพื่อเลือก)",
        "loc_placeholder": "เช่น สัตหีบ, จุฬาฯ, จุฬาลงกรณ์มหาวิทยาลัย, อนุสาวรีย์ชัยสมรภูมิ, ต.สุเทพ เชียงใหม่",
        "loc_searching": "กำลังค้นหาและตรวจสอบพิกัดสถานที่จริง...",
        "err_typo_loc": "ดูเหมือนคุณจะเขียนชื่อสถานที่ผิดนะ หรือไม่มีสถานที่นี้อยู่จริง ลองพิมพ์ใหม่อีกครั้งนะครับ",
        "gps_title": "📍 กดปุ่มไอคอนด้านล่างเพื่อดึงตำแหน่ง GPS ปัจจุบันของคุณ (อย่าลืมกด Allow/อนุญาต ในเบราว์เซอร์):",
        "map_hint": "👆 หรือคลิกปักหมุดตรงไหนก็ได้บนแผนที่ Google Maps ด้านล่างนี้เพื่อเลือกพื้นที่:",
        "picked_loc_label": "📌 พื้นที่ที่เลือกตอนนี้:",
        "open_gmaps": "🔗 เปิดเช็กตำแหน่งนี้ใน Google Maps",
        "date_label": "📅 เลือกวันที่จากปฏิทิน (คลิก 1 วัน หรือคลิกช่วง 2-7 วันได้)",
        "time_label": "⏰ ช่วงเวลาที่จะซักผ้า",
        "time_options": [
            "⚡ ตอนนี้ (เริ่มจากชั่วโมงปัจจุบันเป็นต้นไป)",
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
        "btn_check": "🔍 เช็กฝนและวางแผนซักผ้า!",
        "warn_no_loc": "กรุณาพิมพ์เลือกสถานที่ หรือปักหมุดบนแผนที่ก่อนนะครับ",
        "spinner": "กำลังเช็กเรดาร์ฝนและวางแผนซักผ้าให้จ้า... (อาจใช้เวลาโหลดนานหากมีผู้ใช้โมเดลเยอะ)",
        "raining_now_msg": "☔ แจ้งเตือนด่วน! ตอนนี้พื้นที่นี้กำลังมีฝนตกอยู่ (ปริมาณฝน {rain_mm} มม.) อย่าเพิ่งซักผ้าเลยนะ รอให้ฝนซาก่อนครับ!",
        "res_area": "พื้นที่",
        "res_date": "วันที่",
        "res_time": "ช่วงเวลา",
        "res_max_rain": "🌧️ โอกาสฝนตกสูงสุด",
        "res_avg_rain": "🌦️ โอกาสฝนตกเฉลี่ย",
        "res_summary": "สรุป",
        "res_best_time": "ช่วงเวลาทองในการซักผ้า",
        "table_title": "📊 ตารางพยากรณ์ฝนและแผนการซักผ้ารายช่วงเวลา",
        "btn_download": "📥 ดาวน์โหลดแผนการซักผ้า (CSV)",
        "err_prefix": "เกิดข้อผิดพลาด",
        "radar_toggle": "🛰️ เปิดดูเรดาร์ฝนเรียลไทม์ (Windy Live Radar)",
        "chart_expander": "📈 กดเพื่อเปิด/ปิด กราฟโอกาสฝนตก (%)",
        "features_title": "✨ ฟีเจอร์เด่นของแอป (กดดู)",
        "features_body": """
        - **NLP แกะสถานที่อัจฉริยะ:** พิมพ์คำผิด ภาษาพูด หรือคำย่อได้ (เช่น จุฬาฯ, กรุงเทน) พร้อมคัดกรองสถานที่ปลอม
        - **แผนที่ Google Maps + GPS:** เลือกปักหมุดเองหรือดึงพิกัดปัจจุบันได้ (แผนที่เปลี่ยนภาษาตามอัตโนมัติ)
        - **ปฏิทินเลือกวันอิสระ & เช็กฝนตอนนี้:** เลือกวันเดียวหรือช่วงหลายวันได้ พร้อมเตือนทันทีหากตอนนี้ฝนกำลังตก
        - **เรดาร์ฝนเรียลไทม์ Windy:** กดเปิดดูเมฆฝนแบบเรียลไทม์ (เปลี่ยนภาษาอัตโนมัติ)
        - **รองรับ 5 ภาษา:** ไทย, อังกฤษ, จีน, ญี่ปุ่น, สเปน (เปลี่ยนภาษาได้ทันทีโดยไม่ต้องพิมพ์สถานที่ใหม่)
        - **ตาราง & ดาวน์โหลด:** วิเคราะห์แผนซักผ้าเป็นตาราง Pandas พร้อมกราฟและปุ่มโหลด CSV
        """,
        "cols": ["ช่วงเวลา", "โอกาสฝนตก (%)", "ความชื้น (%)", "ระดับความเสี่ยง", "คำแนะนำการซักผ้า", "ข้อความเตือน"]
    },
    "🇬🇧 English": {
        "lang_name": "English",
        "lang_code": "en",
        "title": "👕 When to Do Laundry? 🌧️",
        "subtitle": "**Smart Rain Forecast & Laundry Planner powered by Gemini AI + Real-time Weather**",
        "lang_label": "🌐 Select Language",
        "disclaimer": "⚠️ Disclaimer: This website provides weather forecasts, which may differ from actual weather conditions.",
        "sidebar_header": "Creator Info",
        "sidebar_name": "**Name:** Mr. PIYAKORN KOTCHASATIT",
        "sidebar_id": "**Student ID:** 6841008022",
        "sidebar_course": "**Course:** Programming for NLP (PA 4)",
        "sidebar_info": "This app combines Gemini AI, interactive maps, and real-time weather data for smart laundry planning.",
        "mode_label": "🧭 How would you like to pick a location?",
        "mode_options": [
            "🔍 Search Place (City / District / Landmark)",
            "🗺️ Pick on Google Maps / Current GPS"
        ],
        "loc_label": "📍 Enter a place, university, landmark, or city (press Enter to select)",
        "loc_placeholder": "e.g., Central Park New York, Oxford University, Big Ben London, Sydney",
        "loc_searching": "Searching and verifying real-world location...",
        "err_typo_loc": "It looks like there's a typo in the location name, or this place doesn't exist. Please try again.",
        "gps_title": "📍 Click the GPS icon below to detect your current location (allow browser location access):",
        "map_hint": "👆 Or click anywhere on the Google Map below to drop a pin:",
        "picked_loc_label": "📌 Currently selected area:",
        "open_gmaps": "🔗 Open this pin in Google Maps",
        "date_label": "📅 Select Date(s) from Calendar (1 day or multi-day range)",
        "time_label": "⏰ Laundry Time Window",
        "time_options": [
            "⚡ Right Now (From current hour onward)",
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
        "warn_no_loc": "Please search and select a location, or pick a pin on the map first.",
        "spinner": "Checking the rain radar and planning your laundry... (May take longer if model demand is high)",
        "raining_now_msg": "☔ Live Rain Alert! It is currently raining in this area ({rain_mm} mm). Better hold off on doing laundry for now!",
        "res_area": "Area",
        "res_date": "Date",
        "res_time": "Time",
        "res_max_rain": "🌧️ Peak Rain Chance",
        "res_avg_rain": "🌦️ Average Rain Chance",
        "res_summary": "Summary",
        "res_best_time": "Best Time to Do Laundry",
        "table_title": "📊 Hourly Rain Forecast & Laundry Plan",
        "btn_download": "📥 Download Laundry Plan (CSV)",
        "err_prefix": "Error",
        "radar_toggle": "🛰️ Show Real-time Rain Radar (Windy)",
        "chart_expander": "📈 Click to Show/Hide Rain Probability Chart (%)",
        "features_title": "✨ Key Features (Click to expand)",
        "features_body": """
        - **Smart NLP Location Parser:** Handles typos, casual speech & abbreviations while filtering out fake places.
        - **Google Maps + GPS:** Drop a pin anywhere or detect your current GPS location (auto-localized map).
        - **Flexible Calendar & Live Rain Alert:** Pick a single day or multi-day range, plus instant alerts if it's raining right now.
        - **Real-time Rain Radar:** Toggle real-time rain cloud radar powered by Windy (auto-localized).
        - **5 Languages Supported:** Thai, English, Chinese, Japanese, and Spanish (switch languages seamlessly without re-typing).
        - **Table & Export:** Pandas schedule table with interactive rain chart and CSV download.
        """,
        "cols": ["Time", "Rain Prob (%)", "Humidity (%)", "Risk Level", "Laundry Advice", "Alert Message"]
    },
    "🇨🇳 中文": {
        "lang_name": "Simplified Chinese (简体中文)",
        "lang_code": "zh",
        "title": "👕 什么时候洗衣服好呢？ 🌧️",
        "subtitle": "**由 Gemini AI 与实时天气数据驱动的智能降雨预报与洗衣助手**",
        "lang_label": "🌐 选择语言",
        "disclaimer": "⚠️ 提示：本网站提供天气预报信息，结果可能与实际天气存在误差。",
        "sidebar_header": "制作人信息",
        "sidebar_name": "**姓名:** PIYAKORN KOTCHASATIT",
        "sidebar_id": "**学号:** 6841008022",
        "sidebar_course": "**课程:** Programming for NLP (PA 4)",
        "sidebar_info": "本应用结合 Gemini AI、地图定位与实时天气数据，为您提供贴心的洗衣建议。",
        "mode_label": "🧭 选择定位方式",
        "mode_options": [
            "🔍 输入搜索地点（城市/大学/地标）",
            "🗺️ 在 Google 地图选点 / 获取当前 GPS"
        ],
        "loc_label": "📍 请输入地点、大学、地标或城市名称（按回车键选择）",
        "loc_placeholder": "例如：上海浦东、北京大学、故宫、广州天河",
        "loc_searching": "正在搜索并核实真实地点坐标...",
        "err_typo_loc": "您输入的地点名称似乎有误，或找不到该地点，请重新输入。",
        "gps_title": "📍 点击下方图标获取您当前的 GPS 位置（请在浏览器中点击允许）：",
        "map_hint": "👆 或者直接点击下方 Google 地图的任意位置来选点：",
        "picked_loc_label": "📌 当前已选地点：",
        "open_gmaps": "🔗 在 Google 地图中查看此位置",
        "date_label": "📅 从日历选择日期（可单选一天或多选连续日期）",
        "time_label": "⏰ 洗衣时间段",
        "time_options": [
            "⚡ 现在（从当前小时开始）",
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
        "btn_check": "🔍 查询降雨并规划洗衣！",
        "warn_no_loc": "请先输入并选择有效地点，或在地图上选点。",
        "spinner": "正在查询降雨雷达并为您规划洗衣...（如果当前使用人数较多，加载时间可能会稍长）",
        "raining_now_msg": "☔ 实时降雨提醒！该地区目前正在下雨（降水量 {rain_mm} 毫米），建议先不要洗衣服哦，等雨停了再洗吧！",
        "res_area": "地点",
        "res_date": "日期",
        "res_time": "时间段",
        "res_max_rain": "🌧️ 最高降雨概率",
        "res_avg_rain": "🌦️ 平均降雨概率",
        "res_summary": "总结",
        "res_best_time": "最佳洗衣时间",
        "table_title": "📊 分时段降雨预报与洗衣计划表",
        "btn_download": "📥 下载洗衣计划表 (CSV)",
        "err_prefix": "发生错误",
        "radar_toggle": "🛰️ 查看实时降雨雷达 (Windy)",
        "chart_expander": "📈 点击展开/收起降雨概率图表 (%)",
        "features_title": "✨ 应用亮点功能（点击查看）",
        "features_body": """
        - **智能 NLP 地点解析：** 支持纠错、口语及简称，并自动过滤虚假地名。
        - **Google 地图 + GPS：** 可手动在地图选点或获取当前 GPS 定位（地图自动切换语言）。
        - **自由日历选期 & 实时降雨提醒：** 支持单日或多日查询，当前正在下雨时会立刻提醒。
        - **实时降雨雷达：** 一键开启 Windy 实时雨云雷达（自动同步语言）。
        - **支持 5 种语言：** 泰语、英语、中文、日语、西班牙语（切换语言无需重新输入地点）。
        - **表格与导出：** Pandas 洗衣计划表、降雨图表及 CSV 下载。
        """,
        "cols": ["时间", "降雨概率 (%)", "湿度 (%)", "风险等级", "洗衣建议", "提醒消息"]
    },
    "🇯🇵 日本語": {
        "lang_name": "Japanese (日本語)",
        "lang_code": "ja",
        "title": "👕 洗濯、いつする？ 🌧️",
        "subtitle": "**Gemini AI × リアルタイム天気予報で最適な洗濯タイミングを提案**",
        "lang_label": "🌐 言語を選択",
        "disclaimer": "⚠️ ご注意：本サイトの情報は天気予報に基づくため、実際の天候と異なる場合があります。",
        "sidebar_header": "作成者情報",
        "sidebar_name": "**氏名:** PIYAKORN KOTCHASATIT",
        "sidebar_id": "**学籍番号:** 6841008022",
        "sidebar_course": "**科目:** Programming for NLP (PA 4)",
        "sidebar_info": "Gemini AIと地図・リアルタイム天気予報を組み合わせて最適な洗濯プランを提案します。",
        "mode_label": "🧭 場所の指定方法を選択",
        "mode_options": [
            "🔍 場所を検索（地名・大学・駅・施設）",
            "🗺️ Googleマップで選択 / 現在地GPS"
        ],
        "loc_label": "📍 エリア名・大学・駅名・施設名を入力（Enterキーで候補を表示）",
        "loc_placeholder": "例：東京 秋葉原、東京大学、大阪 難波、京都 祇園",
        "loc_searching": "実在する場所を検索・確認中...",
        "err_typo_loc": "地名に入力ミスがあるか、該当する場所が見つかりませんでした。もう一度入力してみてください。",
        "gps_title": "📍 下のアイコンを押して現在地GPSを取得（ブラウザの位置情報を許可してください）：",
        "map_hint": "👆 または下のGoogleマップ上の任意の場所をクリックしてピンを立ててください：",
        "picked_loc_label": "📌 選択中の場所：",
        "open_gmaps": "🔗 この場所をGoogleマップで開く",
        "date_label": "📅 カレンダーから日付を選択（1日または複数日を選択可能）",
        "time_label": "⏰ 洗濯する時間帯",
        "time_options": [
            "⚡ 今すぐ（現在の時刻から）",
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
        "warn_no_loc": "先に場所を検索して選択するか、地図上でピンを指定してください。",
        "spinner": "雨雲レーダーを確認して洗濯プランを作成中です...（アクセス集中時は少しお時間がかかる場合があります）",
        "raining_now_msg": "☔ 現在の雨アラート！このエリアでは今まさに雨が降っています（降水量 {rain_mm} mm）。今は洗濯を控えて、雨が止むのを待ちましょう！",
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
        "radar_toggle": "🛰️ リアルタイム雨雲レーダーを表示 (Windy)",
        "chart_expander": "📈 降水確率グラフを表示/非表示 (%)",
        "features_title": "✨ 主な機能（クリックして表示）",
        "features_body": """
        - **スマートNLP地名解析：** 誤字・話し言葉・略称に対応し、実在しない地名を自動除外。
        - **Googleマップ＋GPS：** 地図上でピン指定、または現在地GPSを自動取得（地図も言語自動切替）。
        - **カレンダー選択＆現在の雨アラート：** 1日〜複数日指定に対応し、今雨が降っていれば即座にお知らせ。
        - **リアルタイム雨雲レーダー：** Windyのライブ雨雲レーダーをワンタップ表示（言語自動切替）。
        - **5言語対応：** タイ語・英語・中国語・日本語・スペイン語（言語切替時も再入力不要で即翻訳）。
        - **表＆CSV出力：** Pandas洗濯プラン表、降水確率グラフ、CSVダウンロード対応。
        """,
        "cols": ["時間", "降水確率 (%)", "湿度 (%)", "リスクレベル", "洗濯アドバイス", "お知らせメッセージ"]
    },
    "🇪🇸 Español": {
        "lang_name": "Spanish (Español)",
        "lang_code": "es",
        "title": "👕 ¿Cuándo lavar la ropa? 🌧️",
        "subtitle": "**Pronóstico de lluvia inteligente y planificador de lavado con Gemini AI + Clima en tiempo real**",
        "lang_label": "🌐 Seleccionar idioma",
        "disclaimer": "⚠️ Aviso: Este sitio ofrece pronósticos del tiempo, por lo que pueden existir variaciones respecto al clima real.",
        "sidebar_header": "Información del Creador",
        "sidebar_name": "**Nombre:** PIYAKORN KOTCHASATIT",
        "sidebar_id": "**ID de Estudiante:** 6841008022",
        "sidebar_course": "**Curso:** Programming for NLP (PA 4)",
        "sidebar_info": "Esta app combina Gemini AI, mapas interactivos y clima en tiempo real para ayudarte a lavar la ropa.",
        "mode_label": "🧭 ¿Cómo deseas elegir la ubicación?",
        "mode_options": [
            "🔍 Buscar lugar (Ciudad / Universidad / Sitio)",
            "🗺️ Elegir en Google Maps / GPS actual"
        ],
        "loc_label": "📍 Escribe un lugar, universidad, barrio o ciudad (pulsa Enter)",
        "loc_placeholder": "ej., Universidad Complutense Madrid, Sagrada Familia Barcelona, Ciudad de México",
        "loc_searching": "Buscando y verificando ubicaciones reales...",
        "err_typo_loc": "Parece que escribiste mal el nombre del lugar o no existe. Por favor, inténtalo de nuevo.",
        "gps_title": "📍 Pulsa el icono abajo para obtener tu ubicación GPS actual (permite el acceso en el navegador):",
        "map_hint": "👆 O haz clic en cualquier punto del mapa de Google abajo para colocar un pin:",
        "picked_loc_label": "📌 Ubicación seleccionada:",
        "open_gmaps": "🔗 Abrir este punto en Google Maps",
        "date_label": "📅 Selecciona fecha(s) en el calendario (1 día o rango de varios días)",
        "time_label": "⏰ Horario para lavar la ropa",
        "time_options": [
            "⚡ Ahora mismo (Desde la hora actual en adelante)",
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
        "warn_no_loc": "Por favor, busca y selecciona una ubicación o marca un punto en el mapa.",
        "spinner": "Revisando el radar de lluvia y creando tu plan... (Puede tardar un poco más si hay mucha demanda)",
        "raining_now_msg": "☔ ¡Alerta de lluvia ahora mismo! Está lloviendo en esta zona ({rain_mm} mm). ¡Mejor espera un poco antes de lavar la ropa!",
        "res_area": "Zona",
        "res_date": "Fecha",
        "res_time": "Horario",
        "res_max_rain": "🌧️ Prob. máxima de lluvia",
        "res_avg_rain": "🌦️ Prob. promedio de lluvia",
        "res_summary": "Resumen",
        "res_best_time": "Mejor horario para lavar",
        "table_title": "📊 Pronóstico de lluvia y plan por horario",
        "btn_download": "📥 Descargar plan de lavado (CSV)",
        "err_prefix": "Error",
        "radar_toggle": "🛰️ Ver radar de lluvia en tiempo real (Windy)",
        "chart_expander": "📈 Clic para mostrar/ocultar gráfico de lluvia (%)",
        "features_title": "✨ Funciones destacadas (Clic para ver)",
        "features_body": """
        - **NLP inteligente de ubicaciones:** Entiende errores, abreviaturas y filtra lugares falsos.
        - **Google Maps + GPS:** Marca un punto en el mapa o usa tu ubicación GPS actual (mapa traducido automáticamente).
        - **Calendario flexible y alerta actual:** Elige 1 día o varios días, con aviso inmediato si está lloviendo ahora.
        - **Radar de lluvia en tiempo real:** Activa el radar de nubes de Windy en tu idioma automáticamente.
        - **Soporte para 5 idiomas:** Tailandés, inglés, chino, japonés y español (cambia de idioma al instante sin volver a escribir).
        - **Tabla y descarga:** Plan en tabla Pandas con gráfico de lluvia y descarga CSV.
        """,
        "cols": ["Hora", "Prob. lluvia (%)", "Humedad (%)", "Nivel de riesgo", "Consejo de lavado", "Mensaje de aviso"]
    }
}

NOMINATIM_HEADERS = {"User-Agent": "SakPhaTonNaiDeeApp/3.7 (student-nlp-project)"}
RAIN_WEATHER_CODES = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99}


def clean_hallucinated_chars(text: str) -> str:
    """ลบตัวอักษรแปลกปลอม (เช่น อาหรับ รัสเซีย) ที่โมเดลอาจแทรกผิดพลาดในคำ"""
    return re.sub(r"[\u0400-\u04FF\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]+", "", str(text)).strip()


def call_gemini_json(prompt: str, retries: int = 3, temp: float = 0.1) -> dict:
    """เรียก Gemini API พร้อมลองซ้ำและสลับโมเดลสำรองอัตโนมัติเมื่อติด Error 503"""
    models_to_try = [
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.5-flash",
        "gemini-3.1-flash-lite",
    ]
    last_error = None

    for model_name in models_to_try:
        for i in range(retries):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=temp,
                    ),
                )
                return json.loads(response.text, strict=False)
            except Exception as e:
                last_error = e
                err_msg = str(e).upper()
                if any(k in err_msg for k in ["503", "UNAVAILABLE", "OVERLOADED", "429", "RESOURCE_EXHAUSTED"]):
                    if i < retries - 1:
                        time.sleep(2 * (i + 1))
                        continue
                    break
                elif "404" in err_msg or "NOT_FOUND" in err_msg:
                    break
                else:
                    raise e

    raise last_error


@st.cache_data(ttl=3600, show_spinner=False)
def geocode_real_place(query: str, local_query: str = "", fallback_city: str = ""):
    """ค้นหาพิกัดจริงทั้งภาษาไทย/ท้องถิ่น และภาษาอังกฤษ เพื่อให้หมุดปักตรงสถานที่ที่สุด"""
    for q in [local_query, query]:
        if not q:
            continue
        try:
            nom_url = "https://nominatim.openstreetmap.org/search"
            res = requests.get(
                nom_url,
                params={"q": q, "format": "json", "limit": 1},
                headers=NOMINATIM_HEADERS,
                timeout=8,
            ).json()
            if isinstance(res, list) and len(res) > 0:
                return float(res[0]["lat"]), float(res[0]["lon"])
        except Exception:
            pass

    for q in [query, fallback_city]:
        if not q:
            continue
        try:
            om_url = "https://geocoding-api.open-meteo.com/v1/search"
            res = requests.get(
                om_url,
                params={"name": q, "count": 1, "language": "en", "format": "json"},
                timeout=8,
            ).json()
            if "results" in res and len(res["results"]) > 0:
                loc = res["results"][0]
                return float(loc["latitude"]), float(loc["longitude"])
        except Exception:
            pass

    return None, None


@st.cache_data(ttl=3600, show_spinner=False)
def reverse_geocode_coords(lat: float, lon: float, lang_code: str) -> str:
    """แปลงพิกัด GPS หรือจุดที่จิ้มบนแผนที่ ให้เป็นชื่อสถานที่จริงตามภาษาที่เลือก"""
    try:
        url = "https://nominatim.openstreetmap.org/reverse"
        res = requests.get(
            url,
            params={"lat": lat, "lon": lon, "format": "json", "zoom": 14},
            headers={**NOMINATIM_HEADERS, "Accept-Language": lang_code},
            timeout=8,
        ).json()
        addr = res.get("address", {})
        parts = [
            addr.get("amenity") or addr.get("university") or addr.get("suburb") or addr.get("quarter") or addr.get("town") or addr.get("village"),
            addr.get("city_district") or addr.get("district") or addr.get("county"),
            addr.get("city") or addr.get("state") or addr.get("province"),
            addr.get("country"),
        ]
        clean_parts = []
        for p in parts:
            if p and p not in clean_parts:
                clean_parts.append(p)
        if clean_parts:
            return ", ".join(clean_parts)
        if res.get("display_name"):
            return res["display_name"]
    except Exception:
        pass
    return f"{lat:.4f}, {lon:.4f}"


@st.cache_data(ttl=3600, show_spinner=False)
def suggest_locations_v3(user_location_text: str, lang_name: str) -> dict:
    """NLP ขั้นที่ 1: เดาคำผิด/คำย่อ/คำผสมภาษา และแปลผลลัพธ์เป็นภาษาที่เลือก 100% ทุกภาษา"""
    prompt = f"""
    You are a multilingual Search Engine location autocomplete & typo-correction engine.
    Target Output Language: {lang_name}
    User Input Query: "{user_location_text}"

    YOUR JOB:
    1. Understand the user's intent regardless of input language, mixed scripts, typos, or abbreviations:
       - "วัดpho" / "wat pho" -> Wat Phra Chetuphon (Wat Pho), Bangkok, Thailand
       - "ban mo" / "บ้านหม้อ" -> Ban Mo, Phra Nakhon, Bangkok, Thailand
       - "บางปะอุน" / "bang pa in" -> Bang Pa-in District, Phra Nakhon Si Ayutthaya, Thailand
       - "จุฬาฯ" / "chula" -> Chulalongkorn University, Pathum Wan, Bangkok, Thailand
    2. Return 3 to 5 ranked, real matching/nearby places (best match first, followed by related landmarks/districts).
    3. ONLY reject ("is_valid": false) if the input is completely made-up nonsense, pure gibberish, or a personal home.

    STRICT OUTPUT LANGUAGE RULE (CRITICAL FOR ALL 5 LANGUAGES):
    - Every single "display_name" MUST be written completely in {lang_name}.
    - If Target Output Language is English, write ONLY in English (e.g., "Wat Pho (Wat Phra Chetuphon), Bangkok, Thailand" — NEVER output Thai script).
    - If Target Output Language is Simplified Chinese, write ONLY in Simplified Chinese (e.g., "泰国曼谷卧佛寺").
    - If Target Output Language is Japanese, write ONLY in Japanese (e.g., "ワット・ポー（バンコク、タイ）").
    - If Target Output Language is Spanish, write ONLY in Spanish (e.g., "Wat Pho, Bangkok, Tailandia").
    - If Target Output Language is Thai, write ONLY in Thai (e.g., "วัดพระเชตุพนวิมลมังคลาราม (วัดโพธิ์) กรุงเทพมหานคร").
    - NEVER insert Arabic, Cyrillic, or mixed unintended scripts inside words.

    Respond strictly in JSON format:
    {{
        "is_valid": true,
        "suggestions": [
            {{
                "display_name": "Full clean place name written strictly in {lang_name}",
                "local_query": "Exact official name in local language + city/province",
                "search_query": "Exact official English name + city/country",
                "fallback_city": "Broader city or province in English"
            }}
        ]
    }}
    """
    data = call_gemini_json(prompt, temp=0.3)
    if not data.get("is_valid", False):
        return {"is_valid": False, "suggestions": []}

    verified_suggestions = []
    seen_names = set()
    for item in data.get("suggestions", []):
        query = clean_hallucinated_chars(item.get("search_query", ""))
        local_q = clean_hallucinated_chars(item.get("local_query", ""))
        fallback = clean_hallucinated_chars(item.get("fallback_city", ""))
        disp = clean_hallucinated_chars(item.get("display_name", ""))
        if not disp or disp in seen_names or (not query and not local_q):
            continue
        lat, lon = geocode_real_place(query, local_q, fallback)
        if lat is not None and lon is not None:
            seen_names.add(disp)
            item["display_name"] = disp
            item["lat"] = lat
            item["lon"] = lon
            verified_suggestions.append(item)

    if not verified_suggestions:
        return {"is_valid": False, "suggestions": []}

    return {"is_valid": True, "suggestions": verified_suggestions[:5]}


@st.cache_data(ttl=900, show_spinner=False)
def get_weather_forecast(lat: float, lon: float, days: int = 7) -> tuple:
    """ดึงข้อมูลพยากรณ์อากาศรายชั่วโมง 7 วัน + สภาพอากาศปัจจุบัน ณ วินาทีนี้จาก Open-Meteo"""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,precipitation,rain,weather_code",
        "hourly": "temperature_2m,relative_humidity_2m,precipitation_probability,precipitation",
        "timezone": "auto",
        "forecast_days": days,
    }
    res = requests.get(url, params=params, timeout=10).json()
    current = res.get("current", {})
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
    return summary, current


@st.cache_data(ttl=900, show_spinner=False)
def analyze_laundry_plan(location_name: str, weather_data: list, target_date_desc: str, target_time_desc: str, tone: str, lang_name: str, cols: list, is_raining_now: bool, today_str: str) -> dict:
    """NLP ขั้นที่ 2: ให้ Gemini วิเคราะห์ข้อมูลอากาศ + วันเวลา + โทนการเตือน ในภาษาที่เลือก"""
    rain_now_note = "IMPORTANT: It is CURRENTLY RAINING right now at this location! Mention this in your summary and advise not to do laundry yet." if is_raining_now else ""
    prompt = f"""
    You are a helpful AI assistant from the app "ซักผ้าตอนไหนดี" (When to Do Laundry?).
    Output Language: {lang_name} (Write ALL text values strictly in {lang_name}).
    Location: {location_name}
    Today's Date: {today_str}
    Target Date: {target_date_desc}
    Target Time Window: {target_time_desc}
    Tone/Persona: {tone}
    {rain_now_note}

    CRITICAL DATE & TIME WORDING RULE:
    - Compare "Target Date" ({target_date_desc}) with "Today's Date" ({today_str}).
    - If Target Date is NOT solely today (i.e., it is a future date or a multi-day range), NEVER use words like "today", "this morning", "this afternoon", "this evening", "tonight" (e.g., NEVER say "วันนี้", "เช้านี้", "บ่ายนี้", "เย็นนี้", "คืนนี้" in Thai).
    - Instead, refer to the exact date or "that day" (e.g., "เย็นวันที่ 13 ธันวาคม", "ช่วงเย็นวันนั้น", "on December 13 evening", "that evening").

    STRICT SAFETY, POLITENESS & SPELLING RULES (VERY IMPORTANT):
    - In EVERY language (Thai, English, Chinese, Japanese, Spanish), you MUST ALWAYS use polite, respectful, warm, and positive words.
    - NEVER use profanity, swear words, slang insults, derogatory terms, mocking, or harsh/negative language.
    - You can be fun, cheerful, witty, and lively, while remaining polite and kind at all times.
    - SPELLING ACCURACY: Write every single word cleanly and accurately in {lang_name} ONLY. NEVER mix alphabets or scripts inside a word.
    - FOCUS ON DOING LAUNDRY (ซักผ้า / washing clothes), not just hanging clothes.

    Real weather forecast data (every 3 hours, local time):
    {json.dumps(weather_data, ensure_ascii=False)}

    Your tasks:
    1. Write a short, engaging summary telling the user whether they should do laundry on "{target_date_desc}" during "{target_time_desc}", when rain might fall, and the best time to wash clothes (matching the tone "{tone}").
    2. Analyze each time slot from the data above and create a schedule list using these EXACT JSON keys:
       - "{cols[0]}" (YYYY-MM-DD HH:MM)
       - "{cols[1]}" (integer only, no % symbol)
       - "{cols[2]}" (integer only, no % symbol)
       - "{cols[3]}" (e.g. Safe ☀️ / Watch out ⛅ / Avoid washing! ⛈️ translated to {lang_name})
       - "{cols[4]}" (laundry advice based on rain prob, humidity, temp)
       - "{cols[5]}" (polite & fun alert message in the selected tone)

    Respond strictly in JSON format:
    {{
        "headline": "Short catchy headline in {lang_name}",
        "overall_summary": "2-3 sentences overview in {lang_name}",
        "best_time_to_wash": "Best laundry window in {lang_name}",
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
LANG_OPTIONS = ["🇹🇭 ไทย", "🇬🇧 English", "🇨🇳 中文", "🇯🇵 日本語", "🇪🇸 Español"]
cur_lang = st.session_state.get("lang_selector", "🇹🇭 ไทย")
if cur_lang not in LANG_OPTIONS:
    cur_lang = "🇹🇭 ไทย"

top_left, top_right = st.columns([4, 1.3])
with top_right:
    selected_lang = st.selectbox(
        TEXTS[cur_lang]["lang_label"],
        options=LANG_OPTIONS,
        index=LANG_OPTIONS.index(cur_lang),
        key="lang_selector"
    )

T = TEXTS[selected_lang]
gmaps_lang = "zh-CN" if T["lang_code"] == "zh" else T["lang_code"]

with top_left:
    st.title(T["title"])
    st.markdown(T["subtitle"])
    st.caption(T["disclaimer"])

# แถบด้านข้าง (Sidebar)
with st.sidebar:
    st.header(T["sidebar_header"])
    st.markdown(T["sidebar_name"])
    st.markdown(T["sidebar_id"])
    st.markdown(T["sidebar_course"])
    st.divider()
    st.info(T["sidebar_info"])
    with st.expander(T["features_title"]):
        st.markdown(T["features_body"])

# เก็บค่าเริ่มต้นใน session_state
if "map_lat" not in st.session_state:
    st.session_state.map_lat = 13.7563
if "map_lon" not in st.session_state:
    st.session_state.map_lon = 100.5018
if "last_gps_coords" not in st.session_state:
    st.session_state.last_gps_coords = None
if "has_searched" not in st.session_state:
    st.session_state.has_searched = False
if "saved_mode_idx" not in st.session_state:
    st.session_state.saved_mode_idx = 0
if "saved_loc_idx" not in st.session_state:
    st.session_state.saved_loc_idx = 0
if "saved_time_idx" not in st.session_state:
    st.session_state.saved_time_idx = 0
if "saved_tone_idx" not in st.session_state:
    st.session_state.saved_tone_idx = 0
if "prev_lang" not in st.session_state:
    st.session_state.prev_lang = selected_lang
if "original_query" not in st.session_state:
    st.session_state.original_query = ""
if "loc_box_options" not in st.session_state:
    st.session_state.loc_box_options = []
if "loc_box_index" not in st.session_state:
    st.session_state.loc_box_index = None

final_lat = None
final_lon = None
final_display_name = None

with st.container(border=True):
    mode_idx = st.radio(
        T["mode_label"],
        options=[0, 1],
        format_func=lambda i: T["mode_options"][i],
        index=st.session_state.saved_mode_idx,
        horizontal=True,
        key=f"mode_selector_{selected_lang}"
    )
    st.session_state.saved_mode_idx = mode_idx

    # ---------- โหมดที่ 1: พิมพ์ค้นหาสถานที่ (ช่องเดียวแบบ Search Engine รองรับการแปลและพิมพ์ใหม่ทุกภาษา) ----------
    if mode_idx == 0:
        if "loc_box_options" not in st.session_state:
            st.session_state.loc_box_options = []
        if "loc_box_index" not in st.session_state:
            st.session_state.loc_box_index = None
        if "active_selected_label" not in st.session_state:
            st.session_state.active_selected_label = ""

        # แปลตัวเลือกเดิมเฉพาะตอนกดเปลี่ยนภาษาเท่านั้น
        if st.session_state.prev_lang != selected_lang:
            st.session_state.prev_lang = selected_lang
            if st.session_state.original_query and st.session_state.loc_box_options:
                try:
                    sync_data = suggest_locations_v3(st.session_state.original_query, T["lang_name"])
                    sync_suggs = sync_data.get("suggestions", [])
                    if sync_data.get("is_valid", False) and sync_suggs:
                        new_opts = [s["display_name"] for s in sync_suggs]
                        idx = min(st.session_state.saved_loc_idx, len(new_opts) - 1)
                        st.session_state.loc_box_options = new_opts
                        st.session_state.loc_box_index = idx
                        st.session_state.active_selected_label = new_opts[idx]
                except Exception:
                    pass

        selected_text = st.selectbox(
            T["loc_label"],
            options=st.session_state.loc_box_options,
            index=st.session_state.loc_box_index,
            placeholder=T["loc_placeholder"],
            accept_new_options=True,
            key=f"single_loc_combobox_{selected_lang}"
        )

        if selected_text and selected_text.strip():
            current_val = selected_text.strip()

            # แยกแยะ 3 กรณี: (1) ค้างค่าเดิมที่เลือกไว้แล้ว (2) กดเลือกตัวอื่นจากดรอปดาวน์ (3) พิมพ์คำใหม่เอง
            if current_val == st.session_state.active_selected_label and st.session_state.loc_box_options:
                pass
            elif current_val in st.session_state.loc_box_options:
                st.session_state.saved_loc_idx = st.session_state.loc_box_options.index(current_val)
                st.session_state.loc_box_index = st.session_state.saved_loc_idx
                st.session_state.active_selected_label = current_val
            else:
                # ผู้ใช้พิมพ์ชื่อสถานที่ใหม่ -> ล้างค่าเก่าทั้งหมดแล้วค้นหาใหม่ทันที
                st.session_state.original_query = current_val
                st.session_state.loc_box_options = []
                st.session_state.loc_box_index = None
                st.session_state.saved_loc_idx = 0
                st.session_state.active_selected_label = ""

            query_to_search = st.session_state.original_query or current_val
            with st.spinner(T["loc_searching"]):
                try:
                    loc_data = suggest_locations_v3(query_to_search, T["lang_name"])
                    suggestions = loc_data.get("suggestions", [])
                    if not loc_data.get("is_valid", False) or not suggestions:
                        st.warning(T["err_typo_loc"])
                        st.session_state.loc_box_options = []
                        st.session_state.loc_box_index = None
                        st.session_state.active_selected_label = ""
                        st.session_state.has_searched = False
                    else:
                        new_options = [s["display_name"] for s in suggestions]
                        chosen_idx = min(st.session_state.saved_loc_idx, len(suggestions) - 1)
                        chosen_label = new_options[chosen_idx]

                        if (
                            st.session_state.loc_box_options != new_options
                            or st.session_state.loc_box_index != chosen_idx
                            or st.session_state.active_selected_label != chosen_label
                        ):
                            st.session_state.loc_box_options = new_options
                            st.session_state.loc_box_index = chosen_idx
                            st.session_state.saved_loc_idx = chosen_idx
                            st.session_state.active_selected_label = chosen_label
                            st.rerun()

                        chosen = suggestions[chosen_idx]
                        final_lat = chosen["lat"]
                        final_lon = chosen["lon"]
                        final_display_name = chosen["display_name"]
                        gmaps_url = f"https://www.google.com/maps?q={final_lat},{final_lon}&hl={gmaps_lang}"
                        st.markdown(f"✅ **{final_display_name}** &nbsp;|&nbsp; [{T['open_gmaps']}]({gmaps_url}) (`{final_lat:.4f}, {final_lon:.4f}`)")
                except Exception as e:
                    st.error(f"{T['err_prefix']}: {e}")
        else:
            st.session_state.original_query = ""
            st.session_state.loc_box_options = []
            st.session_state.loc_box_index = None
            st.session_state.saved_loc_idx = 0
            st.session_state.active_selected_label = ""
            st.session_state.has_searched = False
            
    # ---------- โหมดที่ 2: จิ้มแผนที่ Google Maps + กดเช็ก GPS ปัจจุบัน ----------
    else:
        st.session_state.prev_lang = selected_lang
        st.markdown(T["gps_title"])
        gps_data = streamlit_geolocation()
        if gps_data and gps_data.get("latitude") is not None and gps_data.get("longitude") is not None:
            new_gps = (round(gps_data["latitude"], 5), round(gps_data["longitude"], 5))
            if st.session_state.last_gps_coords != new_gps:
                st.session_state.last_gps_coords = new_gps
                st.session_state.map_lat = gps_data["latitude"]
                st.session_state.map_lon = gps_data["longitude"]

        st.markdown(T["map_hint"])

        m = folium.Map(
            location=[st.session_state.map_lat, st.session_state.map_lon],
            zoom_start=13,
            tiles=f"https://mt1.google.com/vt/lyrs=m&hl={gmaps_lang}" + "&x={x}&y={y}&z={z}",
            attr="Google Maps",
        )
        folium.Marker(
            [st.session_state.map_lat, st.session_state.map_lon],
            tooltip="Pin",
            icon=folium.Icon(color="red", icon="cloud"),
        ).add_to(m)

        map_output = st_folium(m, height=360, use_container_width=True, key=f"gmap_{gmaps_lang}")

        if map_output and map_output.get("last_clicked"):
            clicked_lat = map_output["last_clicked"]["lat"]
            clicked_lon = map_output["last_clicked"]["lng"]
            if (
                round(clicked_lat, 5) != round(st.session_state.map_lat, 5)
                or round(clicked_lon, 5) != round(st.session_state.map_lon, 5)
            ):
                st.session_state.map_lat = clicked_lat
                st.session_state.map_lon = clicked_lon
                st.rerun()

        final_lat = st.session_state.map_lat
        final_lon = st.session_state.map_lon
        final_display_name = reverse_geocode_coords(final_lat, final_lon, T["lang_code"])
        gmaps_url = f"https://www.google.com/maps?q={final_lat},{final_lon}&hl={gmaps_lang}"
        st.success(f"{T['picked_loc_label']} **{final_display_name}** &nbsp;|&nbsp; [{T['open_gmaps']}]({gmaps_url})")

    st.divider()

    # ---------- ส่วนเลือกวัน (ปฏิทินแบบ Agoda), เวลา (มี "ตอนนี้"), และสไตล์คนเตือน ----------
    col1, col2, col3 = st.columns([1.15, 1.2, 1.1])
    with col1:
        today_date = date.today()
        max_date = today_date + timedelta(days=6)
        selected_dates = st.date_input(
            T["date_label"],
            value=(today_date, today_date),
            min_value=today_date,
            max_value=max_date,
            key="date_picker"
        )
        if isinstance(selected_dates, tuple):
            if len(selected_dates) == 2:
                start_d, end_d = selected_dates
            elif len(selected_dates) == 1:
                start_d = end_d = selected_dates[0]
            else:
                start_d = end_d = today_date
        else:
            start_d = end_d = selected_dates

        if start_d == end_d:
            date_option_text = start_d.strftime("%Y-%m-%d")
        else:
            date_option_text = f"{start_d.strftime('%Y-%m-%d')} → {end_d.strftime('%Y-%m-%d')}"

    with col2:
        time_idx = st.selectbox(
            T["time_label"],
            options=range(len(T["time_options"])),
            format_func=lambda i: T["time_options"][i],
            index=st.session_state.saved_time_idx,
            key=f"time_selector_{selected_lang}"
        )
        st.session_state.saved_time_idx = time_idx
        time_option_text = T["time_options"][time_idx]

        start_hour, end_hour = 6, 24
        if time_idx == 7:  # ระบุเวลาเฉพาะเจาะจง
            time_range = st.slider(
                T["slider_label"],
                min_value=0, max_value=24, value=(8, 17), step=1,
                format="%02d:00",
                key="custom_time_slider"
            )
            start_hour, end_hour = time_range

    with col3:
        tone_idx = st.selectbox(
            T["tone_label"],
            options=range(len(T["tone_options"])),
            format_func=lambda i: T["tone_options"][i],
            index=st.session_state.saved_tone_idx,
            key=f"tone_selector_{selected_lang}"
        )
        st.session_state.saved_tone_idx = tone_idx
        tone = T["tone_options"][tone_idx]

# ปุ่มเปิดดูเรดาร์ฝนเรียลไทม์ (เปลี่ยนภาษาตามที่เลือกอัตโนมัติ)
if final_lat is not None and final_lon is not None:
    if st.toggle(T["radar_toggle"], value=False, key="radar_toggle_btn"):
        windy_url = (
            f"https://embed.windy.com/embed2.html?lat={final_lat}&lon={final_lon}"
            f"&detailLat={final_lat}&detailLon={final_lon}&width=650&height=420"
            f"&zoom=10&level=surface&overlay=rain&product=ecmwf&menu=&message=true"
            f"&marker=true&calendar=now&pressure=&type=map&location=coordinates"
            f"&detail=&metricWind=km%2Fh&metricTemp=%C2%B0C&radarRange=-1"
            f"&lang={T['lang_code']}"
        )
        with st.container(border=True):
            components.iframe(windy_url, height=420)

if st.button(T["btn_check"], type="primary", use_container_width=True):
    if final_lat is None or final_lon is None:
        st.warning(T["warn_no_loc"])
        st.session_state.has_searched = False
    else:
        st.session_state.has_searched = True

# แสดงผลลัพธ์ค้างไว้เสมอเมื่อค้นหาแล้ว (สลับภาษาปุ๊บ แปลผลลัพธ์ทันทีไม่ต้องกดปุ่มใหม่)
if st.session_state.has_searched and final_lat is not None and final_lon is not None:
    with st.spinner(T["spinner"]):
        try:
            weather_data, current_weather = get_weather_forecast(final_lat, final_lon, days=7)

            # เช็กว่าตอนนี้ฝนกำลังตกอยู่หรือไม่
            cur_rain = current_weather.get("rain", 0) or 0
            cur_precip = current_weather.get("precipitation", 0) or 0
            cur_wcode = current_weather.get("weather_code", 0) or 0
            is_raining_now = (cur_rain > 0) or (cur_precip > 0) or (cur_wcode in RAIN_WEATHER_CODES)
            rain_mm_display = max(cur_rain, cur_precip)

            # ดึงชั่วโมงปัจจุบันตามเวลาท้องถิ่นของสถานที่นั้นๆ
            cur_time_str = current_weather.get("time", "")
            if cur_time_str:
                cur_dt = datetime.strptime(cur_time_str, "%Y-%m-%dT%H:%M")
                cur_local_hour = cur_dt.hour
            else:
                cur_local_hour = datetime.now().hour

            # สร้างลิสต์วันที่ทั้งหมดที่ผู้ใช้เลือกจากปฏิทิน
            target_dates = []
            d_iter = start_d
            while d_iter <= end_d:
                target_dates.append(d_iter.strftime("%Y-%m-%d"))
                d_iter += timedelta(days=1)

            # กรองตามช่วงเวลา (ถ้าเลือก "ตอนนี้" แต่วันที่เลือกเป็นวันอนาคต ให้เริ่มตั้งแต่ 06:00 น.)
            if time_idx == 0:
                start_h = cur_local_hour if start_d == today_date else 6
                end_h = 24
            elif time_idx == 1:      # ตลอดทั้งวัน (06:00 - 24:00)
                start_h, end_h = 6, 24
            elif time_idx == 2:      # ช่วงกลางคืน (00:00 - 06:00)
                start_h, end_h = 0, 6
            elif time_idx == 3:      # ช่วงเช้า (06:00 - 12:00)
                start_h, end_h = 6, 12
            elif time_idx == 4:      # ช่วงสายถึงบ่าย (09:00 - 16:00)
                start_h, end_h = 9, 16
            elif time_idx == 5:      # ช่วงบ่ายถึงเย็น (12:00 - 18:00)
                start_h, end_h = 12, 18
            elif time_idx == 6:      # ช่วงเย็นถึงค่ำ (16:00 - 22:00)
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

            rain_probs = []
            for e in filtered_weather:
                val = e.get("rain_prob_pct")
                if val is not None:
                    try:
                        rain_probs.append(float(str(val).replace("%", "").strip()))
                    except ValueError:
                        pass
            max_rain = round(max(rain_probs)) if rain_probs else 0
            avg_rain = round(sum(rain_probs) / len(rain_probs)) if rain_probs else 0

            if max_rain >= 60:
                max_bg, max_border, max_color = "#fef2f2", "#ef4444", "#b91c1c"
            elif max_rain >= 30:
                max_bg, max_border, max_color = "#fffbeb", "#f59e0b", "#b45309"
            else:
                max_bg, max_border, max_color = "#ecfdf5", "#10b981", "#047857"

            if time_idx == 0:
                time_desc = f"{time_option_text} ({start_h:02d}:00 - 24:00)"
            elif time_idx == 7:
                time_desc = f"{start_h:02d}:00 - {end_h:02d}:00"
            else:
                time_desc = time_option_text

            result = analyze_laundry_plan(
                final_display_name,
                filtered_weather,
                date_option_text,
                time_desc,
                tone,
                T["lang_name"],
                T["cols"],
                is_raining_now,
                today_date.strftime("%Y-%m-%d")
            )

            # แจ้งเตือนด่วนถ้าตอนนี้ฝนกำลังตกอยู่
            if is_raining_now:
                st.markdown(
                    f'<div class="raining-now-alert">{T["raining_now_msg"].format(rain_mm=rain_mm_display)}</div>',
                    unsafe_allow_html=True
                )

            gmaps_result_url = f"https://www.google.com/maps?q={final_lat},{final_lon}&hl={gmaps_lang}"

            st.markdown(f"""
            <div class="result-card">
                <h2 style="color: #1e3a8a; margin-top: 0;">📢 {result['headline']}</h2>
                <p style="font-size: 1.05rem; color: #334155;">
                    📍 <strong>{T['res_area']}:</strong> {final_display_name}
                    (<a href="{gmaps_result_url}" target="_blank">Google Maps</a>) &nbsp;|&nbsp;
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
                    ✨ <strong>{T['res_best_time']}:</strong> {result['best_time_to_wash']}
                </p>
            </div>
            """, unsafe_allow_html=True)

            with st.container(border=True):
                df = pd.DataFrame(result["schedule"])
                for num_col in [T["cols"][1], T["cols"][2]]:
                    if num_col in df.columns:
                        df[num_col] = pd.to_numeric(
                            df[num_col].astype(str).str.replace("%", "", regex=False).str.strip(),
                            errors="coerce"
                        ).fillna(0).astype(int)

                st.subheader(T["table_title"])
                st.dataframe(df, use_container_width=True, hide_index=True)

                with st.expander(T["chart_expander"], expanded=False):
                    if T["cols"][0] in df.columns and T["cols"][1] in df.columns:
                        safe_col = T["cols"][1].replace(".", "")
                        chart_df = (
                            df[[T["cols"][0], T["cols"][1]]]
                            .rename(columns={T["cols"][1]: safe_col})
                            .set_index(T["cols"][0])
                        )
                        st.bar_chart(chart_df, color="#2563eb")

                csv_data = df.to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    label=T["btn_download"],
                    data=csv_data,
                    file_name="laundry_plan.csv",
                    mime="text/csv",
                )

        except Exception as e:
            st.error(f"{T['err_prefix']}: {e}")