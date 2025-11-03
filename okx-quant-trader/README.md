# OKX现货量化交易系统

基于OKX交易所API的SOL和XRP现货自动化量化交易系统。

## 功能特点

- ✅ 多策略支持: 网格交易、趋势追踪、做市策略
- ✅ 双标的交易: SOL-USDT、XRP-USDT
- ✅ 实时数据: WebSocket实时行情推送
- ✅ 风险控制: 止损、仓位管理、最大回撤控制
- ✅ 7x24运行: 全自动交易,无需人工干预
- ✅ 完整的风险管理模块
- ✅ 详细的交易日志记录

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置API密钥

复制配置模板并填入您的OKX API密钥:

```bash
cp config/credentials.yaml.example config/credentials.yaml
```

编辑 `config/credentials.yaml`:

```yaml
okx:
  api_key: "your_api_key"
  secret_key: "your_secret_key"
  passphrase: "your_passphrase"
  simulated: true  # true=模拟盘, false=实盘
```

**获取API密钥:** https://www.okx.com/account/my-api

### 3. 调整策略参数(可选)

编辑 `config/strategies.yaml`:

```yaml
strategies:
  - name: "SOL网格策略"
    type: grid
    enabled: true
    inst_id: SOL-USDT
    grid_count: 20          # 网格数量
    price_upper: 200        # 价格上限
    price_lower: 150        # 价格下限
    total_investment: 10000 # 投资金额
```

### 4. 运行系统

```bash
cd src
python main.py
```

## 项目结构

```
okx-quant-trader/
├── config/                          # 配置文件
│   ├── config.yaml                 # 全局配置(风险参数)
│   ├── credentials.yaml.example    # API密钥模板
│   └── strategies.yaml             # 策略配置
├── src/
│   ├── core/                       # 核心模块
│   │   ├── okx_client.py          # OKX REST API客户端
│   │   ├── okx_websocket.py       # WebSocket客户端
│   │   └── risk_manager.py        # 风险管理器
│   ├── strategies/                 # 交易策略
│   │   ├── base_strategy.py       # 策略基类
│   │   └── grid_strategy.py       # 网格策略
│   ├── utils/                      # 工具函数
│   │   └── helpers.py             # 辅助函数
│   └── main.py                     # 主程序入口
├── logs/                           # 日志文件(自动生成)
├── requirements.txt                # Python依赖
└── README.md                       # 项目说明
```

## 核心功能模块

### 1. OKX API客户端 (`okx_client.py`)
完整封装OKX REST API v5,支持:
- 行情数据查询 (`get_ticker`, `get_order_book`, `get_candles`)
- 账户管理 (`get_account_balance`, `get_positions`)
- 交易操作 (`place_order`, `cancel_order`, `place_limit_order`, `place_market_order`)
- 订单查询 (`get_order`, `get_pending_orders`, `get_order_history`)
- HMAC-SHA256签名认证

### 2. WebSocket客户端 (`okx_websocket.py`)
实时数据订阅,支持:
- 行情订阅 (`subscribe_ticker`)
- 深度订阅 (`subscribe_order_book`)
- K线订阅 (`subscribe_candles`)
- 成交订阅 (`subscribe_trades`)
- 自动重连和心跳保持

### 3. 网格交易策略 (`grid_strategy.py`)
震荡行情套利策略:
- 在价格区间内均匀分布买单
- 买单成交后自动在上一档挂卖单
- 卖单成交后重新在该档挂买单
- 赚取网格价差利润

**适用场景:** 横盘震荡行情  
**参数说明:**
- `grid_count`: 网格数量,建议10-30
- `price_upper/lower`: 价格区间,根据历史波动设置
- `total_investment`: 总投资金额

### 4. 风险管理器 (`risk_manager.py`)
全方位风险控制:
- **仓位限制:** 单品种最大持仓金额
- **日损失监控:** 超过最大日损失率停止交易
- **回撤控制:** 从峰值回撤超限停止交易
- **止损止盈:** 自动触发止损和止盈

**风险参数配置** (`config/config.yaml`):
```yaml
risk_management:
  max_position_size: 10000      # 最大持仓 $10000
  max_daily_loss: 0.05          # 最大日损失 5%
  max_drawdown: 0.10            # 最大回撤 10%
  stop_loss_rate: 0.03          # 止损 3%
  take_profit_rate: 0.05        # 止盈 5%
```

## 使用示例

### 单独使用API客户端
```python
from core.okx_client import OKXClient

# 初始化客户端
client = OKXClient(
    api_key='your-key',
    secret_key='your-secret',
    passphrase='your-passphrase',
    simulated=True
)

# 获取SOL行情
ticker = client.get_ticker('SOL-USDT')
print(f"当前价格: {ticker['data'][0]['last']}")

# 下限价买单
order = client.place_limit_order(
    inst_id='SOL-USDT',
    side='buy',
    price='150.5',
    size='1'
)
print(f"订单ID: {order['data'][0]['ordId']}")

# 查询账户余额
balance = client.get_account_balance()
print(f"账户余额: {balance}")
```

