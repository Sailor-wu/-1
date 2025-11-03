"""
趋势跟踪策略
基于EMA交叉和RSI的趋势追踪策略
"""
import pandas as pd
import time
from typing import Dict
from .base_strategy import BaseStrategy
from ..utils.indicators import (
    calculate_ema, calculate_rsi, calculate_macd,
    detect_ema_cross, get_rsi_signal
)


class TrendFollowingStrategy(BaseStrategy):
    """趋势跟踪策略"""
    
    def __init__(self, name: str, okx_client, config: Dict):
        """
        初始化趋势策略
        
        Args:
            name: 策略名称
            okx_client: OKX客户端
            config: 配置参数
                - inst_id: 交易对
                - timeframe: K线周期 (1H/4H/1D)
                - ema_fast: 快速EMA周期,默认12
                - ema_slow: 慢速EMA周期,默认26
                - rsi_period: RSI周期,默认14
                - rsi_oversold: RSI超卖阈值,默认30
                - rsi_overbought: RSI超买阈值,默认70
                - position_size: 仓位比例,默认0.3 (30%)
                - stop_loss_pct: 止损百分比,默认0.02 (2%)
                - take_profit_pct: 止盈百分比,默认0.05 (5%)
                - volume_confirm: 是否需要成交量确认,默认True
        """
        super().__init__(name, okx_client, config)
        
        # 策略参数
        self.inst_id = config['inst_id']
        self.timeframe = config.get('timeframe', '1H')
        self.ema_fast = config.get('ema_fast', 12)
        self.ema_slow = config.get('ema_slow', 26)
        self.rsi_period = config.get('rsi_period', 14)
        self.rsi_oversold = config.get('rsi_oversold', 30)
        self.rsi_overbought = config.get('rsi_overbought', 70)
        self.position_size = config.get('position_size', 0.3)
        self.stop_loss_pct = config.get('stop_loss_pct', 0.02)
        self.take_profit_pct = config.get('take_profit_pct', 0.05)
        self.volume_confirm = config.get('volume_confirm', True)
        
        # 数据存储
        self.kline_data = pd.DataFrame()
        self.current_signal = 'HOLD'
        self.entry_price = 0.0
        self.position_amount = 0.0
        
        # 检查间隔(秒)
        self.check_interval = self._get_interval_seconds()
        
        self.logger.info(f"趋势策略初始化 - {self.inst_id}")
        self.logger.info(f"参数: EMA({self.ema_fast},{self.ema_slow}), RSI({self.rsi_period})")
        self.logger.info(f"仓位: {self.position_size*100}%, 止损: {self.stop_loss_pct*100}%, 止盈: {self.take_profit_pct*100}%")
    
    def _get_interval_seconds(self) -> int:
        """根据时间周期获取检查间隔"""
        intervals = {
            '1m': 60,
            '5m': 300,
            '15m': 900,
            '1H': 3600,
            '4H': 14400,
            '1D': 86400
        }
        return intervals.get(self.timeframe, 3600)
    
    def _fetch_kline_data(self, limit: int = 100):
        """
        获取K线数据
        
        Args:
            limit: 获取数量
        """
        try:
            response = self.client.get_candles(
                inst_id=self.inst_id,
                bar=self.timeframe,
                limit=limit
            )
            
            if response.get('code') == '0':
                data = response['data']
                
                # OKX返回格式: [timestamp, open, high, low, close, volume, ...]
                df = pd.DataFrame(data, columns=[
                    'timestamp', 'open', 'high', 'low', 'close', 
                    'volume', 'volume_currency', 'volume_currency_quote', 'confirm'
                ])
                
                # 转换数据类型
                df['timestamp'] = pd.to_datetime(df['timestamp'].astype(int), unit='ms')
                for col in ['open', 'high', 'low', 'close', 'volume']:
                    df[col] = df[col].astype(float)
                
                # 按时间排序
                df = df.sort_values('timestamp').reset_index(drop=True)
                
                self.kline_data = df
                self.logger.debug(f"获取K线数据: {len(df)}条")
            else:
                self.logger.error(f"获取K线失败: {response.get('msg')}")
        
        except Exception as e:
            self.logger.error(f"获取K线异常: {e}")
    
    def _calculate_indicators(self):
        """计算技术指标"""
        if len(self.kline_data) < max(self.ema_slow, self.rsi_period):
            self.logger.warning("K线数据不足,无法计算指标")
            return
        
        # 计算EMA
        self.kline_data['ema_fast'] = calculate_ema(self.kline_data['close'], self.ema_fast)
        self.kline_data['ema_slow'] = calculate_ema(self.kline_data['close'], self.ema_slow)
        
        # 计算RSI
        self.kline_data['rsi'] = calculate_rsi(self.kline_data['close'], self.rsi_period)
        
        # 计算成交量均值
        self.kline_data['volume_ma'] = self.kline_data['volume'].rolling(window=20).mean()
        
        self.logger.debug("技术指标计算完成")
    
    def _generate_signal(self) -> str:
        """
        生成交易信号
        
        Returns:
            'BUY', 'SELL', 'HOLD'
        """
        if len(self.kline_data) < 2:
            return 'HOLD'
        
        # 获取最新两根K线
        current = self.kline_data.iloc[-1]
        previous = self.kline_data.iloc[-2]
        
        # 检测EMA交叉
        ema_cross = detect_ema_cross(
            self.kline_data['ema_fast'], 
            self.kline_data['ema_slow']
        )
        
        # 获取RSI状态
        rsi_signal = get_rsi_signal(
            self.kline_data['rsi'], 
            self.rsi_oversold, 
            self.rsi_overbought
        )
        
        # 成交量确认
        volume_confirmed = True
        if self.volume_confirm:
            volume_confirmed = current['volume'] > current['volume_ma'] * 1.2
        
        # 做多信号: 金叉 + RSI非超买 + 成交量放大
        if (ema_cross == 'GOLDEN' and 
            rsi_signal != 'OVERBOUGHT' and 
            volume_confirmed):
            self.logger.info(
                f"买入信号 - EMA金叉, "
                f"RSI:{current['rsi']:.2f}, "
                f"成交量:{current['volume']:.0f}"
            )
            return 'BUY'
        
        # 做空信号: 死叉 或 RSI超买
        elif ema_cross == 'DEATH' or rsi_signal == 'OVERBOUGHT':
            self.logger.info(
                f"卖出信号 - EMA:{ema_cross}, "
                f"RSI:{current['rsi']:.2f}"
            )
            return 'SELL'
        
        return 'HOLD'
    
    def _execute_buy(self):
        """执行买入"""
        try:
            # 获取账户余额
            balance_response = self.client.get_account_balance()
            if balance_response.get('code') != '0':
                self.logger.error("获取余额失败")
                return
            
            balance_data = balance_response['data'][0]['details']
            usdt_balance = 0.0
            
            for detail in balance_data:
                if detail['ccy'] == 'USDT':
                    usdt_balance = float(detail['availBal'])
                    break
            
            # 计算买入金额
            buy_amount_usdt = usdt_balance * self.position_size
            
            if buy_amount_usdt < 10:  # 最小交易额
                self.logger.warning(f"余额不足: {usdt_balance} USDT")
                return
            
            # 获取当前价格
            ticker = self.client.get_ticker(self.inst_id)
            if ticker.get('code') != '0':
                return
            
            current_price = float(ticker['data'][0]['last'])
            buy_size = buy_amount_usdt / current_price
            
            # 下市价单
            order_response = self.client.place_market_order(
                inst_id=self.inst_id,
                side='buy',
                size=str(round(buy_size, 2))
            )
            
            if order_response.get('code') == '0':
                self.entry_price = current_price
                self.position_amount = buy_size
                self.logger.info(
                    f"买入成功 - 价格:{current_price:.4f}, "
                    f"数量:{buy_size:.2f}, "
                    f"金额:{buy_amount_usdt:.2f} USDT"
                )
                self.log_trade(self.inst_id, 'buy', current_price, buy_size)
            else:
                self.logger.error(f"买入失败: {order_response.get('msg')}")
        
        except Exception as e:
            self.logger.error(f"执行买入异常: {e}")
    
    def _execute_sell(self):
        """执行卖出"""
        if self.position_amount <= 0:
            self.logger.debug("无持仓,跳过卖出")
            return
        
        try:
            # 获取当前价格
            ticker = self.client.get_ticker(self.inst_id)
            if ticker.get('code') != '0':
                return
            
            current_price = float(ticker['data'][0]['last'])
            
            # 计算盈亏
            profit_pct = (current_price - self.entry_price) / self.entry_price
            profit_amount = (current_price - self.entry_price) * self.position_amount
            
            # 下市价单卖出
            order_response = self.client.place_market_order(
                inst_id=self.inst_id,
                side='sell',
                size=str(round(self.position_amount, 2))
            )
            
            if order_response.get('code') == '0':
                self.logger.info(
                    f"卖出成功 - 价格:{current_price:.4f}, "
                    f"数量:{self.position_amount:.2f}, "
                    f"盈亏:{profit_pct*100:.2f}% ({profit_amount:.2f} USDT)"
                )
                self.log_trade(self.inst_id, 'sell', current_price, self.position_amount, profit_amount)
                
                # 清空持仓
                self.entry_price = 0.0
                self.position_amount = 0.0
            else:
                self.logger.error(f"卖出失败: {order_response.get('msg')}")
        
        except Exception as e:
            self.logger.error(f"执行卖出异常: {e}")
    
    def _check_stop_loss_take_profit(self):
        """检查止损止盈"""
        if self.position_amount <= 0:
            return
        
        try:
            ticker = self.client.get_ticker(self.inst_id)
            if ticker.get('code') != '0':
                return
            
            current_price = float(ticker['data'][0]['last'])
            profit_pct = (current_price - self.entry_price) / self.entry_price
            
            # 止损
            if profit_pct <= -self.stop_loss_pct:
                self.logger.warning(f"触发止损 - 亏损:{profit_pct*100:.2f}%")
                self._execute_sell()
            
            # 止盈
            elif profit_pct >= self.take_profit_pct:
                self.logger.info(f"触发止盈 - 盈利:{profit_pct*100:.2f}%")
                self._execute_sell()
        
        except Exception as e:
            self.logger.error(f"检查止损止盈异常: {e}")
    
    def on_ticker(self, ticker_data: Dict):
        """行情更新回调"""
        if ticker_data:
            ticker = ticker_data[0]
            current_price = float(ticker.get('last', 0))
            self.logger.debug(f"{self.inst_id} 当前价格: {current_price}")
    
    def on_order_book(self, book_data: Dict):
        """深度数据回调"""
        pass
    
    def start(self):
        """启动策略"""
        if self.running:
            self.logger.warning("策略已在运行")
            return
        
        self.running = True
        self.logger.info(f"启动趋势策略 - {self.inst_id}")
        
        # 启动策略循环
        import threading
        strategy_thread = threading.Thread(target=self._strategy_loop)
        strategy_thread.daemon = True
        strategy_thread.start()
    
    def _strategy_loop(self):
        """策略主循环"""
        self.logger.info("趋势策略循环已启动")
        
        while self.running:
            try:
                # 1. 获取K线数据
                self._fetch_kline_data(100)
                
                # 2. 计算技术指标
                self._calculate_indicators()
                
                # 3. 生成交易信号
                signal = self._generate_signal()
                
                # 4. 执行交易
                if signal == 'BUY' and self.position_amount == 0:
                    self._execute_buy()
                elif signal == 'SELL' and self.position_amount > 0:
                    self._execute_sell()
                
                # 5. 检查止损止盈
                self._check_stop_loss_take_profit()
                
                # 6. 等待下一次检查
                time.sleep(self.check_interval)
            
            except Exception as e:
                self.logger.error(f"策略循环异常: {e}")
                time.sleep(60)
    
    def stop(self):
        """停止策略"""
        if not self.running:
            return
        
        self.running = False
        self.logger.info(f"停止趋势策略 - {self.inst_id}")
        
        # 平仓
        if self.position_amount > 0:
            self.logger.info("平仓中...")
            self._execute_sell()
        
        # 输出统计
        stats = self.get_statistics()
        self.logger.info(f"策略统计: {stats}")


if __name__ == '__main__':
    print("趋势跟踪策略模块")
    print("基于EMA交叉和RSI的趋势追踪策略,自动集成下单逻辑")
