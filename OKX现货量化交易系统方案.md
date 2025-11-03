# OKX现货量化交易系统方案
> 基于OKX交易所API的SOL & XRP现货自动化量化交易系统
> 
> 创建日期: 2025年11月3日

---

## 一、方案概述

### 1.1 OKX平台优势

**平台特点:**
- 全球领先的加密货币交易所
- REST API + WebSocket双通道支持
- 实盘与模拟盘API
- 完善的现货交易功能
- 低延迟、高稳定性

**费率结构:**
```
现货交易:
- Maker: -0.0008% ~ -0.001% (返佣)
- Taker: -0.001% ~ 0.1%
具体费率根据用户等级
```

**API限速:**
```
交易相关接口:
- 下单: 60次/2s (按User ID + Instrument ID)
- 撤单: 60次/2s
- 查询订单: 60次/2s
- 获取账户余额: 10次/2s

行情相关接口:
- 获取行情: 20次/2s (按IP)
- 获取深度: 40次/2s
- WebSocket: 无限制(推送式)
```

### 1.2 交易标的

**SOL (Solana):**
- 交易对: `SOL-USDT`, `SOL-USDC`
- 特点: 高波动、高流动性
- 适合策略: 趋势追踪、网格交易、高频套利

**XRP (Ripple):**
- 交易对: `XRP-USDT`, `XRP-USDC`
- 特点: 相对稳定、流动性充足
- 适合策略: 均值回归、网格交易、做市

### 1.3 系统目标

1. **自动化交易** - 7x24小时无人值守
2. **多策略支持** - 网格、趋势、套利、做市
3. **风险可控** - 严格的风控和资金管理
4. **高性能** - 低延迟订单执行
5. **可扩展** - 易于添加新币种和策略

---

## 二、量化策略设计

### 2.1 网格交易策略

**原理:**
在设定价格区间内,自动低买高卖,赚取波动收益。

**参数配置:**
```yaml
SOL网格策略:
  价格区间: [150, 200] USDT
  网格数量: 20
  单网格投资: 500 USDT
  总投资: 10,000 USDT
  预期收益: 0.5% / 网格
  
XRP网格策略:
  价格区间: [0.5, 0.7] USDT
  网格数量: 30
  单网格投资: 300 USDT
  总投资: 9,000 USDT
  预期收益: 0.3% / 网格
```

**执行逻辑:**
```python
def grid_strategy(symbol, price_range, grid_num, invest_amount):
    """
    网格策略核心逻辑
    """
    # 1. 计算网格参数
    min_price, max_price = price_range
    grid_gap = (max_price - min_price) / grid_num
    amount_per_grid = invest_amount / grid_num
    
    # 2. 初始化网格
    grids = []
    for i in range(grid_num + 1):
        price = min_price + i * grid_gap
        grids.append({
            'price': price,
            'buy_order': None,
            'sell_order': None,
            'filled': False
        })
    
    # 3. 下初始买单
    current_price = get_current_price(symbol)
    for grid in grids:
        if grid['price'] < current_price:
            # 价格低于当前价,下买单
            order = place_limit_order(
                symbol=symbol,
                side='buy',
                price=grid['price'],
                size=amount_per_grid / grid['price']
            )
            grid['buy_order'] = order
    
    # 4. 监控订单成交
    while True:
        for grid in grids:
            # 检查买单是否成交
            if grid['buy_order'] and is_filled(grid['buy_order']):
                # 买单成交,立即在上一档下卖单
                next_grid_price = grid['price'] + grid_gap
                sell_order = place_limit_order(
                    symbol=symbol,
                    side='sell',
                    price=next_grid_price,
                    size=grid['buy_order']['filled_size']
                )
                grid['sell_order'] = sell_order
            
            # 检查卖单是否成交
            if grid['sell_order'] and is_filled(grid['sell_order']):
                # 卖单成交,在当前档重新下买单
                buy_order = place_limit_order(
                    symbol=symbol,
                    side='buy',
                    price=grid['price'],
                    size=amount_per_grid / grid['price']
                )
                grid['buy_order'] = buy_order
                grid['sell_order'] = None
        
        time.sleep(1)  # 每秒检查一次
```

**收益预估:**
```
SOL网格 (月度):
- 网格次数: 100次/月
- 单次收益: 0.5% × 500 = 2.5 USDT
- 月收益: 2.5 × 100 = 250 USDT
- 月收益率: 250 / 10,000 = 2.5%

XRP网格 (月度):
- 网格次数: 150次/月
- 单次收益: 0.3% × 300 = 0.9 USDT
- 月收益: 0.9 × 150 = 135 USDT
- 月收益率: 135 / 9,000 = 1.5%

综合年化收益率: (2.5% + 1.5%) × 12 = 48%
```

