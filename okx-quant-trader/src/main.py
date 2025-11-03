"""
OKX量化交易系统 - 主程序
支持SOL和XRP的网格交易策略
"""
import sys
import os
import yaml
import logging
import time
from datetime import datetime
from typing import Dict, List

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core.okx_client import OKXClient
from core.okx_websocket import OKXWebSocket
from core.risk_manager import RiskManager
from strategies.grid_strategy import GridStrategy
from strategies.trend_strategy import TrendFollowingStrategy
from strategies.market_making import MarketMakingStrategy


class QuantTradingSystem:
    """量化交易系统"""
    
    def __init__(self, config_path: str = '../config'):
        """
        初始化交易系统
        
        Args:
            config_path: 配置文件目录
        """
        self.config_path = config_path
        self.config = None
        self.credentials = None
        self.strategies_config = None
        
        # 核心组件
        self.okx_client = None
        self.ws_client = None
        self.risk_manager = None
        
        # 策略列表
        self.strategies = []
        
        # 系统状态
        self.running = False
        
        # 设置日志
        self._setup_logging()
        self.logger = logging.getLogger("QuantSystem")
        
        # 加载配置
        self._load_configs()
        
        # 初始化组件
        self._init_components()
    
    def _setup_logging(self):
        """设置日志"""
        log_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'logs')
        os.makedirs(log_dir, exist_ok=True)
        
        log_file = os.path.join(log_dir, f"quant_{datetime.now().strftime('%Y%m%d')}.log")
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
    
    def _load_configs(self):
        """加载配置文件"""
        try:
            # 加载全局配置
            config_file = os.path.join(self.config_path, 'config.yaml')
            with open(config_file, 'r', encoding='utf-8') as f:
                self.config = yaml.safe_load(f)
            
            # 加载API凭证
            credentials_file = os.path.join(self.config_path, 'credentials.yaml')
            if not os.path.exists(credentials_file):
                raise FileNotFoundError(
                    "请先复制 credentials.yaml.example 为 credentials.yaml 并填入您的API密钥"
                )
            
            with open(credentials_file, 'r', encoding='utf-8') as f:
                self.credentials = yaml.safe_load(f)
            
            # 加载策略配置
            strategies_file = os.path.join(self.config_path, 'strategies.yaml')
            with open(strategies_file, 'r', encoding='utf-8') as f:
                self.strategies_config = yaml.safe_load(f)
            
            self.logger.info("配置文件加载成功")
            
        except Exception as e:
            self.logger.error(f"加载配置失败: {e}")
            sys.exit(1)
    
    def _init_components(self):
        """初始化核心组件"""
        try:
            # 初始化OKX REST客户端
            okx_config = self.credentials['okx']
            self.okx_client = OKXClient(
                api_key=okx_config['api_key'],
                secret_key=okx_config['secret_key'],
                passphrase=okx_config['passphrase'],
                simulated=okx_config.get('simulated', False)
            )
            self.logger.info("OKX REST客户端初始化成功")
            
            # 初始化WebSocket客户端
            self.ws_client = OKXWebSocket(
                api_key=okx_config['api_key'],
                secret_key=okx_config['secret_key'],
                passphrase=okx_config['passphrase'],
                simulated=okx_config.get('simulated', False)
            )
            self.logger.info("OKX WebSocket客户端初始化成功")
            
            # 初始化风险管理器
            risk_config = self.config['risk_management']
            self.risk_manager = RiskManager(risk_config)
            self.logger.info("风险管理器初始化成功")
            
            # 更新账户余额
            self._update_balance()
            
        except Exception as e:
            self.logger.error(f"组件初始化失败: {e}")
            sys.exit(1)
    
    def _update_balance(self):
        """更新账户余额"""
        try:
            response = self.okx_client.get_account_balance()
            if response.get('code') == '0':
                balance_data = response['data'][0]
                total_eq = float(balance_data['totalEq'])
                self.risk_manager.update_balance(total_eq)
                self.logger.info(f"账户余额: {total_eq:.2f} USDT")
            else:
                self.logger.error(f"获取余额失败: {response.get('msg')}")
        except Exception as e:
            self.logger.error(f"更新余额异常: {e}")
    
    def _init_strategies(self):
        """初始化交易策略"""
        try:
            strategies_list = self.strategies_config.get('strategies', [])
            
            for strategy_config in strategies_list:
                if not strategy_config.get('enabled', True):
                    continue
                
                strategy_type = strategy_config['type']
                
                if strategy_type == 'grid':
                    # 创建网格策略
                    strategy = GridStrategy(
                        name=strategy_config['name'],
                        okx_client=self.okx_client,
                        config=strategy_config
                    )
                    
                    self.strategies.append(strategy)
                    self.logger.info(f"策略已加载: {strategy_config['name']}")
                    
                    # 订阅行情
                    inst_id = strategy_config['inst_id']
                    self.ws_client.subscribe_ticker(inst_id, strategy.on_ticker)
                
                elif strategy_type == 'trend':
                    # 创建趋势策略
                    strategy = TrendFollowingStrategy(
                        name=strategy_config['name'],
                        okx_client=self.okx_client,
                        config=strategy_config
                    )
                    
                    self.strategies.append(strategy)
                    self.logger.info(f"策略已加载: {strategy_config['name']} (趋势跟踪)")
                    
                    # 订阅行情
                    inst_id = strategy_config['inst_id']
                    self.ws_client.subscribe_ticker(inst_id, strategy.on_ticker)
                
                elif strategy_type == 'market_making':
                    # 创建做市策略
                    strategy = MarketMakingStrategy(
                        name=strategy_config['name'],
                        okx_client=self.okx_client,
                        config=strategy_config
                    )
                    
                    self.strategies.append(strategy)
                    self.logger.info(f"策略已加载: {strategy_config['name']} (做市)")
                    
                    # 订阅深度
                    inst_id = strategy_config['inst_id']
                    self.ws_client.subscribe_order_book(inst_id, 'books5', strategy.on_order_book)
                
                else:
                    self.logger.warning(f"未知策略类型: {strategy_type}")
            
            self.logger.info(f"共加载 {len(self.strategies)} 个策略")
            
        except Exception as e:
            self.logger.error(f"策略初始化失败: {e}")
    
    def start(self):
        """启动交易系统"""
        if self.running:
            self.logger.warning("系统已在运行中")
            return
        
        self.running = True
        self.logger.info("=" * 60)
        self.logger.info("OKX量化交易系统启动")
        self.logger.info("=" * 60)
        
        # 连接WebSocket
        self.ws_client.connect()
        time.sleep(2)  # 等待连接建立
        
        # 初始化策略
        self._init_strategies()
        
        # 启动所有策略
        for strategy in self.strategies:
            try:
                strategy.start()
                self.logger.info(f"策略已启动: {strategy.name}")
            except Exception as e:
                self.logger.error(f"策略启动失败 {strategy.name}: {e}")
        
        # 启动监控循环
        self._run_monitor()
    
    def _run_monitor(self):
        """运行监控循环"""
        self.logger.info("系统监控已启动")
        
        try:
            while self.running:
                # 更新余额
                self._update_balance()
                
                # 检查风险
                if not self.risk_manager.can_trade():
                    self.logger.error("风险超限,停止所有策略")
                    self.stop()
                    break
                
                # 输出策略状态
                self._print_status()
                
                # 等待
                time.sleep(self.config.get('monitor_interval', 60))
        
        except KeyboardInterrupt:
            self.logger.info("收到停止信号")
            self.stop()
    
    def _print_status(self):
        """输出系统状态"""
        self.logger.info("-" * 60)
        self.logger.info("系统状态")
        
        # 风险报告
        risk_report = self.risk_manager.get_risk_report()
        self.logger.info(f"账户余额: {risk_report['current_balance']}")
        self.logger.info(f"日盈亏: {risk_report['daily_pnl']}")
        self.logger.info(f"总盈亏: {risk_report['total_pnl']}")
        self.logger.info(f"回撤: {risk_report['drawdown']}")
        
        # 策略状态
        for strategy in self.strategies:
            stats = strategy.get_statistics()
            self.logger.info(
                f"策略[{stats['name']}] - "
                f"交易次数:{stats['total_trades']} "
                f"胜率:{stats['win_rate']} "
                f"盈利:{stats['total_profit']}"
            )
            
            # 网格策略额外信息
            if hasattr(strategy, 'get_grid_status'):
                grid_status = strategy.get_grid_status()
                self.logger.info(
                    f"  网格状态 - "
                    f"当前价:{grid_status['current_price']} "
                    f"活跃网格:{grid_status['active_grids']}/{grid_status['total_grids']}"
                )
        
        self.logger.info("-" * 60)
    
    def stop(self):
        """停止交易系统"""
        if not self.running:
            self.logger.warning("系统未运行")
            return
        
        self.running = False
        self.logger.info("停止交易系统...")
        
        # 停止所有策略
        for strategy in self.strategies:
            try:
                strategy.stop()
                self.logger.info(f"策略已停止: {strategy.name}")
            except Exception as e:
                self.logger.error(f"停止策略失败 {strategy.name}: {e}")
        
        # 断开WebSocket
        self.ws_client.disconnect()
        
        # 输出最终报告
        self.logger.info("=" * 60)
        self.logger.info("最终报告")
        risk_report = self.risk_manager.get_risk_report()
        for key, value in risk_report.items():
            self.logger.info(f"{key}: {value}")
        
        self.logger.info("=" * 60)
        self.logger.info("系统已停止")


def main():
    """主函数"""
    # 获取配置目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    config_dir = os.path.join(current_dir, '..', 'config')
    
    # 创建交易系统
    system = QuantTradingSystem(config_path=config_dir)
    
    # 启动系统
    try:
        system.start()
    except KeyboardInterrupt:
        print("\n收到中断信号")
        system.stop()
    except Exception as e:
        logging.error(f"系统异常: {e}")
        system.stop()


if __name__ == '__main__':
    main()
