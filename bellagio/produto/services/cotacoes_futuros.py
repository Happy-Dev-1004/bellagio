"""
Service para cotações do Coffee C Futures (ICE - ticker KC=F via Yahoo Finance).

Retorna dados OHLCV prontos para TradingView Lightweight Charts, espelhando o
gráfico do Investing.com (Café Contrato C Futuros).

Unidade: USX (cents per pound). Conversão para USD/lb: /100.
Conversão para USD/saca 60kg: * 132.277 / 100.
"""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd
import yfinance as yf
from django.core.cache import cache

logger = logging.getLogger(__name__)

# Contrato específico KCN26 (vencimento Julho/2026, código N na ICE).
# Antes era 'KC=F' (continuous front-month), o que causava divergência com o
# badge "KCN26" do dashboard quando o front-month rolava para outro vencimento.
# IMPORTANTE: atualizar este ticker quando o contrato KCN26 vencer (~Jun/2026).
# Próximos: KCU26 (set/26), KCZ26 (dez/26), KCH27 (mar/27), KCK27 (mai/27), KCN27 (jul/27)...
COFFEE_C_TICKER = 'KCN26.NYB'
DEFAULT_NAME = 'Café Contrato C Futuros'

# Yahoo Finance tem limites por interval:
#   1m     -> 7 dias
#   2m/5m/15m/30m -> 60 dias
#   60m    -> 730 dias
#   1d/1wk/1mo -> sem limite
# O label "5h" não é nativo do Yahoo -> pegamos 60m e resample para 5H.
INTERVAL_CONFIG: dict[str, dict[str, str]] = {
    '1m':  {'yf_interval': '1m',  'default_range': '1d'},
    '5m':  {'yf_interval': '5m',  'default_range': '5d'},
    '15m': {'yf_interval': '15m', 'default_range': '5d'},
    '30m': {'yf_interval': '30m', 'default_range': '1mo'},
    '1h':  {'yf_interval': '60m', 'default_range': '1mo'},
    '5h':  {'yf_interval': '60m', 'default_range': '6mo', 'resample': '5H'},
    '1d':  {'yf_interval': '1d',  'default_range': '1y'},
    '1w':  {'yf_interval': '1wk', 'default_range': '5y'},
    '1mo': {'yf_interval': '1mo', 'default_range': 'max'},
}

# TTL por interval: intraday curto pra parecer real-time, diário/semanal/mensal longo.
CACHE_TTL_SECONDS: dict[str, int] = {
    '1m': 15, '5m': 15, '15m': 15, '30m': 30, '1h': 60, '5h': 300,
    '1d': 3600, '1w': 3600, '1mo': 3600,
}

COLOR_UP = '#26a69a'
COLOR_DOWN = '#ef5350'


def get_ohlcv(interval: str = '15m', range_: str | None = None) -> dict[str, Any]:
    """
    Busca OHLCV do Coffee C Futures e retorna dict pronto pra Lightweight Charts.

    Args:
        interval: um dos keys de INTERVAL_CONFIG ('1m','5m','15m','30m','1h','5h','1d','1w','1mo').
        range_: período yfinance ('1d','5d','1mo','3mo','6mo','1y','5y','max'). Se None, usa o default do interval.
    """
    if interval not in INTERVAL_CONFIG:
        interval = '15m'
    cfg = INTERVAL_CONFIG[interval]
    period = range_ or cfg['default_range']

    cache_key = f'cafe_futuros:{COFFEE_C_TICKER}:{interval}:{period}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    ticker = yf.Ticker(COFFEE_C_TICKER)
    df = ticker.history(period=period, interval=cfg['yf_interval'], auto_adjust=False)
    if df.empty:
        return _empty_response(interval, period, reason='no_data')

    if 'resample' in cfg:
        df = df.resample(cfg['resample']).agg({
            'Open': 'first', 'High': 'max', 'Low': 'min',
            'Close': 'last', 'Volume': 'sum',
        }).dropna(subset=['Open', 'Close'])

    candles, volume = _serialize(df)

    fi = ticker.fast_info
    last_price = _coerce_float(getattr(fi, 'last_price', None)) or candles[-1]['close']
    previous_close = _coerce_float(getattr(fi, 'previous_close', None))
    if previous_close is None:
        previous_close = candles[-2]['close'] if len(candles) >= 2 else last_price

    change = last_price - previous_close
    change_pct = (change / previous_close * 100.0) if previous_close else 0.0

    day_high = _coerce_float(getattr(fi, 'day_high', None))
    day_low = _coerce_float(getattr(fi, 'day_low', None))
    last_session_high, last_session_low = _last_session_extremes(df)
    if day_high is None:
        day_high = last_session_high
    if day_low is None:
        day_low = last_session_low

    performance = _compute_performance(ticker, last_price)

    result = {
        'symbol': COFFEE_C_TICKER,
        'name': DEFAULT_NAME,
        'currency': str(getattr(fi, 'currency', None) or 'USX'),
        'exchange': str(getattr(fi, 'exchange', None) or 'NYB'),
        'timezone': str(getattr(fi, 'timezone', None) or 'America/New_York'),
        'interval': interval,
        'range': period,
        'last_price': round(last_price, 2),
        'previous_close': round(previous_close, 2),
        'change': round(change, 2),
        'change_pct': round(change_pct, 2),
        'day_high': round(day_high, 2) if day_high is not None else None,
        'day_low': round(day_low, 2) if day_low is not None else None,
        'candles': candles,
        'volume': volume,
        'performance': performance,
    }
    cache.set(cache_key, result, CACHE_TTL_SECONDS.get(interval, 60))
    return result