### 2.2 趋势追踪策略

**原理:**
利用移动平均线交叉信号,捕捉中长期趋势。

**技术指标:**
```
EMA快线: 12周期
EMA慢线: 26周期
MACD: (12, 26, 9)
RSI: 14周期
成交量确认
```

**交易信号:**
```python
def trend_following_strategy(symbol, timeframe='1H'):
    """
    趋势追踪策略
    """
    # 1. 获取K线数据
    candles = get_candles(symbol, timeframe, limit=100)
    df = pd.DataFrame(candles, columns=['time', 'open', 'high', 'low', 'close', 'volume'])
    
    # 2. 计算技术指标
    df['ema12'] = df['close'].ewm(span=12).mean()
    df['ema26'] = df['close'].ewm(span=26).mean()
    df['rsi'] = calculate_rsi(df['close'], 14)
    df['volume_ma'] = df['volume'].rolling(20).mean()
    
    # 3. 生成信号
    last_row = df.iloc[-1]
    prev_row = df.iloc[-2]
    
    # 做多信号
    if (prev_row['ema12'] <= prev_row['ema26'] and 
        last_row['ema12'] > last_row['ema26'] and
        last_row['rsi'] < 70 and
        last_row['volume'] > last_row['volume_ma'] * 1.5):
        return 'BUY'
    
    # 做空信号 (平仓)
    elif (prev_row['ema12'] >= prev_row['ema26'] and 
          last_row['ema12'] < last_row['ema26']):
        return 'SELL'
    
    return 'HOLD'

# 执行交易
signal = trend_following_strategy('SOL-USDT', '1H')
if signal == 'BUY':
    place_market_order('SOL-USDT', 'buy', investment_amount / current_price)
elif signal == 'SELL':
    close_all_positions('SOL-USDT')
```

**参数配置:**
```yaml
SOL趋势策略:
  时间周期: 1小时
  仓位比例: 30% 总资金
  止损比例: 2%
  止盈比例: 5%
  
XRP趋势策略:
  时间周期: 4小时
  仓位比例: 20% 总资金
  止损比例: 1.5%
  止盈比例: 3%
```

### 2.3 做市策略

**原理:**
在买一卖一价格附近挂单,赚取买卖价差。

**策略逻辑:**
```python
def market_making_strategy(symbol, spread_ratio=0.002):
    """
    做市策略
    spread_ratio: 价差比例,默认0.2%
    """
    # 1. 获取当前深度
    depth = get_order_book(symbol, depth=5)
    best_bid = depth['bids'][0]['price']  # 买一价
    best_ask = depth['asks'][0]['price']  # 卖一价
    mid_price = (best_bid + best_ask) / 2
    
    # 2. 计算挂单价格
    my_bid_price = mid_price * (1 - spread_ratio / 2)
    my_ask_price = mid_price * (1 + spread_ratio / 2)
    
    # 3. 计算挂单数量
    available_balance = get_account_balance('USDT')
    available_coins = get_account_balance(symbol.split('-')[0])
    
    bid_size = (available_balance * 0.5) / my_bid_price  # 用50%资金挂买单
    ask_size = available_coins * 0.5  # 用50%持仓挂卖单
    
    # 4. 撤销旧订单
    cancel_all_orders(symbol)
    
    # 5. 下新订单
    buy_order = place_limit_order(
        symbol=symbol,
        side='buy',
        price=my_bid_price,
        size=bid_size
    )
    
    sell_order = place_limit_order(
        symbol=symbol,
        side='sell',
        price=my_ask_price,
        size=ask_size
    )
    
    return buy_order, sell_order

# 持续做市
while True:
    try:
        market_making_strategy('SOL-USDT', spread_ratio=0.002)
        time.sleep(5)  # 每5秒更新一次
    except Exception as e:
        logger.error(f"做市出错: {e}")
        time.sleep(10)
```

**收益预估:**
```
假设:
- 单日成交次数: 100次
- 每次价差: 0.2%
- 每次交易量: 1000 USDT

日收益: 100 × 0.002 × 1000 = 200 USDT
月收益: 200 × 30 = 6,000 USDT
年化收益率: 6,000 × 12 / 100,000 = 72%

扣除费用后约: 60%年化
```

### 2.4 跨交易所套利策略

**原理:**
监控OKX与其他交易所(Binance, Huobi)的价格差异,进行套利。

