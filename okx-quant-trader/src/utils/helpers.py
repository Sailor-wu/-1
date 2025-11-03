"""
工具函数模块
提供常用的辅助函数
"""
import hashlib
import hmac
import base64
import time
from datetime import datetime
from typing import Union


def get_timestamp() -> str:
    """
    获取UTC时间戳
    
    Returns:
        ISO格式时间戳字符串
    """
    return datetime.utcnow().isoformat(timespec='milliseconds') + 'Z'


def get_unix_timestamp() -> int:
    """
    获取Unix时间戳(秒)
    
    Returns:
        时间戳整数
    """
    return int(time.time())


def calculate_profit(entry_price: float, exit_price: float, quantity: float, 
                     side: str = 'buy') -> float:
    """
    计算交易盈亏
    
    Args:
        entry_price: 开仓价格
        exit_price: 平仓价格
        quantity: 交易数量
        side: 交易方向 buy/sell
        
    Returns:
        盈亏金额
    """
    if side == 'buy':
        profit = (exit_price - entry_price) * quantity
    else:  # sell
        profit = (entry_price - exit_price) * quantity
    
    return profit


def calculate_profit_rate(entry_price: float, exit_price: float, side: str = 'buy') -> float:
    """
    计算收益率
    
    Args:
        entry_price: 开仓价格
        exit_price: 平仓价格
        side: 交易方向
        
    Returns:
        收益率(百分比)
    """
    if entry_price <= 0:
        return 0.0
    
    if side == 'buy':
        rate = (exit_price - entry_price) / entry_price
    else:
        rate = (entry_price - exit_price) / entry_price
    
    return rate * 100


def format_number(number: Union[int, float], decimals: int = 2) -> str:
    """
    格式化数字
    
    Args:
        number: 数字
        decimals: 小数位数
        
    Returns:
        格式化后的字符串
    """
    return f"{number:.{decimals}f}"


def format_percentage(value: float, decimals: int = 2) -> str:
    """
    格式化百分比
    
    Args:
        value: 数值(0.05表示5%)
        decimals: 小数位数
        
    Returns:
        百分比字符串
    """
    return f"{value * 100:.{decimals}f}%"


def round_to_precision(value: float, precision: float) -> float:
    """
    按精度四舍五入
    
    Args:
        value: 原始值
        precision: 精度(如0.01表示保留2位小数)
        
    Returns:
        四舍五入后的值
    """
    if precision <= 0:
        return value
    
    return round(value / precision) * precision


def calculate_grid_prices(lower: float, upper: float, count: int) -> list:
    """
    计算网格价格
    
    Args:
        lower: 价格下限
        upper: 价格上限
        count: 网格数量
        
    Returns:
        网格价格列表
    """
    if count <= 0:
        return []
    
    spacing = (upper - lower) / count
    prices = [lower + i * spacing for i in range(count + 1)]
    
    return [round(p, 4) for p in prices]


def validate_config(config: dict, required_keys: list) -> bool:
    """
    验证配置是否包含必需的键
    
    Args:
        config: 配置字典
        required_keys: 必需键列表
        
    Returns:
        是否验证通过
    """
    for key in required_keys:
        if key not in config:
            print(f"配置缺少必需的键: {key}")
            return False
    
    return True


def safe_float(value, default: float = 0.0) -> float:
    """
    安全转换为浮点数
    
    Args:
        value: 待转换的值
        default: 默认值
        
    Returns:
        浮点数
    """
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def safe_int(value, default: int = 0) -> int:
    """
    安全转换为整数
    
    Args:
        value: 待转换的值
        default: 默认值
        
    Returns:
        整数
    """
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


if __name__ == '__main__':
    # 测试
    print("时间戳:", get_timestamp())
    print("Unix时间戳:", get_unix_timestamp())
    
    # 计算盈亏
    profit = calculate_profit(100, 105, 10, 'buy')
    print(f"盈亏: {profit}")
    
    rate = calculate_profit_rate(100, 105, 'buy')
    print(f"收益率: {rate:.2f}%")
    
    # 网格价格
    grid_prices = calculate_grid_prices(100, 200, 10)
    print(f"网格价格: {grid_prices}")
