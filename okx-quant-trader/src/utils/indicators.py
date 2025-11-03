"""
技术指标计算模块
提供常用的技术分析指标
"""
import pandas as pd
import numpy as np
from typing import Union, Tuple


def calculate_ema(data: Union[pd.Series, list], period: int) -> pd.Series:
    """
    计算指数移动平均线 (Exponential Moving Average)
    
    Args:
        data: 价格序列
        period: 周期
        
    Returns:
        EMA序列
    """
    if isinstance(data, list):
        data = pd.Series(data)
    
    return data.ewm(span=period, adjust=False).mean()


def calculate_sma(data: Union[pd.Series, list], period: int) -> pd.Series:
    """
    计算简单移动平均线 (Simple Moving Average)
    
    Args:
        data: 价格序列
        period: 周期
        
    Returns:
        SMA序列
    """
    if isinstance(data, list):
        data = pd.Series(data)
    
    return data.rolling(window=period).mean()


def calculate_rsi(data: Union[pd.Series, list], period: int = 14) -> pd.Series:
    """
    计算相对强弱指标 (Relative Strength Index)
    
    Args:
        data: 价格序列
        period: 周期,默认14
        
    Returns:
        RSI序列 (0-100)
    """
    if isinstance(data, list):
        data = pd.Series(data)
    
    # 计算价格变化
    delta = data.diff()
    
    # 分离上涨和下跌
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    
    # 计算平均涨跌
    avg_gain = gain.ewm(span=period, adjust=False).mean()
    avg_loss = loss.ewm(span=period, adjust=False).mean()
    
    # 计算RS和RSI
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    
    return rsi