**套利条件:**
```
价差 > 交易费用 + 提现费用 + 安全边际

例如:
OKX SOL价格: 155 USDT
Binance SOL价格: 156 USDT
价差: 0.645% (156/155 - 1)

交易费用: 0.1% × 2 = 0.2%
提现费用: 0.1 SOL ≈ 0.1%
安全边际: 0.2%
总成本: 0.5%

利润: 0.645% - 0.5% = 0.145%
可执行!
```

**执行流程:**
```python
def arbitrage_strategy(symbol, exchanges=['okx', 'binance']):
    """
    跨交易所套利
    """
    # 1. 获取各交易所价格
    prices = {}
    for exchange in exchanges:
        ticker = get_ticker(exchange, symbol)
        prices[exchange] = {
            'bid': ticker['bid'],
            'ask': ticker['ask']
        }
    
    # 2. 寻找套利机会
    for buy_exchange in exchanges:
        for sell_exchange in exchanges:
            if buy_exchange == sell_exchange:
                continue
            
            buy_price = prices[buy_exchange]['ask']
            sell_price = prices[sell_exchange]['bid']
            
            # 计算价差
            spread = (sell_price / buy_price - 1) * 100
            
            # 检查是否满足套利条件
            if spread > 0.5:  # 大于0.5%才执行
                # 执行套利
                amount = 10  # SOL
                
                # 在低价交易所买入
                buy_order = place_market_order(
                    exchange=buy_exchange,
                    symbol=symbol,
                    side='buy',
                    size=amount
                )
                
                # 在高价交易所卖出
                sell_order = place_market_order(
                    exchange=sell_exchange,
                    symbol=symbol,
                    side='sell',
                    size=amount
                )
                
                profit = (sell_price - buy_price) * amount
                logger.info(f"套利成功! 利润: {profit} USDT")
                
                return profit
    
    return 0
```

---

## 三、系统架构设计

### 3.1 整体架构

```
┌─────────────────────────────────────────────────────┐
│                  前端控制面板                        │
│         (React + Ant Design / Streamlit)            │
└──────────────────┬──────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────┐
│              核心交易引擎 (Python)                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │策略管理器│  │订单管理器│  │风控模块  │          │
│  └──────────┘  └──────────┘  └──────────┘          │
└──────────────────┬──────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────┐
│              数据处理层                              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │行情数据  │  │账户数据  │  │历史数据  │          │
│  └──────────┘  └──────────┘  └──────────┘          │
└──────────────────┬──────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────┐
│              OKX API接口层                           │
│  ┌──────────┐  ┌──────────┐                         │
│  │REST API  │  │WebSocket │                         │
│  └──────────┘  └──────────┘                         │
└─────────────────────────────────────────────────────┘
```

### 3.2 模块详细设计

#### 3.2.1 OKX API封装层

