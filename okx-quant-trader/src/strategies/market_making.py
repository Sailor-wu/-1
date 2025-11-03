"""
做市策略
在买一卖一附近挂单,赚取买卖价差
"""
import time
from typing import Dict, List
from .base_strategy import BaseStrategy


class MarketMakingStrategy(BaseStrategy):
    """做市策略"""
    
    def __init__(self, name: str, okx_client, config: Dict):
        """
        初始化做市策略
        
        Args:
            name: 策略名称
            okx_client: OKX客户端
            config: 配置参数
                - inst_id: 交易对
                - spread_ratio: 价差比例,默认0.002 (0.2%)
                - order_amount: 单笔订单金额(USDT),默认100
                - max_position: 最大持仓(币数),默认1000
                - update_interval: 更新间隔(秒),默认5
        """
        super().__init__(name, okx_client, config)
        
        # 策略参数
        self.inst_id = config['inst_id']
        self.spread_ratio = config.get('spread_ratio', 0.002)
        self.order_amount = config.get('order_amount', 100)
        self.max_position = config.get('max_position', 1000)
        self.update_interval = config.get('update_interval', 5)
        
        # 订单管理
        self.active_orders = {
            'buy': [],   # 买单列表
            'sell': []   # 卖单列表
        }
        
        # 持仓统计
        self.total_position = 0.0
        
        self.logger.info(f"做市策略初始化 - {self.inst_id}")
        self.logger.info(f"价差:{self.spread_ratio*100}%, 单笔:{self.order_amount} USDT")
    
    def _get_order_book(self) -> Dict:
        """获取深度数据"""
        try:
            response = self.client.get_order_book(self.inst_id, depth=5)
            if response.get('code') == '0':
                return response['data'][0]
            else:
                self.logger.error(f"获取深度失败: {response.get('msg')}")
                return {}
        except Exception as e:
            self.logger.error(f"获取深度异常: {e}")
            return {}
    
    def _cancel_all_orders(self):
        """撤销所有活跃订单"""
        for side in ['buy', 'sell']:
            for order_id in self.active_orders[side]:
                try:
                    self.client.cancel_order(self.inst_id, order_id)
                    self.logger.debug(f"撤单: {order_id}")
                except Exception as e:
                    self.logger.error(f"撤单失败: {e}")
            
            self.active_orders[side].clear()
    
    def _place_maker_orders(self):
        """下做市订单"""
        # 获取深度数据
        order_book = self._get_order_book()
        if not order_book:
            return
        
        bids = order_book.get('bids', [])
        asks = order_book.get('asks', [])
        
        if not bids or not asks:
            self.logger.warning("深度数据为空")
            return
        
        # 最优买一卖一
        best_bid = float(bids[0][0])
        best_ask = float(asks[0][0])
        mid_price = (best_bid + best_ask) / 2
        
        # 计算挂单价格
        my_bid_price = round(mid_price * (1 - self.spread_ratio / 2), 4)
        my_ask_price = round(mid_price * (1 + self.spread_ratio / 2), 4)
        
        # 计算挂单数量
        bid_size = round(self.order_amount / my_bid_price, 2)
        ask_size = round(self.order_amount / my_ask_price, 2)
        
        # 检查持仓限制
        if self.total_position >= self.max_position:
            self.logger.warning(f"持仓达到上限: {self.total_position}")
            # 只挂卖单
            ask_size = min(ask_size, self.total_position)
            bid_size = 0
        
        # 下买单
        if bid_size > 0:
            try:
                buy_response = self.client.place_limit_order(
                    inst_id=self.inst_id,
                    side='buy',
                    price=str(my_bid_price),
                    size=str(bid_size)
                )
                
                if buy_response.get('code') == '0':
                    order_id = buy_response['data'][0]['ordId']
                    self.active_orders['buy'].append(order_id)
                    self.logger.debug(f"买单: 价格{my_bid_price} 数量{bid_size}")
            except Exception as e:
                self.logger.error(f"下买单失败: {e}")
        
        # 下卖单
        if ask_size > 0:
            try:
                sell_response = self.client.place_limit_order(
                    inst_id=self.inst_id,
                    side='sell',
                    price=str(my_ask_price),
                    size=str(ask_size)
                )
                
                if sell_response.get('code') == '0':
                    order_id = sell_response['data'][0]['ordId']
                    self.active_orders['sell'].append(order_id)
                    self.logger.debug(f"卖单: 价格{my_ask_price} 数量{ask_size}")
            except Exception as e:
                self.logger.error(f"下卖单失败: {e}")
        
        self.logger.info(
            f"做市更新 - 买:{my_bid_price}×{bid_size}, "
            f"卖:{my_ask_price}×{ask_size}, "
            f"价差:{(my_ask_price-my_bid_price)/mid_price*100:.3f}%"
        )
    
    def _update_position(self):
        """更新持仓"""
        try:
            # 获取账户余额
            balance_response = self.client.get_account_balance()
            if balance_response.get('code') != '0':
                return
            
            coin = self.inst_id.split('-')[0]  # SOL或XRP
            balance_data = balance_response['data'][0]['details']
            
            for detail in balance_data:
                if detail['ccy'] == coin:
                    self.total_position = float(detail['availBal'])
                    self.logger.debug(f"当前持仓: {self.total_position} {coin}")
                    break
        
        except Exception as e:
            self.logger.error(f"更新持仓异常: {e}")
    
    def on_ticker(self, ticker_data: Dict):
        """行情更新回调"""
        pass
    
    def on_order_book(self, book_data: Dict):
        """深度数据回调"""
        pass
    
    def start(self):
        """启动策略"""
        if self.running:
            self.logger.warning("策略已在运行")
            return
        
        self.running = True
        self.logger.info(f"启动做市策略 - {self.inst_id}")
        
        # 启动做市循环
        import threading
        maker_thread = threading.Thread(target=self._maker_loop)
        maker_thread.daemon = True
        maker_thread.start()
    
    def _maker_loop(self):
        """做市主循环"""
        self.logger.info("做市循环已启动")
        
        while self.running:
            try:
                # 1. 更新持仓
                self._update_position()
                
                # 2. 撤销旧订单
                self._cancel_all_orders()
                
                # 3. 下新订单
                self._place_maker_orders()
                
                # 4. 等待
                time.sleep(self.update_interval)
            
            except Exception as e:
                self.logger.error(f"做市循环异常: {e}")
                time.sleep(10)
    
    def stop(self):
        """停止策略"""
        if not self.running:
            return
        
        self.running = False
        self.logger.info(f"停止做市策略 - {self.inst_id}")
        
        # 撤销所有订单
        self._cancel_all_orders()
        
        # 输出统计
        stats = self.get_statistics()
        self.logger.info(f"策略统计: {stats}")


if __name__ == '__main__':
    print("做市策略模块")
    print("在买一卖一附近挂单,赚取买卖价差")