def calculate_macd(data: Union[pd.Series, list], 
                   fast: int = 12, 
                   slow: int = 26, 
                   signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    计算MACD指标 (Moving Average Convergence Divergence)
    
    Args:
        data: 价格序列
        fast: 快线周期,默认12
        slow: 慢线周期,默认26
        signal: 信号线周期,默认9
        
    Returns:
        (MACD线, 信号线, 柱状图)
    """
    if isinstance(data, list):
        data = pd.Series(data)
    
    # 计算快慢EMA
    ema_fast = calculate_ema(data, fast)
    ema_slow = calculate_ema(data, slow)
    
    # MACD线 = 快线 - 慢线
    macd_line = ema_fast - ema_slow
    
    # 信号线 = MACD的EMA
    signal_line = calculate_ema(macd_line, signal)
    
    # 柱状图 = MACD线 - 信号线
    histogram = macd_line - signal_line
    
    return macd_line, signal_line, histogram


def calculate_bollinger_bands(data: Union[pd.Series, list], 
                               period: int = 20, 
                               std_dev: float = 2.0) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    计算布林带 (Bollinger Bands)
    
    Args:
        data: 价格序列
        period: 周期,默认20
        std_dev: 标准差倍数,默认2
        
    Returns:
        (上轨, 中轨, 下轨)
    """
    if isinstance(data, list):
        data = pd.Series(data)
    
    # 中轨 = SMA
    middle_band = calculate_sma(data, period)
    
    # 标准差
    std = data.rolling(window=period).std()
    
    # 上轨 = 中轨 + n倍标准差
    upper_band = middle_band + (std * std_dev)
    
    # 下轨 = 中轨 - n倍标准差
    lower_band = middle_band - (std * std_dev)
    
    return upper_band, middle_band, lower_band


def calculate_atr(high: Union[pd.Series, list], 
                  low: Union[pd.Series, list], 
                  close: Union[pd.Series, list], 
                  period: int = 14) -> pd.Series:
    """
    计算平均真实波幅 (Average True Range)
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        period: 周期,默认14
        
    Returns:
        ATR序列
    """
    if isinstance(high, list):
        high = pd.Series(high)
    if isinstance(low, list):
        low = pd.Series(low)
    if isinstance(close, list):
        close = pd.Series(close)
    
    # 计算真实波幅
    tr1 = high - low
    tr2 = abs(high - close.shift())
    tr3 = abs(low - close.shift())
    
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    
    # 计算ATR
    atr = true_range.ewm(span=period, adjust=False).mean()
    
    return atr


def calculate_stochastic(high: Union[pd.Series, list], 
                         low: Union[pd.Series, list], 
                         close: Union[pd.Series, list], 
                         k_period: int = 14, 
                         d_period: int = 3) -> Tuple[pd.Series, pd.Series]:
    """
    计算随机指标 (Stochastic Oscillator)
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        k_period: K线周期,默认14
        d_period: D线周期,默认3
        
    Returns:
        (K线, D线)
    """
    if isinstance(high, list):
        high = pd.Series(high)
    if isinstance(low, list):
        low = pd.Series(low)
    if isinstance(close, list):
        close = pd.Series(close)
    
    # 计算最高价和最低价
    highest = high.rolling(window=k_period).max()
    lowest = low.rolling(window=k_period).min()
    
    # K线 = (当前价 - 最低价) / (最高价 - 最低价) * 100
    k_line = 100 * (close - lowest) / (highest - lowest)
    
    # D线 = K线的SMA
    d_line = k_line.rolling(window=d_period).mean()
    
    return k_line, d_line


def calculate_obv(close: Union[pd.Series, list], 
                  volume: Union[pd.Series, list]) -> pd.Series:
    """
    计算能量潮 (On-Balance Volume)
    
    Args:
        close: 收盘价序列
        volume: 成交量序列
        
    Returns:
        OBV序列
    """
    if isinstance(close, list):
        close = pd.Series(close)
    if isinstance(volume, list):
        volume = pd.Series(volume)
    
    # 价格变化
    price_change = close.diff()
    
    # OBV方向
    obv_direction = pd.Series(0, index=close.index)
    obv_direction[price_change > 0] = 1
    obv_direction[price_change < 0] = -1
    
    # 计算OBV
    obv = (volume * obv_direction).cumsum()
    
    return obv


def detect_ema_cross(ema_fast: pd.Series, ema_slow: pd.Series) -> str:
    """
    检测EMA交叉信号
    
    Args:
        ema_fast: 快线
        ema_slow: 慢线
        
    Returns:
        'GOLDEN' (金叉), 'DEATH' (死叉), 'NONE' (无信号)
    """
    if len(ema_fast) < 2 or len(ema_slow) < 2:
        return 'NONE'
    
    # 前一根和当前
    prev_fast = ema_fast.iloc[-2]
    curr_fast = ema_fast.iloc[-1]
    prev_slow = ema_slow.iloc[-2]
    curr_slow = ema_slow.iloc[-1]
    
    # 金叉: 快线上穿慢线
    if prev_fast <= prev_slow and curr_fast > curr_slow:
        return 'GOLDEN'
    
    # 死叉: 快线下穿慢线
    elif prev_fast >= prev_slow and curr_fast < curr_slow:
        return 'DEATH'
    
    return 'NONE'


def detect_macd_cross(macd_line: pd.Series, signal_line: pd.Series) -> str:
    """
    检测MACD交叉信号
    
    Args:
        macd_line: MACD线
        signal_line: 信号线
        
    Returns:
        'BUY' (买入), 'SELL' (卖出), 'NONE' (无信号)
    """
    if len(macd_line) < 2 or len(signal_line) < 2:
        return 'NONE'
    
    prev_macd = macd_line.iloc[-2]
    curr_macd = macd_line.iloc[-1]
    prev_signal = signal_line.iloc[-2]
    curr_signal = signal_line.iloc[-1]
    
    # MACD上穿信号线
    if prev_macd <= prev_signal and curr_macd > curr_signal:
        return 'BUY'
    
    # MACD下穿信号线
    elif prev_macd >= prev_signal and curr_macd < curr_signal:
        return 'SELL'
    
    return 'NONE'


def get_rsi_signal(rsi: pd.Series, oversold: float = 30, overbought: float = 70) -> str:
    """
    获取RSI信号
    
    Args:
        rsi: RSI序列
        oversold: 超卖阈值,默认30
        overbought: 超买阈值,默认70
        
    Returns:
        'OVERSOLD' (超卖), 'OVERBOUGHT' (超买), 'NEUTRAL' (中性)
    """
    if len(rsi) == 0:
        return 'NEUTRAL'
    
    current_rsi = rsi.iloc[-1]
    
    if current_rsi < oversold:
        return 'OVERSOLD'
    elif current_rsi > overbought:
        return 'OVERBOUGHT'
    
    return 'NEUTRAL'


if __name__ == '__main__':
    # 测试示例
    prices = [100, 102, 101, 103, 105, 104, 106, 108, 107, 109, 110, 108, 111, 113, 112]
    
    # 计算EMA
    ema12 = calculate_ema(prices, 12)
    print("EMA(12):", ema12.values[-3:])
    
    # 计算RSI
    rsi = calculate_rsi(prices, 14)
    print("RSI(14):", rsi.values[-1])
    
    # 计算MACD
    macd, signal, hist = calculate_macd(prices)
    print("MACD:", macd.values[-1], "Signal:", signal.values[-1])
    
    # 计算布林带
    upper, middle, lower = calculate_bollinger_bands(prices, 10)
    print(f"Bollinger: Upper={upper.values[-1]:.2f}, Middle={middle.values[-1]:.2f}, Lower={lower.values[-1]:.2f}")