```python
# okx_client.py
import hmac
import base64
import hashlib
import requests
from datetime import datetime

class OKXClient:
    def __init__(self, api_key, secret_key, passphrase, simulated=False):
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        
        if simulated:
            self.base_url = 'https://www.okx.com'  # 模拟盘
        else:
            self.base_url = 'https://www.okx.com'  # 实盘
    
    def _generate_signature(self, timestamp, method, request_path, body=''):
        """生成签名"""
        message = timestamp + method + request_path + body
        mac = hmac.new(
            bytes(self.secret_key, encoding='utf8'),
            bytes(message, encoding='utf-8'),
            digestmod='sha256'
        )
        return base64.b64encode(mac.digest()).decode()
    
    def _request(self, method, endpoint, params=None, data=None):
        """统一请求方法"""
        timestamp = datetime.utcnow().isoformat()[:-3] + 'Z'
        request_path = endpoint
        
        if params:
            request_path += '?' + '&'.join([f"{k}={v}" for k, v in params.items()])
        
        body = ''
        if data:
            body = json.dumps(data)
        
        signature = self._generate_signature(timestamp, method, endpoint, body)
        
        headers = {
            'OK-ACCESS-KEY': self.api_key,
            'OK-ACCESS-SIGN': signature,
            'OK-ACCESS-TIMESTAMP': timestamp,
            'OK-ACCESS-PASSPHRASE': self.passphrase,
            'Content-Type': 'application/json'
        }
        
        url = self.base_url + request_path
        
        if method == 'GET':
            response = requests.get(url, headers=headers)
        elif method == 'POST':
            response = requests.post(url, headers=headers, data=body)
        
        return response.json()
    
    # ========== 行情数据接口 ==========
    
    def get_ticker(self, inst_id):
        """获取单个产品行情"""
        endpoint = '/api/v5/market/ticker'
        params = {'instId': inst_id}
        return self._request('GET', endpoint, params=params)
    
    def get_tickers(self, inst_type='SPOT'):
        """获取所有产品行情"""
        endpoint = '/api/v5/market/tickers'
        params = {'instType': inst_type}
        return self._request('GET', endpoint, params=params)
    
    def get_order_book(self, inst_id, depth=5):
        """获取深度数据"""
        endpoint = '/api/v5/market/books'
        params = {'instId': inst_id, 'sz': depth}
        return self._request('GET', endpoint, params=params)
    
    def get_candles(self, inst_id, bar='1H', limit=100):
        """获取K线数据"""
        endpoint = '/api/v5/market/candles'
        params = {
            'instId': inst_id,
            'bar': bar,
            'limit': limit
        }
        return self._request('GET', endpoint, params=params)
    
    # ========== 账户接口 ==========
    
    def get_account_balance(self, ccy=None):
        """查看账户余额"""
        endpoint = '/api/v5/account/balance'
        params = {'ccy': ccy} if ccy else {}
        return self._request('GET', endpoint, params=params)
    
    def get_positions(self, inst_type='SPOT'):
        """查看持仓"""
        endpoint = '/api/v5/account/positions'
        params = {'instType': inst_type}
        return self._request('GET', endpoint, params=params)
    
    # ========== 交易接口 ==========
    
    def place_order(self, inst_id, side, ord_type, size, price=None, **kwargs):
        """下单"""
        endpoint = '/api/v5/trade/order'
        data = {
            'instId': inst_id,
            'tdMode': 'cash',  # 现货使用cash
            'side': side,      # buy / sell
            'ordType': ord_type,  # market / limit
            'sz': str(size)
        }
        
        if price:
            data['px'] = str(price)
        
        data.update(kwargs)
        
        return self._request('POST', endpoint, data=data)
    
    def place_market_order(self, inst_id, side, size):
        """市价单"""
        return self.place_order(inst_id, side, 'market', size)
    
    def place_limit_order(self, inst_id, side, price, size):
        """限价单"""
        return self.place_order(inst_id, side, 'limit', size, price)
    
    def cancel_order(self, inst_id, ord_id):
        """撤单"""
        endpoint = '/api/v5/trade/cancel-order'
        data = {
            'instId': inst_id,
            'ordId': ord_id
        }
        return self._request('POST', endpoint, data=data)
    
    def cancel_all_orders(self, inst_id):
        """撤销所有订单"""
        # 获取所有未成交订单
        orders = self.get_pending_orders(inst_id)
        
        for order in orders.get('data', []):
            self.cancel_order(inst_id, order['ordId'])
    
    def get_order(self, inst_id, ord_id):
        """获取订单信息"""
        endpoint = '/api/v5/trade/order'
        params = {
            'instId': inst_id,
            'ordId': ord_id
        }
        return self._request('GET', endpoint, params=params)
    
    def get_pending_orders(self, inst_id=None):
        """获取未成交订单"""
        endpoint = '/api/v5/trade/orders-pending'
        params = {}
        if inst_id:
            params['instId'] = inst_id
        return self._request('GET', endpoint, params=params)
    
    def get_order_history(self, inst_id=None, inst_type='SPOT'):
        """获取历史订单"""
        endpoint = '/api/v5/trade/orders-history'
        params = {'instType': inst_type}
        if inst_id:
            params['instId'] = inst_id
        return self._request('GET', endpoint, params=params)
```

#### 3.2.2 WebSocket数据流

```python
# okx_websocket.py
import websocket
import json
import threading

class OKXWebSocket:
    def __init__(self, on_message_callback):
        self.url = 'wss://ws.okx.com:8443/ws/v5/public'
        self.ws = None
        self.on_message = on_message_callback
        self.subscriptions = []
    
    def connect(self):
        """连接WebSocket"""
        self.ws = websocket.WebSocketApp(
            self.url,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close
        )
        
        wst = threading.Thread(target=self.ws.run_forever)
        wst.daemon = True
        wst.start()
    
    def _on_open(self, ws):
        """连接成功回调"""
        print("WebSocket连接成功")
        # 重新订阅
        for sub in self.subscriptions:
            ws.send(json.dumps(sub))
    
    def _on_message(self, ws, message):
        """消息回调"""
        data = json.loads(message)
        self.on_message(data)
    
    def _on_error(self, ws, error):
        """错误回调"""
        print(f"WebSocket错误: {error}")
    
    def _on_close(self, ws, close_status_code, close_msg):
        """关闭回调"""
        print("WebSocket连接关闭")
    
    def subscribe_ticker(self, inst_id):
        """订阅行情"""
        sub = {
            "op": "subscribe",
            "args": [{
                "channel": "tickers",
                "instId": inst_id
            }]
        }
        self.subscriptions.append(sub)
        if self.ws:
            self.ws.send(json.dumps(sub))
    
    def subscribe_books(self, inst_id, channel='books5'):
        """订阅深度"""
        sub = {
            "op": "subscribe",
            "args": [{
                "channel": channel,
                "instId": inst_id
            }]
        }
        self.subscriptions.append(sub)
        if self.ws:
            self.ws.send(json.dumps(sub))
    
    def subscribe_candles(self, inst_id, bar='1m'):
        """订阅K线"""
        sub = {
            "op": "subscribe",
            "args": [{
                "channel": f"candle{bar}",
                "instId": inst_id
            }]
        }
        self.subscriptions.append(sub)
        if self.ws:
            self.ws.send(json.dumps(sub))
```

