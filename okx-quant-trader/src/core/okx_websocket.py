"""
OKX WebSocket客户端
支持实时行情、深度、K线数据订阅
"""
import json
import time
import hmac
import base64
from datetime import datetime
from typing import Callable, List, Optional, Dict
import websocket
import threading


class OKXWebSocket:
    """OKX WebSocket客户端"""
    
    def __init__(self, api_key: str = '', secret_key: str = '', 
                 passphrase: str = '', simulated: bool = False):
        """
        初始化WebSocket客户端
        
        Args:
            api_key: API密钥(私有频道需要)
            secret_key: 密钥(私有频道需要)
            passphrase: API密码(私有频道需要)
            simulated: 是否使用模拟盘
        """
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.simulated = simulated
        
        # WebSocket URL
        if simulated:
            self.url = 'wss://wspap.okx.com:8443/ws/v5/public?brokerId=9999'
        else:
            self.url = 'wss://ws.okx.com:8443/ws/v5/public'
        
        self.private_url = 'wss://ws.okx.com:8443/ws/v5/private'
        
        self.ws = None
        self.ws_thread = None
        self.running = False
        self.subscriptions = {}  # 订阅通道
        self.callbacks = {}  # 回调函数
        
        # 心跳
        self.last_ping_time = 0
        self.ping_interval = 20  # 20秒发送一次ping
    
    def _generate_signature(self, timestamp: str, method: str, request_path: str) -> str:
        """
        生成签名(用于私有频道认证)
        
        Args:
            timestamp: 时间戳
            method: 请求方法
            request_path: 请求路径
            
        Returns:
            签名字符串
        """
        message = timestamp + method + request_path
        mac = hmac.new(
            bytes(self.secret_key, encoding='utf8'),
            bytes(message, encoding='utf-8'),
            digestmod='sha256'
        )
        return base64.b64encode(mac.digest()).decode()
    
    def _on_message(self, ws, message):
        """处理接收到的消息"""
        try:
            data = json.loads(message)
            
            # 处理事件消息(订阅/登录响应)
            if 'event' in data:
                event = data['event']
                if event == 'subscribe':
                    print(f"订阅成功: {data.get('arg', {})}")
                elif event == 'unsubscribe':
                    print(f"取消订阅: {data.get('arg', {})}")
                elif event == 'login':
                    if data.get('code') == '0':
                        print("私有频道登录成功")
                    else:
                        print(f"私有频道登录失败: {data.get('msg')}")
                elif event == 'error':
                    print(f"错误: {data.get('msg')}")
                return
            
            # 处理数据消息
            if 'arg' in data and 'data' in data:
                arg = data['arg']
                channel = arg.get('channel')
                inst_id = arg.get('instId', 'ALL')
                
                # 构建回调key
                callback_key = f"{channel}_{inst_id}"
                
                # 调用回调函数
                if callback_key in self.callbacks:
                    for callback in self.callbacks[callback_key]:
                        try:
                            callback(data['data'])
                        except Exception as e:
                            print(f"回调函数执行错误: {e}")
        
        except json.JSONDecodeError:
            print(f"无法解析消息: {message}")
        except Exception as e:
            print(f"消息处理错误: {e}")
    
    def _on_error(self, ws, error):
        """处理错误"""
        print(f"WebSocket错误: {error}")
    
    def _on_close(self, ws, close_status_code, close_msg):
        """连接关闭"""
        print(f"WebSocket连接已关闭: {close_status_code} - {close_msg}")
        
        # 自动重连
        if self.running:
            print("尝试重新连接...")
            time.sleep(5)
            self.connect()
    
    def _on_open(self, ws):
        """连接建立"""
        print("WebSocket连接已建立")
        
        # 如果是私有频道,需要先登录
        if self.api_key and self.secret_key:
            self._login()
        
        # 重新订阅所有通道
        for channel_info in self.subscriptions.values():
            self._subscribe(channel_info)
    
    def _login(self):
        """私有频道登录"""
        timestamp = str(int(time.time()))
        sign = self._generate_signature(timestamp, 'GET', '/users/self/verify')
        
        login_msg = {
            'op': 'login',
            'args': [{
                'apiKey': self.api_key,
                'passphrase': self.passphrase,
                'timestamp': timestamp,
                'sign': sign
            }]
        }
        
        self.ws.send(json.dumps(login_msg))
    
    def _subscribe(self, args: Dict):
        """
        发送订阅请求
        
        Args:
            args: 订阅参数
        """
        msg = {
            'op': 'subscribe',
            'args': [args]
        }
        self.ws.send(json.dumps(msg))
    
    def _unsubscribe(self, args: Dict):
        """
        取消订阅
        
        Args:
            args: 订阅参数
        """
        msg = {
            'op': 'unsubscribe',
            'args': [args]
        }
        self.ws.send(json.dumps(msg))
    
    def _heartbeat_loop(self):
        """心跳循环"""
        while self.running:
            current_time = time.time()
            if current_time - self.last_ping_time >= self.ping_interval:
                try:
                    self.ws.send('ping')
                    self.last_ping_time = current_time
                except Exception as e:
                    print(f"发送心跳失败: {e}")
            time.sleep(1)
    
    def connect(self):
        """建立WebSocket连接"""
        if self.running:
            print("WebSocket已在运行中")
            return
        
        self.running = True
        
        # 创建WebSocket连接
        self.ws = websocket.WebSocketApp(
            self.url,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close
        )
        
        # 在新线程中运行
        self.ws_thread = threading.Thread(target=self.ws.run_forever)
        self.ws_thread.daemon = True
        self.ws_thread.start()
        
        # 启动心跳线程
        heartbeat_thread = threading.Thread(target=self._heartbeat_loop)
        heartbeat_thread.daemon = True
        heartbeat_thread.start()
        
        print("WebSocket客户端已启动")
    
    def disconnect(self):
        """断开连接"""
        self.running = False
        if self.ws:
            self.ws.close()
        print("WebSocket已断开")
    
    def subscribe_ticker(self, inst_id: str, callback: Callable):
        """
        订阅行情频道
        
        Args:
            inst_id: 产品ID,如 SOL-USDT
            callback: 回调函数,接收ticker数据
        """
        args = {
            'channel': 'tickers',
            'instId': inst_id
        }
        
        callback_key = f"tickers_{inst_id}"
        
        # 保存订阅信息
        self.subscriptions[callback_key] = args
        
        # 保存回调函数
        if callback_key not in self.callbacks:
            self.callbacks[callback_key] = []
        self.callbacks[callback_key].append(callback)
        
        # 发送订阅请求
        if self.ws and self.running:
            self._subscribe(args)
    
    def subscribe_order_book(self, inst_id: str, channel: str = 'books5', callback: Callable = None):
        """
        订阅深度频道
        
        Args:
            inst_id: 产品ID
            channel: 深度频道 books/books5/books-l2-tbt/bbo-tbt
            callback: 回调函数
        """
        args = {
            'channel': channel,
            'instId': inst_id
        }
        
        callback_key = f"{channel}_{inst_id}"
        
        self.subscriptions[callback_key] = args
        
        if callback:
            if callback_key not in self.callbacks:
                self.callbacks[callback_key] = []
            self.callbacks[callback_key].append(callback)
        
        if self.ws and self.running:
            self._subscribe(args)
    
    def subscribe_candles(self, inst_id: str, bar: str = '1H', callback: Callable = None):
        """
        订阅K线频道
        
        Args:
            inst_id: 产品ID
            bar: K线周期,如 1m/5m/1H/1D
            callback: 回调函数
        """
        channel = f'candle{bar}'
        args = {
            'channel': channel,
            'instId': inst_id
        }
        
        callback_key = f"{channel}_{inst_id}"
        
        self.subscriptions[callback_key] = args
        
        if callback:
            if callback_key not in self.callbacks:
                self.callbacks[callback_key] = []
            self.callbacks[callback_key].append(callback)
        
        if self.ws and self.running:
            self._subscribe(args)
    
    def subscribe_trades(self, inst_id: str, callback: Callable = None):
        """
        订阅成交频道
        
        Args:
            inst_id: 产品ID
            callback: 回调函数
        """
        args = {
            'channel': 'trades',
            'instId': inst_id
        }
        
        callback_key = f"trades_{inst_id}"
        
        self.subscriptions[callback_key] = args
        
        if callback:
            if callback_key not in self.callbacks:
                self.callbacks[callback_key] = []
            self.callbacks[callback_key].append(callback)
        
        if self.ws and self.running:
            self._subscribe(args)
    
    def unsubscribe(self, channel: str, inst_id: str):
        """
        取消订阅
        
        Args:
            channel: 频道名称
            inst_id: 产品ID
        """
        callback_key = f"{channel}_{inst_id}"
        
        if callback_key in self.subscriptions:
            args = self.subscriptions[callback_key]
            self._unsubscribe(args)
            del self.subscriptions[callback_key]
        
        if callback_key in self.callbacks:
            del self.callbacks[callback_key]


if __name__ == '__main__':
    # 测试代码
    def on_ticker(data):
        for ticker in data:
            print(f"行情更新: {ticker['instId']} - 价格: {ticker['last']}")
    
    ws_client = OKXWebSocket()
    ws_client.connect()
    
    time.sleep(2)  # 等待连接建立
    
    ws_client.subscribe_ticker('SOL-USDT', on_ticker)
    ws_client.subscribe_ticker('XRP-USDT', on_ticker)
    
    print("WebSocket测试运行中,按Ctrl+C退出...")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        ws_client.disconnect()
        print("\n测试结束")
