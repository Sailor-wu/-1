"""
基础策略抽象类
所有交易策略的父类
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import logging


class BaseStrategy(ABC):
    """交易策略基类"""
    
    def __init__(self, name: str, okx_client, config: Dict[str, Any]):
        """
        初始化策略
        
        Args:
            name: 策略名称
            okx_client: OKX API客户端
            config: 策略配置
        """
        self.name = name
        self.client = okx_client
        self.config = config
        self.logger = logging.getLogger(f"Strategy.{name}")
        
        # 策略状态
        self.running = False
        self.positions = {}  # 持仓信息
        self.orders = {}  # 订单信息
        
        # 统计数据
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_profit = 0.0
        
        self.logger.info(f"策略 {name} 初始化完成")
    
    @abstractmethod
    def on_ticker(self, ticker_data: Dict):
        """
        行情更新回调
        
        Args:
            ticker_data: 行情数据
        """
        pass
    
    @abstractmethod
    def on_order_book(self, book_data: Dict):
        """
        深度数据更新回调
        
        Args:
            book_data: 深度数据
        """
        pass
    
    @abstractmethod
    def start(self):
        """启动策略"""
        pass
    
    @abstractmethod
    def stop(self):
        """停止策略"""
        pass
    
    def update_position(self, inst_id: str):
        """
        更新持仓信息
        
        Args:
            inst_id: 产品ID
        """
        try:
            response = self.client.get_positions(inst_id=inst_id)
            if response.get('code') == '0':
                positions = response.get('data', [])
                if positions:
                    self.positions[inst_id] = positions[0]
                    self.logger.debug(f"持仓更新: {inst_id} - {self.positions[inst_id]}")
        except Exception as e:
            self.logger.error(f"更新持仓失败: {e}")
    
    def update_balance(self):
        """更新账户余额"""
        try:
            response = self.client.get_account_balance()
            if response.get('code') == '0':
                balance_data = response.get('data', [])
                if balance_data:
                    self.balance = balance_data[0]
                    self.logger.debug(f"余额更新: {self.balance}")
        except Exception as e:
            self.logger.error(f"更新余额失败: {e}")
    
    def get_statistics(self) -> Dict:
        """
        获取策略统计数据
        
        Returns:
            统计信息字典
        """
        win_rate = 0.0
        if self.total_trades > 0:
            win_rate = self.winning_trades / self.total_trades * 100
        
        return {
            'name': self.name,
            'running': self.running,
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.losing_trades,
            'win_rate': f"{win_rate:.2f}%",
            'total_profit': f"{self.total_profit:.2f}",
            'positions': self.positions,
            'active_orders': len(self.orders)
        }
    
    def log_trade(self, inst_id: str, side: str, price: float, size: float, profit: float = 0.0):
        """
        记录交易
        
        Args:
            inst_id: 产品ID
            side: 交易方向
            price: 成交价格
            size: 成交数量
            profit: 盈亏
        """
        self.total_trades += 1
        
        if profit > 0:
            self.winning_trades += 1
        elif profit < 0:
            self.losing_trades += 1
        
        self.total_profit += profit
        
        self.logger.info(
            f"交易记录 - {inst_id} {side} "
            f"价格:{price} 数量:{size} 盈亏:{profit:.4f}"
        )