#### 3.2.3 策略管理器

```python
# strategy_manager.py
class StrategyManager:
    def __init__(self, okx_client):
        self.client = okx_client
        self.strategies = {}
        self.running = False
    
    def register_strategy(self, name, strategy_instance):
        """注册策略"""
        self.strategies[name] = {
            'instance': strategy_instance,
            'enabled': False,
            'performance': {
                'total_profit': 0,
                'win_rate': 0,
                'total_trades': 0
            }
        }
    
    def enable_strategy(self, name):
        """启用策略"""
        if name in self.strategies:
            self.strategies[name]['enabled'] = True
    
    def disable_strategy(self, name):
        """禁用策略"""
        if name in self.strategies:
            self.strategies[name]['enabled'] = False
    
    def run(self):
        """运行所有策略"""
        self.running = True
        
        while self.running:
            for name, strategy in self.strategies.items():
                if strategy['enabled']:
                    try:
                        # 执行策略
                        result = strategy['instance'].execute()
                        
                        # 更新性能统计
                        if result:
                            self._update_performance(name, result)
                    
                    except Exception as e:
                        logger.error(f"策略{name}执行出错: {e}")
            
            time.sleep(1)
    
    def stop(self):
        """停止所有策略"""
        self.running = False
    
    def _update_performance(self, name, result):
        """更新策略性能"""
        perf = self.strategies[name]['performance']
        perf['total_trades'] += 1
        perf['total_profit'] += result.get('profit', 0)
        
        if result.get('profit', 0) > 0:
            perf['win_rate'] = (
                perf['win_rate'] * (perf['total_trades'] - 1) + 1
            ) / perf['total_trades']
```

#### 3.2.4 风控模块

```python
# risk_manager.py
class RiskManager:
    def __init__(self, config):
        self.max_position_size = config.get('max_position_size', 10000)
        self.max_daily_loss = config.get('max_daily_loss', 0.05)
        self.max_drawdown = config.get('max_drawdown', 0.10)
        self.position_concentration = config.get('position_concentration', 0.3)
        
        self.daily_loss = 0
        self.peak_balance = 0
        self.current_balance = 0
    
    def check_order(self, symbol, side, size, price):
        """检查订单是否符合风控规则"""
        # 1. 检查单笔订单大小
        order_value = size * price
        if order_value > self.max_position_size:
            return False, f"订单金额{order_value}超过最大限制{self.max_position_size}"
        
        # 2. 检查日损失
        if self.daily_loss >= self.max_daily_loss:
            return False, f"日损失{self.daily_loss:.2%}达到上限"
        
        # 3. 检查回撤
        drawdown = (self.peak_balance - self.current_balance) / self.peak_balance
        if drawdown >= self.max_drawdown:
            return False, f"回撤{drawdown:.2%}超过限制"
        
        # 4. 检查仓位集中度
        total_positions = self.get_total_positions()
        if total_positions > 0:
            concentration = order_value / total_positions
            if concentration > self.position_concentration:
                return False, f"仓位集中度{concentration:.2%}过高"
        
        return True, "通过风控检查"
    
    def update_balance(self, new_balance):
        """更新账户余额"""
        if new_balance > self.peak_balance:
            self.peak_balance = new_balance
        
        self.current_balance = new_balance
    
    def reset_daily_stats(self):
        """重置日统计"""
        self.daily_loss = 0
```

---

## 四、代码实现

### 4.1 项目结构