def _serialize(df: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    candles: list[dict] = []
    volume: list[dict] = []
    for idx, row in df.iterrows():
        # Lightweight Charts aceita UNIX seconds (number) ou 'YYYY-MM-DD'.
        # Para intraday usamos timestamp UTC em segundos.
        ts = int(idx.timestamp())
        o = _coerce_float(row.get('Open'))
        h = _coerce_float(row.get('High'))
        low = _coerce_float(row.get('Low'))
        c = _coerce_float(row.get('Close'))
        v = row.get('Volume')
        v = int(v) if pd.notna(v) else 0
        if None in (o, h, low, c):
            continue
        candles.append({'time': ts, 'open': o, 'high': h, 'low': low, 'close': c})
        volume.append({
            'time': ts,
            'value': v,
            'color': COLOR_UP if c >= o else COLOR_DOWN,
        })
    return candles, volume


def _last_session_extremes(df: pd.DataFrame) -> tuple[float | None, float | None]:
    """Máxima e mínima da última sessão (último dia presente no df intraday)."""
    if df.empty or 'High' not in df.columns or 'Low' not in df.columns:
        return None, None
    try:
        last_day = df.index[-1].date()
        mask = df.index.date == last_day
        session = df[mask]
        if session.empty:
            return None, None
        high = _coerce_float(session['High'].max())
        low = _coerce_float(session['Low'].min())
        return high, low
    except Exception:
        return None, None


def _compute_performance(ticker: yf.Ticker, last_price: float) -> dict[str, float | None]:
    try:
        daily = ticker.history(period='max', interval='1d', auto_adjust=False)
    except Exception:
        logger.exception('Falha ao buscar histórico diário do Coffee C')
        return {}
    if daily.empty:
        return {}

    closes = daily['Close'].dropna()
    if closes.empty:
        return {}
    now = closes.index[-1]

    def pct_from(days: int | None = None, years: int | None = None) -> float | None:
        target = now - (pd.DateOffset(years=years) if years else pd.DateOffset(days=days))
        ref_series = closes[closes.index >= target]
        if ref_series.empty:
            return None
        ref = float(ref_series.iloc[0])
        if not ref:
            return None
        return round((last_price - ref) / ref * 100.0, 2)

    first_close = float(closes.iloc[0])
    max_pct = round((last_price - first_close) / first_close * 100.0, 2) if first_close else None

    return {
        '1d': pct_from(days=1),
        '1w': pct_from(days=7),
        '1mo': pct_from(days=30),
        '3mo': pct_from(days=90),
        '6mo': pct_from(days=180),
        '1y': pct_from(years=1),
        '5y': pct_from(years=5),
        'max': max_pct,
    }


def _coerce_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(f):
        return None
    return f


def _empty_response(interval: str, period: str, reason: str) -> dict[str, Any]:
    return {
        'symbol': COFFEE_C_TICKER,
        'name': DEFAULT_NAME,
        'interval': interval,
        'range': period,
        'error': reason,
        'candles': [],
        'volume': [],
        'performance': {},
    }
