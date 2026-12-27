
import streamlit as st
import pandas as pd
import requests
import streamlit.components.v1 as components
from urllib.parse import quote
from datetime import datetime, timezone

# =====================================
# 1. APP CONFIGURATION
# =====================================

st.set_page_config(
    page_title="KORDJAZI AI FUTURES TRADER",
    page_icon="📈",
    layout="wide"
)

st.title("🚀 KORDJAZI AI FUTURES TRADER")
st.subheader("دستیار هوشمند تحلیل بازار فیوچرز")

st.info(
    "نسخه توسعه موتور تحلیل و مدیریت سیگنال‌های معاملاتی"
)

# =====================================
# 2. SESSION STATE
# =====================================

if "market_data" not in st.session_state:
    st.session_state.market_data = None

if "market_symbol" not in st.session_state:
    st.session_state.market_symbol = None

if "market_timeframe" not in st.session_state:
    st.session_state.market_timeframe = None

if "analysis_error" not in st.session_state:
    st.session_state.analysis_error = None

# =====================================
# 3. SIDEBAR SETTINGS
# =====================================

st.sidebar.title("⚙️ تنظیمات سیستم")

symbol_input = st.sidebar.text_input(
    "نام ارز دیجیتال",
    value="BTCUSDT"
)

timeframe = st.sidebar.selectbox(
    "تایم فریم",
    ["1", "5", "15", "30", "60", "240", "D", "W"],
    index=4
)

leverage = st.sidebar.selectbox(
    "اهرم معامله",
    [1, 2, 3, 5, 10, 20, 50, 100],
    index=4
)

capital = st.sidebar.number_input(
    "سرمایه معاملاتی (USDT)",
    min_value=10.0,
    value=100.0,
    step=10.0
)

risk_percent = st.sidebar.slider(
    "درصد ریسک هر معامله",
    min_value=0.5,
    max_value=5.0,
    value=1.0,
    step=0.5
)

# =====================================
# 4. TIMEFRAME SETTINGS
# =====================================

timeframe_map = {
    "1": "1m",
    "5": "5m",
    "15": "15m",
    "30": "30m",
    "60": "1h",
    "240": "4h",
    "D": "1d",
    "W": "1w"
}

# =====================================
# 5. MARKET DATA FUNCTION
# =====================================

def get_market_data(symbol, interval):

    url = "https://fapi.binance.com/fapi/v1/klines"

    params = {
        "symbol": symbol,
        "interval": interval,
        "limit": 200
    }

    response = requests.get(
        url,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    raw_data = response.json()

    if not isinstance(raw_data, list) or not raw_data:
        raise ValueError("Invalid market data received")

    columns = [
        "time",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "close_time",
        "quote_volume",
        "trades",
        "buy_volume",
        "buy_quote",
        "ignore"
    ]

    df = pd.DataFrame(
        raw_data,
        columns=columns
    )

    for col in [
        "open",
        "high",
        "low",
        "close",
        "volume"
    ]:
        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        )

    df["time"] = pd.to_datetime(
        df["time"],
        unit="ms",
        utc=True
    )

    return df.dropna().reset_index(drop=True)

# =====================================
# 6. TECHNICAL INDICATORS
# =====================================

def calculate_indicators(df):

    df = df.copy()

    df["EMA20"] = (
        df["close"].ewm(
            span=20,
            adjust=False
        ).mean()
    )

    df["EMA50"] = (
        df["close"].ewm(
            span=50,
            adjust=False
        ).mean()
    )

    delta = df["close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1/14,
        adjust=False,
        min_periods=14
    ).mean()

    avg_loss = loss.ewm(
        alpha=1/14,
        adjust=False,
        min_periods=14
    ).mean()

    rs = avg_gain / avg_loss.replace(
        0,
        float("nan")
    )

    df["RSI"] = 100 - (100 / (1 + rs))

    previous_close = df["close"].shift(1)

    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - previous_close).abs(),
            (df["low"] - previous_close).abs()
        ],
        axis=1
    ).max(axis=1)

    df["ATR"] = tr.rolling(14).mean()

    df["VOL_AVG"] = (
        df["volume"].rolling(20).mean()
    )

    return df

# =====================================
# 7. AI SIGNAL SCORING ENGINE
# =====================================