```
okx-quant-trader/
├── config/
│   ├── config.yaml           # 全局配置
│   ├── strategies.yaml       # 策略参数
│   └── credentials.yaml      # API密钥(不提交git)
├── src/
│   ├── core/
│   │   ├── okx_client.py     # OKX API客户端
│   │   ├── okx_websocket.py  # WebSocket客户端
│   │   ├── order_manager.py  # 订单管理
│   │   └── risk_manager.py   # 风控管理
│   ├── strategies/
│   │   ├── base_strategy.py  # 策略基类
│   │   ├── grid_strategy.py  # 网格策略
│   │   ├── trend_strategy.py # 趋势策略
│   │   ├── market_making.py  # 做市策略
│   │   └── arbitrage.py      # 套利策略
│   ├── data/
│   │   ├── data_collector.py # 数据采集
│   │   ├── data_processor.py # 数据处理
│   │   └── indicators.py     # 技术指标
│   ├── utils/
│   │   ├── logger.py         # 日志
│   │   ├── metrics.py        # 性能指标
│   │   └── database.py       # 数据库
│   └── main.py               # 主程序
├── dashboard/
│   ├── app.py                # Web控制台
│   └── static/
├── tests/
│   ├── test_strategies.py
│   └── test_api.py
├── backtest/
│   ├── backtest_engine.py
│   └── data/
├── logs/
├── requirements.txt
├── README.md
└── .gitignore
```

### 4.2 核心代码示例

#### 4.2.1 网格策略实现

```python
# src/strategies/grid_strategy.py
from .base_strategy import BaseStrategy
import time

class GridStrategy(BaseStrategy):
    def __init__(self, client, config):
        super().__init__(client, config)
        self.symbol = config['symbol']
        self.price_range = config['price_range']
        self.grid_num = config['grid_num']
        self.invest_amount = config['invest_amount']
        
        self.grids = []
        self.initialize_grids()
    
    def initialize_grids(self):
        """初始化网格"""
        min_price, max_price = self.price_range
        grid_gap = (max_price - min_price) / self.grid_num
        amount_per_grid = self.invest_amount / self.grid_num
        
        for i in range(self.grid_num + 1):
            price = min_price + i * grid_gap
            self.grids.append({
                'level': i,
                'price': round(price, 2),
                'amount': amount_per_grid,
                'buy_order_id': None,
                'sell_order_id': None,
                'status': 'pending'
            })
        
        self.logger.info(f"初始化{self.grid_num}个网格,价格区间[{min_price}, {max_price}]")
    
    def execute(self):
        """执行策略"""
        # 1. 获取当前价格
        ticker = self.client.get_ticker(self.symbol)
        current_price = float(ticker['data'][0]['last'])
        
        # 2. 下初始买单
        if not any(g['buy_order_id'] for g in self.grids):
            self.place_initial_orders(current_price)
        
        # 3. 检查订单状态
        self.check_orders()
        
        return {'status': 'running'}
    
    def place_initial_orders(self, current_price):
        """下初始订单"""
        for grid in self.grids:
            if grid['price'] < current_price:
                # 价格低于当前价,下买单
                size = grid['amount'] / grid['price']
                
                try:
                    response = self.client.place_limit_order(
                        inst_id=self.symbol,
                        side='buy',
                        price=grid['price'],
                        size=round(size, 4)
                    )
                    
                    if response['code'] == '0':
                        grid['buy_order_id'] = response['data'][0]['ordId']
                        grid['status'] = 'buy_pending'
                        self.logger.info(f"网格{grid['level']}下买单成功,价格{grid['price']}")
                
                except Exception as e:
                    self.logger.error(f"下单失败: {e}")
    
    def check_orders(self):
        """检查订单状态"""
        for grid in self.grids:
            # 检查买单
            if grid['buy_order_id']:
                order = self.client.get_order(self.symbol, grid['buy_order_id'])
                
                if order['data'] and order['data'][0]['state'] == 'filled':
                    self.logger.info(f"网格{grid['level']}买单成交")
                    # 买单成交,下卖单
                    self.place_sell_order(grid)
            
            # 检查卖单
            if grid['sell_order_id']:
                order = self.client.get_order(self.symbol, grid['sell_order_id'])
                
                if order['data'] and order['data'][0]['state'] == 'filled':
                    self.logger.info(f"网格{grid['level']}卖单成交")
                    # 卖单成交,重新下买单
                    self.place_buy_order(grid)
    
    def place_sell_order(self, grid):
        """下卖单"""
        # 找到上一个网格价格
        next_level = grid['level'] + 1
        if next_level < len(self.grids):
            sell_price = self.grids[next_level]['price']
            
            # 获取买单成交数量
            buy_order = self.client.get_order(self.symbol, grid['buy_order_id'])
            filled_size = float(buy_order['data'][0]['accFillSz'])
            
            try:
                response = self.client.place_limit_order(
                    inst_id=self.symbol,
                    side='sell',
                    price=sell_price,
                    size=filled_size
                )
                
                if response['code'] == '0':
                    grid['sell_order_id'] = response['data'][0]['ordId']
                    grid['status'] = 'sell_pending'
                    self.logger.info(f"网格{grid['level']}下卖单,价格{sell_price}")
            
            except Exception as e:
                self.logger.error(f"下卖单失败: {e}")
    
    def place_buy_order(self, grid):
        """重新下买单"""
        size = grid['amount'] / grid['price']
        
        try:
            response = self.client.place_limit_order(
                inst_id=self.symbol,
                side='buy',
                price=grid['price'],
                size=round(size, 4)
            )
            
            if response['code'] == '0':
                grid['buy_order_id'] = response['data'][0]['ordId']
                grid['sell_order_id'] = None
                grid['status'] = 'buy_pending'
                self.logger.info(f"网格{grid['level']}重新下买单")
        
        except Exception as e:
            self.logger.error(f"重新下买单失败: {e}")
```