### 单独使用WebSocket
```python
from core.okx_websocket import OKXWebSocket
import time

def on_ticker(data):
    for ticker in data:
        print(f"{ticker['instId']}: {ticker['last']}")

# 初始化WebSocket
ws = OKXWebSocket()
ws.connect()

# 订阅行情
ws.subscribe_ticker('SOL-USDT', on_ticker)
ws.subscribe_ticker('XRP-USDT', on_ticker)

# 保持运行
time.sleep(60)
ws.disconnect()
```

### 运行网格策略
```python
from core.okx_client import OKXClient
from strategies.grid_strategy import GridStrategy

client = OKXClient(...)

# 配置网格参数
config = {
    'inst_id': 'SOL-USDT',
    'grid_count': 20,
    'price_upper': 200,
    'price_lower': 150,
    'total_investment': 10000,
    'min_profit_rate': 0.01
}

# 创建并启动策略
strategy = GridStrategy('SOL网格', client, config)
strategy.start()

# 查看网格状态
status = strategy.get_grid_status()
print(status)
```

## 注意事项

### ⚠️ 风险提示
1. **先测试后实盘:** 务必先在模拟盘充分测试
2. **网格策略风险:** 适合震荡,不适合单边行情
3. **合理设置参数:** 价格区间、网格数量要根据实际情况调整
4. **启用风控:** 务必配置止损止盈参数
5. **定期监控:** 查看日志和系统状态

### 🔐 安全建议
1. **保护密钥:** 不要将API密钥提交到代码仓库
2. **权限设置:** API只开启交易权限,不要开启提现
3. **IP白名单:** 在OKX后台设置IP白名单
4. **定期更换:** 定期更换API密钥

### 📊 性能优化
1. **监控间隔:** 默认60秒,可在`config.yaml`调整
2. **避免限频:** 注意OKX API调用频率限制
3. **网格数量:** 建议10-30个,过多影响性能
4. **分散投资:** 单策略投资不宜过大

## 常见问题

**Q: 如何切换到实盘?**  
A: 在`credentials.yaml`设置`simulated: false`,使用实盘API密钥

**Q: 网格策略亏损怎么办?**  
A: 网格适合震荡。单边上涨踏空,单边下跌套牢。建议:
- 选择波动大的币种
- 设置合理价格区间(参考历史波动)
- 启用止损功能
- 不要在强趋势行情使用

**Q: 如何添加新交易对?**  
A: 在`config/strategies.yaml`添加新配置即可

**Q: 系统异常怎么办?**  
A: 查看`logs/`目录日志文件排查

**Q: API签名错误?**  
A: 检查API密钥是否正确,时区是否为UTC

## 更新日志

### v1.0.0 (2024-01-XX)
- ✅ OKX REST API客户端
- ✅ WebSocket实时数据
- ✅ 网格交易策略
- ✅ 风险管理模块
- ✅ 多策略并行运行
- ✅ 完整日志系统

## 技术支持

- OKX API文档: https://www.okx.com/docs-v5/zh/
- 问题反馈: GitHub Issues

## 许可证

MIT License

## 免责声明

本软件仅供学习交流使用。使用本软件进行实盘交易的任何盈亏由使用者自行承担,作者不对使用本软件造成的任何损失负责。加密货币交易具有高风险,请谨慎投资。
│   ├── core/           # 核心模块
│   │   ├── okx_client.py       # OKX API客户端
│   │   ├── okx_websocket.py    # WebSocket客户端
│   │   └── risk_manager.py     # 风控管理
│   ├── strategies/     # 策略模块
│   │   ├── grid_strategy.py    # 网格策略
│   │   └── base_strategy.py    # 策略基类
│   ├── utils/          # 工具模块
│   └── main.py         # 主程序
├── logs/               # 日志目录
└── README.md
```

## 策略说明

### 网格交易策略

在设定价格区间内自动低买高卖,适合震荡行情。

- SOL: 价格区间 [150-200] USDT, 20个网格
- XRP: 价格区间 [0.5-0.7] USDT, 30个网格

### 使用建议

1. **先用模拟盘测试**: 设置 `simulated: true`
2. **小额资金验证**: 初始投入 $1,000-5,000
3. **监控运行状态**: 查看日志和性能指标
4. **逐步扩大规模**: 验证有效后再加大资金

## 风险提示

⚠️ 加密货币交易存在高风险,请谨慎投资。
⚠️ 本系统仅供学习参考,不构成投资建议。
⚠️ 请务必在模拟盘充分测试后再使用实盘。

## 许可证

MIT License