def analyze_market(df):

    if len(df) < 60:
        raise ValueError(
            "Not enough candles for analysis"
        )

    # Use last closed candle
    current = df.iloc[-2]

    price = float(current["close"])
    ema20 = float(current["EMA20"])
    ema50 = float(current["EMA50"])
    rsi = float(current["RSI"])
    atr = float(current["ATR"])
    volume = float(current["volume"])
    avg_volume = float(current["VOL_AVG"])

    if pd.isna(atr) or pd.isna(rsi) or pd.isna(avg_volume):
        raise ValueError("Indicators are not ready")

    if atr <= 0:
        raise ValueError("Invalid ATR")

    long_score = 0
    short_score = 0

    # Trend analysis
    if price > ema20 > ema50:
        long_score += 40

    if price < ema20 < ema50:
        short_score += 40

    # RSI analysis
    if 50 < rsi < 68:
        long_score += 25

    if 32 < rsi < 50:
        short_score += 25

    # Price position
    if price > ema20:
        long_score += 20

    if price < ema20:
        short_score += 20

    # Volume confirmation
    if volume > avg_volume:
        if price > ema20:
            long_score += 15

        elif price < ema20:
            short_score += 15

    # Signal decision
    if (
        long_score >= 70
        and long_score > short_score
    ):
        signal = "LONG"

    elif (
        short_score >= 70
        and short_score > long_score
    ):
        signal = "SHORT"

    else:
        signal = "WAIT"

    return {
        "price": price,
        "rsi": rsi,
        "ema20": ema20,
        "ema50": ema50,
        "atr": atr,
        "long_score": long_score,
        "short_score": short_score,
        "signal": signal
    }

# =====================================
# 8. MARKET ANALYSIS CONTROL
# =====================================

st.header("📊 تحلیل بازار")

col1, col2 = st.columns(2)

with col1:
    st.write("ارز انتخابی:", symbol_input.upper())

with col2:
    st.write(
        "تایم فریم:",
        timeframe_map[timeframe]
    )

if st.button(
    "🚀 شروع تحلیل بازار",
    type="primary",
    use_container_width=True
):

    market_symbol = (
        symbol_input.upper()
        .replace("BINANCE:", "")
        .replace("/", "")
        .strip()
    )

    try:

        with st.spinner("دریافت اطلاعات بازار..."):

            data = get_market_data(
                market_symbol,
                timeframe_map[timeframe]
            )

            data = calculate_indicators(data)

            st.session_state.market_data = data
            st.session_state.market_symbol = market_symbol
            st.session_state.market_timeframe = timeframe
            st.session_state.analysis_error = None

        st.success("اطلاعات بازار با موفقیت دریافت شد")

    except Exception as error:

        st.session_state.market_data = None
        st.session_state.analysis_error = str(error)

# =====================================
# 9. DISPLAY MARKET ANALYSIS
# =====================================

if st.session_state.analysis_error:

    st.error(
        "خطای اتصال بازار: "
        + st.session_state.analysis_error
    )