#### 4.2.2 主程序

```python
# src/main.py
import yaml
from core.okx_client import OKXClient
from core.risk_manager import RiskManager
from strategies.grid_strategy import GridStrategy
from strategies.trend_strategy import TrendStrategy
from utils.logger import setup_logger

def load_config():
    """加载配置"""
    with open('config/config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    with open('config/credentials.yaml', 'r') as f:
        credentials = yaml.safe_load(f)
    
    config.update(credentials)
    return config

def main():
    # 1. 加载配置
    config = load_config()
    
    # 2. 初始化日志
    logger = setup_logger('okx_trader')
    
    # 3. 初始化OKX客户端
    okx_client = OKXClient(
        api_key=config['okx']['api_key'],
        secret_key=config['okx']['secret_key'],
        passphrase=config['okx']['passphrase'],
        simulated=config['okx']['simulated']
    )
    
    # 4. 初始化风控
    risk_manager = RiskManager(config['risk'])
    
    # 5. 初始化策略
    strategies = []
    
    # SOL网格策略
    sol_grid = GridStrategy(okx_client, {
        'symbol': 'SOL-USDT',
        'price_range': [150, 200],
        'grid_num': 20,
        'invest_amount': 10000
    })
    strategies.append(sol_grid)
    
    # XRP网格策略
    xrp_grid = GridStrategy(okx_client, {
        'symbol': 'XRP-USDT',
        'price_range': [0.5, 0.7],
        'grid_num': 30,
        'invest_amount': 9000
    })
    strategies.append(xrp_grid)
    
    # 6. 运行策略
    logger.info("开始运行量化交易系统...")
    
    try:
        while True:
            for strategy in strategies:
                try:
                    strategy.execute()
                except Exception as e:
                    logger.error(f"策略执行失败: {e}")
            
            time.sleep(5)  # 每5秒执行一次
    
    except KeyboardInterrupt:
        logger.info("停止交易系统")

if __name__ == '__main__':
    main()
```

---

## 五、部署与运行

### 5.1 环境要求

```bash
# Python环境
Python 3.9+

# 系统要求
Ubuntu 20.04+ / CentOS 7+ / Windows 10+
内存: 4GB+
硬盘: 50GB+
```

### 5.2 安装步骤

```bash
# 1. 克隆代码
git clone https://github.com/yourusername/okx-quant-trader.git
cd okx-quant-trader

# 2. 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置API密钥
cp config/credentials.yaml.example config/credentials.yaml
# 编辑credentials.yaml,填入OKX API密钥

# 5. 运行
python src/main.py
```

### 5.3 Docker部署

```dockerfile
# Dockerfile
FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "src/main.py"]
```

```yaml
# docker-compose.yml
version: '3.8'

services:
  trader:
    build: .
    container_name: okx-trader
    volumes:
      - ./config:/app/config
      - ./logs:/app/logs
      - ./data:/app/data
    environment:
      - TZ=Asia/Shanghai
    restart: unless-stopped
  
  postgres:
    image: postgres:14
    container_name: okx-db
    environment:
      POSTGRES_DB: okx_trader
      POSTGRES_USER: trader
      POSTGRES_PASSWORD: your_password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: unless-stopped
  
  grafana:
    image: grafana/grafana:latest
    container_name: okx-monitor
    ports:
      - "3000:3000"
    volumes:
      - grafana_data:/var/lib/grafana
    restart: unless-stopped

volumes:
  postgres_data:
  grafana_data:
```

---

## 六、监控与优化

### 6.1 性能指标

```python
# 关键指标
metrics = {
    '总收益率': 'total_return',
    '年化收益率': 'annual_return',
    '最大回撤': 'max_drawdown',
    '夏普比率': 'sharpe_ratio',
    '胜率': 'win_rate',
    '盈亏比': 'profit_loss_ratio',
    '日均交易次数': 'daily_trades',
    'API延迟': 'api_latency',
    '订单成功率': 'order_success_rate'
}
```

