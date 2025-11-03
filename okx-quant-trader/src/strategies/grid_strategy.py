"""
网格交易策略
适用于震荡行情的自动化交易策略
"""
import time
from typing import Dict, List, Optional
from .base_strategy import BaseStrategy
import logging


class GridStrategy(BaseStrategy):
    """网格交易策略"""
    
    def __init__(self, name: str, okx_client, config: Dict):
        """
        初始化网格策略
        
        Args:
            name: 策略名称
            okx_client: OKX客户端
            config: 配置参数
                - inst_id: 交易对
                - grid_count: 网格数量
                - price_upper: 价格上限
                - price_lower: 价格下限
                - total_investment: 总投资金额
                - min_profit_rate: 最小盈利率
        """
        super().__init__(name, okx_client, config)
        
        # 网格参数
        self.inst_id = config['inst_id']
        self.grid_count = config['grid_count']
        self.price_upper = float(config['price_upper'])
        self.price_lower = float(config['price_lower'])
        self.total_investment = float(config['total_investment'])
        self.min_profit_rate = float(config.get('min_profit_rate', 0.01))
        
        # 计算网格间距
        self.grid_spacing = (self.price_upper - self.price_lower) / self.grid_count
        
        # 每格投资金额
        self.investment_per_grid = self.total_investment / self.grid_count
        
        # 生成网格价格
        self.grid_prices = self._generate_grid_prices()
        
        # 网格订单状态
        self.grid_orders = {}  # {price: {'buy_order_id': xxx, 'sell_order_id': xxx, 'filled': False}}
        
        # 当前市场价格
        self.current_price = 0.0
        
        self.logger.info(f"网格策略初始化 - {self.inst_id}")
        self.logger.info(f"价格区间: [{self.price_lower}, {self.price_upper}]")
        self.logger.info(f"网格数量: {self.grid_count}, 网格间距: {self.grid_spacing:.4f}")
        self.logger.info(f"总投资: {self.total_investment}, 每格投资: {self.investment_per_grid:.2f}")
    
    def _generate_grid_prices(self) -> List[float]:
        """
        生成网格价格列表
        
        Returns:
            网格价格列表
        """
        prices = []
        for i in range(self.grid_count + 1):
            price = self.price_lower + i * self.grid_spacing
            prices.append(round(price, 4))
        return prices
    
    def _calculate_quantity(self, price: float) -> float:
        """
        计算每格的交易数量
        
        Args:
            price: 网格价格
            
        Returns:
            交易数量
        """
        quantity = self.investment_per_grid / price
        return round(quantity, 2)  # 保留2位小数
    
    def _place_grid_orders(self):
        """批量下网格订单"""
        self.logger.info("开始下网格订单...")
        
        for i, price in enumerate(self.grid_prices):
            if price == self.grid_prices[-1]:  # 跳过最高价格
                continue
            
            try:
                quantity = self._calculate_quantity(price)
                
                # 下买单(在网格价格处)
                buy_response = self.client.place_limit_order(
                    inst_id=self.inst_id,
                    side='buy',
                    price=str(price),
                    size=str(quantity)
                )
                
                if buy_response.get('code') == '0':
                    buy_order_id = buy_response['data'][0]['ordId']
                    
                    # 计算卖出价格(上一个网格价格)
                    sell_price = self.grid_prices[i + 1]
                    
                    # 初始化网格订单记录
                    self.grid_orders[price] = {
                        'buy_order_id': buy_order_id,
                        'sell_order_id': None,
                        'sell_price': sell_price,
                        'quantity': quantity,
                        'filled': False
                    }
                    
                    self.logger.info(f"买单已下 - 价格:{price} 数量:{quantity} ID:{buy_order_id}")
                else:
                    self.logger.error(f"下买单失败: {buy_response.get('msg')}")
                
                time.sleep(0.2)  # 避免触发频率限制
                
            except Exception as e:
                self.logger.error(f"下单异常 - 价格:{price} 错误:{e}")
    
    def _check_and_update_orders(self):
        """检查并更新订单状态"""
        for price, order_info in list(self.grid_orders.items()):
            try:
                # 检查买单状态
                if order_info['buy_order_id'] and not order_info['filled']:
                    buy_order = self.client.get_order(
                        inst_id=self.inst_id,
                        ord_id=order_info['buy_order_id']
                    )
                    
                    if buy_order.get('code') == '0':
                        order_data = buy_order['data'][0]
                        state = order_data['state']
                        
                        # 买单已成交
                        if state == 'filled':
                            self.logger.info(f"买单成交 - 价格:{price}")
                            order_info['filled'] = True
                            
                            # 立即下对应的卖单
                            sell_price = order_info['sell_price']
                            quantity = order_info['quantity']
                            
                            sell_response = self.client.place_limit_order(
                                inst_id=self.inst_id,
                                side='sell',
                                price=str(sell_price),
                                size=str(quantity)
                            )
                            
                            if sell_response.get('code') == '0':
                                sell_order_id = sell_response['data'][0]['ordId']
                                order_info['sell_order_id'] = sell_order_id
                                self.logger.info(f"卖单已下 - 价格:{sell_price} ID:{sell_order_id}")
                                
                                # 记录盈利
                                profit = (sell_price - price) * quantity
                                self.log_trade(self.inst_id, 'buy', price, quantity)
                
                # 检查卖单状态
                if order_info['sell_order_id']:
                    sell_order = self.client.get_order(
                        inst_id=self.inst_id,
                        ord_id=order_info['sell_order_id']
                    )
                    
                    if sell_order.get('code') == '0':
                        order_data = sell_order['data'][0]
                        state = order_data['state']
                        
                        # 卖单已成交
                        if state == 'filled':
                            sell_price = order_info['sell_price']
                            quantity = order_info['quantity']
                            
                            self.logger.info(f"卖单成交 - 价格:{sell_price}")
                            
                            # 计算利润
                            profit = (sell_price - price) * quantity
                            self.log_trade(self.inst_id, 'sell', sell_price, quantity, profit)
                            
                            # 重新下买单
                            buy_response = self.client.place_limit_order(
                                inst_id=self.inst_id,
                                side='buy',
                                price=str(price),
                                size=str(quantity)
                            )
                            
                            if buy_response.get('code') == '0':
                                new_buy_order_id = buy_response['data'][0]['ordId']
                                order_info['buy_order_id'] = new_buy_order_id
                                order_info['sell_order_id'] = None
                                order_info['filled'] = False
                                self.logger.info(f"新买单已下 - 价格:{price} ID:{new_buy_order_id}")
                
            except Exception as e:
                self.logger.error(f"检查订单异常 - 价格:{price} 错误:{e}")
            
            time.sleep(0.1)
    
    def on_ticker(self, ticker_data: Dict):
        """
        行情更新回调
        
        Args:
            ticker_data: 行情数据
        """
        if ticker_data:
            ticker = ticker_data[0]
            self.current_price = float(ticker.get('last', 0))
            
            # 检查价格是否超出网格范围
            if self.current_price > self.price_upper:
                self.logger.warning(f"价格超出上限 - 当前:{self.current_price} 上限:{self.price_upper}")
            elif self.current_price < self.price_lower:
                self.logger.warning(f"价格超出下限 - 当前:{self.current_price} 下限:{self.price_lower}")
    
    def on_order_book(self, book_data: Dict):
        """
        深度数据更新回调
        
        Args:
            book_data: 深度数据
        """
        # 网格策略通常不需要处理深度数据
        pass
    
    def start(self):
        """启动策略"""
        if self.running:
            self.logger.warning("策略已在运行中")
            return
        
        self.running = True
        self.logger.info(f"启动网格策略 - {self.inst_id}")
        
        # 下网格订单
        self._place_grid_orders()
        
        # 启动订单监控循环
        import threading
        monitor_thread = threading.Thread(target=self._monitor_loop)
        monitor_thread.daemon = True
        monitor_thread.start()
    
    def _monitor_loop(self):
        """订单监控循环"""
        self.logger.info("订单监控已启动")
        
        while self.running:
            try:
                self._check_and_update_orders()
                time.sleep(5)  # 每5秒检查一次
            except Exception as e:
                self.logger.error(f"监控循环异常: {e}")
                time.sleep(10)
    
    def stop(self):
        """停止策略"""
        if not self.running:
            self.logger.warning("策略未运行")
            return
        
        self.running = False
        self.logger.info(f"停止网格策略 - {self.inst_id}")
        
        # 撤销所有订单
        self.logger.info("撤销所有网格订单...")
        count = self.client.cancel_all_orders(self.inst_id)
        self.logger.info(f"已撤销 {count} 个订单")
        
        # 清空订单记录
        self.grid_orders.clear()
        
        # 输出统计信息
        stats = self.get_statistics()
        self.logger.info(f"策略统计: {stats}")
    
    def get_grid_status(self) -> Dict:
        """
        获取网格状态
        
        Returns:
            网格状态信息
        """
        active_grids = sum(1 for order in self.grid_orders.values() if order['buy_order_id'])
        filled_grids = sum(1 for order in self.grid_orders.values() if order['filled'])
        
        return {
            'inst_id': self.inst_id,
            'current_price': self.current_price,
            'price_range': f"[{self.price_lower}, {self.price_upper}]",
            'total_grids': self.grid_count,
            'active_grids': active_grids,
            'filled_grids': filled_grids,
            'grid_spacing': self.grid_spacing,
            'total_investment': self.total_investment,
            'total_profit': self.total_profit
        }


if __name__ == '__main__':
    print("网格交易策略模块")
    print("用法: from strategies.grid_strategy import GridStrategy")