if st.session_state.market_data is not None:

    df = st.session_state.market_data

    result = analyze_market(df)

    st.divider()

    st.header("📈 نتایج تحلیل تکنیکال")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "قیمت",
        f"{result['price']:.6f}"
    )

    col2.metric(
        "RSI",
        f"{result['rsi']:.2f}"
    )

    col3.metric(
        "ATR",
        f"{result['atr']:.6f}"
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "LONG SCORE",
        f"{result['long_score']}/100"
    )

    col2.metric(
        "SHORT SCORE",
        f"{result['short_score']}/100"
    )

    st.divider()

    st.header("🎯 سیگنال معاملاتی")

    signal = result["signal"]

    if signal == "LONG":

        st.success("🟢 LONG SIGNAL")

        entry = result["price"]
        atr = result["atr"]

        stop_loss = entry - (1.5 * atr)

        tp1 = entry + (1.5 * atr)
        tp2 = entry + (2.5 * atr)
        tp3 = entry + (3.5 * atr)

    elif signal == "SHORT":

        st.error("🔴 SHORT SIGNAL")

        entry = result["price"]
        atr = result["atr"]

        stop_loss = entry + (1.5 * atr)

        tp1 = entry - (1.5 * atr)
        tp2 = entry - (2.5 * atr)
        tp3 = entry - (3.5 * atr)

    else:

        st.warning("⏳ WAIT - NO CONFIRMED SIGNAL")

        entry = None
        stop_loss = None
        tp1 = None
        tp2 = None
        tp3 = None

    if signal != "WAIT":

        col1, col2 = st.columns(2)

        with col1:

            st.metric("ENTRY", f"{entry:.6f}")

            st.metric(
                "STOP LOSS",
                f"{stop_loss:.6f}"
            )

        with col2:

            st.metric("TP1", f"{tp1:.6f}")

            st.metric("TP2", f"{tp2:.6f}")

            st.metric("TP3", f"{tp3:.6f}")

        # Risk management
        risk_amount = capital * risk_percent / 100

        price_distance = abs(entry - stop_loss)

        position_size = (
            risk_amount / price_distance
        )

        position_value = position_size * entry

        estimated_margin = (
            position_value / leverage
        )

        st.divider()

        st.header("💰 مدیریت سرمایه")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "ریسک مجاز",
            f"{risk_amount:.2f} USDT"
        )

        col2.metric(
            "حجم تقریبی",
            f"{position_size:.5f}"
        )

        col3.metric(
            "مارجین تخمینی",
            f"{estimated_margin:.2f} USDT"
        )

        st.caption(
            "حجم پیشنهادی بر اساس فاصله حد ضرر محاسبه شده است. "
            "کارمزد، اسلیپیج و محدودیت‌های صرافی لحاظ نشده‌اند."
        )

    st.divider()

    st.header("📉 نمودار و اندیکاتورها")

    chart_data = df.set_index("time")[
        ["close", "EMA20", "EMA50"]
    ]

    st.line_chart(chart_data)

    st.divider()

    st.header("📋 اطلاعات آخرین کندل بسته‌شده")

    st.dataframe(
        df.tail(10).sort_values(
            "time",
            ascending=False
        ),
        use_container_width=True
    )

# =====================================
# 10. TRADINGVIEW CHART
# =====================================

st.divider()

st.header("📊 نمودار زنده TradingView")

chart_symbol = symbol_input.upper().strip()

if chart_symbol:

    if ":" not in chart_symbol:
        chart_symbol = "BINANCE:" + chart_symbol

    chart_interval = timeframe

    chart_url = (
        "https://www.tradingview.com/widgetembed/"
        "?symbol=" + quote(chart_symbol, safe=":")
        + "&interval=" + chart_interval
        + "&theme=dark"
        + "&style=1"
        + "&locale=en"
        + "&hide_top_toolbar=false"
        + "&allow_symbol_change=true"
    )

    components.html(
        f"""
        <iframe
            src="{chart_url}"
            width="100%"
            height="550"
            frameborder="0"
            allowtransparency="true">
        </iframe>
        """,
        height=570
    )

# =====================================
# 11. NEWS AND FUNDAMENTAL STATUS
# =====================================

st.divider()

st.header("📰 اخبار و تحلیل بنیادی")

st.info(
    "اتصال اخبار روزانه و تحلیل بنیادی "
    "در مرحله توسعه بعدی انجام خواهد شد."
)

# =====================================
# 12. FUTURES EXCHANGE CONNECTION
# =====================================

st.divider()

st.header("🔗 اتصال صرافی Ourbit")

st.warning(
    "اتصال حساب Ourbit هنوز فعال نشده است. "
    "در این نسخه هیچ سفارش واقعی ارسال نمی‌شود."
)

# =====================================
# 13. TRADE APPROVAL SECURITY
# =====================================

st.divider()

st.header("🔐 امنیت معاملات")

st.success(
    "حالت فعلی: فقط تحلیل و نمایش سیگنال"
)

st.info(
    "هیچ معامله‌ای بدون تأیید صریح شما "
    "باز، بسته یا اصلاح نخواهد شد."
)

st.caption(
    "KORDJAZI AI FUTURES TRADER | Development Version"
)

st.caption(
    "Market data: Binance USD-M Futures API"
)

st.caption(
    "TradingView: Chart display only"
)

st.caption(
    "All signals are analytical estimates, not guaranteed results."
)