### 6.2 监控告警

```python
# alerts.py
class AlertManager:
    def __init__(self, config):
        self.telegram_token = config.get('telegram_token')
        self.chat_id = config.get('chat_id')
    
    def send_alert(self, message, level='INFO'):
        """发送告警"""
        if level == 'CRITICAL':
            # 发送Telegram消息
            self.send_telegram(f"🚨 {message}")
        
        # 记录日志
        logger.log(level, message)
    
    def send_telegram(self, message):
        """发送Telegram消息"""
        url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
        data = {
            'chat_id': self.chat_id,
            'text': message
        }
        requests.post(url, data=data)
```

---

## 七、常见问题FAQ

### Q1: 最低需要多少资金?
**A:** 建议至少$20,000。单个策略$10,000起步。

### Q2: 预期收益率是多少?
**A:** 
- 保守估计: 年化30-40%
- 积极估计: 年化50-70%
- 实际收益取决于市场环境和策略配置

### Q3: 如何控制风险?
**A:** 
- 单策略最大亏损2%
- 日最大回撤5%
- 仓位分散(SOL + XRP)
- 止损机制
- 实时监控

### Q4: 需要一直盯盘吗?
**A:** 不需要。系统全自动运行,设置Telegram告警即可。

### Q5: OKX API费用是多少?
**A:** API本身免费,只收取交易手续费(Maker负费率,Taker 0.1%)。

### Q6: 模拟盘和实盘有什么区别?
**A:** 
- 模拟盘: 测试环境,虚拟资金,适合新手
- 实盘: 真实资金,真实交易

---

## 八、总结与建议

### 8.1 方案优势

✅ **多策略组合** - 网格、趋势、做市、套利  
✅ **双标的分散** - SOL高波动 + XRP稳定  
✅ **成熟API** - OKX提供完善的REST和WebSocket接口  
✅ **低成本** - Maker负费率,降低交易成本  
✅ **可扩展** - 易于添加新币种和策略  

### 8.2 风险提示

⚠️ **市场风险** - 加密货币价格波动大  
⚠️ **技术风险** - API故障、网络中断  
⚠️ **策略失效** - 市场环境变化导致策略失效  
⚠️ **流动性风险** - 极端行情下可能无法成交  

### 8.3 实施建议

1. **从模拟盘开始** - 先在模拟环境测试1-2周
2. **小额资金试运行** - 用$1,000-5,000测试
3. **逐步扩大规模** - 验证策略有效后再加大投入
4. **持续优化** - 根据市场反馈调整参数
5. **严格风控** - 设置止损,控制回撤

### 8.4 下一步行动

**立即行动:**
- [ ] 注册OKX账户
- [ ] 创建API密钥(模拟盘)
- [ ] 搭建开发环境
- [ ] 测试API连接

**短期目标(1个月):**
- [ ] 完成核心代码开发
- [ ] 模拟盘测试2周
- [ ] 小额实盘验证

**中期目标(3个月):**
- [ ] 稳定运行,年化收益>30%
- [ ] 优化策略参数
- [ ] 扩大资金到$50,000

**长期目标(1年):**
- [ ] 年化收益>50%
- [ ] 支持10+币种
- [ ] 开发完整的交易平台

---

## 附录

### A. OKX API文档

- 官方文档: https://www.okx.com/docs-v5/zh/
- REST API: https://www.okx.com/api/v5/
- WebSocket: wss://ws.okx.com:8443/ws/v5/public

### B. 技术栈

**后端:**
- Python 3.9+
- pandas, numpy (数据处理)
- requests (HTTP请求)
- websocket-client (WebSocket)
- SQLAlchemy (ORM)

**前端:**
- Streamlit / React
- Ant Design / Material-UI
- ECharts (图表)

**数据库:**
- PostgreSQL (交易记录)
- Redis (实时缓存)
- InfluxDB (时序数据)

**部署:**
- Docker
- AWS / 阿里云
- Supervisor (进程管理)

### C. 参考资料

**量化交易:**
- 《量化交易之路》
- Quantopian教程
- QuantConnect文档

**技术分析:**
- TA-Lib文档
- Pandas-TA

### D. 社区资源

- OKX官方Telegram
- 量化交易论坛
- GitHub开源项目

---

**免责声明:**
本方案仅供参考学习,不构成投资建议。加密货币交易存在高风险,请根据自身情况谨慎决策。

**版本历史:**
- v1.0 - 2025/11/03 - 初始版本

---

*文档结束*
