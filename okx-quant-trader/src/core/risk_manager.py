"""
风险管理模块
负责仓位管理、止损止盈、风险检查
"""
import logging
from typing import Dict, Optional
from datetime import datetime, timedelta


class RiskManager:
    """风险管理器"""
    
    def __init__(self, config: Dict):
        """
        初始化风险管理器
        
        Args:
            config: 风险配置
                - max_position_size: 最大持仓金额
                - max_daily_loss: 最大日损失率
                - max_drawdown: 最大回撤率
                - stop_loss_rate: 止损比例
                - take_profit_rate: 止盈比例
        """
        self.config = config
        self.logger = logging.getLogger("RiskManager")
        
        # 风险参数
        self.max_position_size = float(config.get('max_position_size', 10000))
        self.max_daily_loss = float(config.get('max_daily_loss', 0.05))  # 5%
        self.max_drawdown = float(config.get('max_drawdown', 0.10))  # 10%
        self.stop_loss_rate = float(config.get('stop_loss_rate', 0.03))  # 3%
        self.take_profit_rate = float(config.get('take_profit_rate', 0.05))  # 5%
        
        # 交易统计
        self.daily_pnl = 0.0  # 当日盈亏
        self.total_pnl = 0.0  # 总盈亏
        self.peak_balance = 0.0  # 峰值余额
        self.current_balance = 0.0  # 当前余额
        
        # 仓位信息
        self.positions = {}  # {inst_id: position_info}
        
        # 时间追踪
        self.current_date = datetime.now().date()
        
        self.logger.info("风险管理器初始化完成")
        self.logger.info(f"最大持仓: {self.max_position_size}")
        self.logger.info(f"最大日损失: {self.max_daily_loss*100}%")
        self.logger.info(f"最大回撤: {self.max_drawdown*100}%")
    
    def update_balance(self, balance: float):
        """
        更新账户余额
        
        Args:
            balance: 当前账户余额
        """
        self.current_balance = balance
        
        # 更新峰值余额
        if balance > self.peak_balance:
            self.peak_balance = balance
        
        # 检查日期变更
        today = datetime.now().date()
        if today != self.current_date:
            self.logger.info(f"日期变更 - 昨日盈亏: {self.daily_pnl:.2f}")
            self.daily_pnl = 0.0
            self.current_date = today
    
    def update_position(self, inst_id: str, position_data: Dict):
        """
        更新持仓信息
        
        Args:
            inst_id: 产品ID
            position_data: 持仓数据
        """
        self.positions[inst_id] = {
            'size': float(position_data.get('pos', 0)),
            'avg_price': float(position_data.get('avgPx', 0)),
            'upl': float(position_data.get('upl', 0)),  # 未实现盈亏
            'uplRatio': float(position_data.get('uplRatio', 0)),  # 未实现盈亏比例
            'notional': float(position_data.get('notionalUsd', 0))  # 持仓名义价值
        }
    
    def record_trade(self, pnl: float):
        """
        记录交易盈亏
        
        Args:
            pnl: 盈亏金额
        """
        self.daily_pnl += pnl
        self.total_pnl += pnl
        
        self.logger.info(f"交易盈亏: {pnl:.2f} | 日盈亏: {self.daily_pnl:.2f} | 总盈亏: {self.total_pnl:.2f}")
    
    def check_position_size(self, inst_id: str, size: float, price: float) -> bool:
        """
        检查仓位大小是否符合风险要求
        
        Args:
            inst_id: 产品ID
            size: 交易数量
            price: 交易价格
            
        Returns:
            是否允许开仓
        """
        position_value = size * price
        
        if position_value > self.max_position_size:
            self.logger.warning(
                f"仓位超限 - {inst_id} "
                f"目标仓位:{position_value:.2f} 限额:{self.max_position_size}"
            )
            return False
        
        return True
    
    def check_daily_loss(self) -> bool:
        """
        检查日损失是否超限
        
        Returns:
            是否允许继续交易
        """
        if self.current_balance <= 0:
            return True
        
        daily_loss_rate = abs(self.daily_pnl) / self.current_balance
        
        if self.daily_pnl < 0 and daily_loss_rate > self.max_daily_loss:
            self.logger.error(
                f"日损失超限 - "
                f"当日亏损:{self.daily_pnl:.2f} "
                f"亏损率:{daily_loss_rate*100:.2f}% "
                f"限额:{self.max_daily_loss*100}%"
            )
            return False
        
        return True
    
    def check_drawdown(self) -> bool:
        """
        检查回撤是否超限
        
        Returns:
            是否允许继续交易
        """
        if self.peak_balance <= 0:
            return True
        
        drawdown = (self.peak_balance - self.current_balance) / self.peak_balance
        
        if drawdown > self.max_drawdown:
            self.logger.error(
                f"回撤超限 - "
                f"峰值余额:{self.peak_balance:.2f} "
                f"当前余额:{self.current_balance:.2f} "
                f"回撤率:{drawdown*100:.2f}% "
                f"限额:{self.max_drawdown*100}%"
            )
            return False
        
        return True
    
    def check_stop_loss(self, inst_id: str, current_price: float) -> bool:
        """
        检查是否触发止损
        
        Args:
            inst_id: 产品ID
            current_price: 当前价格
            
        Returns:
            是否需要止损
        """
        if inst_id not in self.positions:
            return False
        
        position = self.positions[inst_id]
        avg_price = position['avg_price']
        
        if avg_price <= 0:
            return False
        
        # 计算亏损比例
        loss_rate = (current_price - avg_price) / avg_price
        
        # 做多仓位止损
        if position['size'] > 0 and loss_rate < -self.stop_loss_rate:
            self.logger.warning(
                f"触发止损 - {inst_id} "
                f"开仓价:{avg_price} 当前价:{current_price} "
                f"亏损率:{loss_rate*100:.2f}%"
            )
            return True
        
        # 做空仓位止损
        if position['size'] < 0 and loss_rate > self.stop_loss_rate:
            self.logger.warning(
                f"触发止损 - {inst_id} "
                f"开仓价:{avg_price} 当前价:{current_price} "
                f"亏损率:{loss_rate*100:.2f}%"
            )
            return True
        
        return False
    
    def check_take_profit(self, inst_id: str, current_price: float) -> bool:
        """
        检查是否触发止盈
        
        Args:
            inst_id: 产品ID
            current_price: 当前价格
            
        Returns:
            是否需要止盈
        """
        if inst_id not in self.positions:
            return False
        
        position = self.positions[inst_id]
        avg_price = position['avg_price']
        
        if avg_price <= 0:
            return False
        
        # 计算盈利比例
        profit_rate = (current_price - avg_price) / avg_price
        
        # 做多仓位止盈
        if position['size'] > 0 and profit_rate > self.take_profit_rate:
            self.logger.info(
                f"触发止盈 - {inst_id} "
                f"开仓价:{avg_price} 当前价:{current_price} "
                f"盈利率:{profit_rate*100:.2f}%"
            )
            return True
        
        # 做空仓位止盈
        if position['size'] < 0 and profit_rate < -self.take_profit_rate:
            self.logger.info(
                f"触发止盈 - {inst_id} "
                f"开仓价:{avg_price} 当前价:{current_price} "
                f"盈利率:{profit_rate*100:.2f}%"
            )
            return True
        
        return False
    
    def can_trade(self) -> bool:
        """
        检查是否允许交易
        
        Returns:
            是否允许交易
        """
        # 检查日损失
        if not self.check_daily_loss():
            return False
        
        # 检查回撤
        if not self.check_drawdown():
            return False
        
        return True
    
    def get_risk_report(self) -> Dict:
        """
        获取风险报告
        
        Returns:
            风险报告字典
        """
        drawdown = 0.0
        if self.peak_balance > 0:
            drawdown = (self.peak_balance - self.current_balance) / self.peak_balance
        
        daily_loss_rate = 0.0
        if self.current_balance > 0:
            daily_loss_rate = abs(self.daily_pnl) / self.current_balance if self.daily_pnl < 0 else 0
        
        total_position_value = sum(pos['notional'] for pos in self.positions.values())
        
        return {
            'current_balance': f"{self.current_balance:.2f}",
            'peak_balance': f"{self.peak_balance:.2f}",
            'daily_pnl': f"{self.daily_pnl:.2f}",
            'total_pnl': f"{self.total_pnl:.2f}",
            'drawdown': f"{drawdown*100:.2f}%",
            'daily_loss_rate': f"{daily_loss_rate*100:.2f}%",
            'total_position_value': f"{total_position_value:.2f}",
            'can_trade': self.can_trade(),
            'positions_count': len(self.positions)
        }


if __name__ == '__main__':
    # 测试
    config = {
        'max_position_size': 10000,
        'max_daily_loss': 0.05,
        'max_drawdown': 0.10,
        'stop_loss_rate': 0.03,
        'take_profit_rate': 0.05
    }
    
    risk_manager = RiskManager(config)
    risk_manager.update_balance(10000)
    
    print("风险报告:")
    print(risk_manager.get_risk_report())
